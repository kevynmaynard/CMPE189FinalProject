# Ryu-based SDN Load Balancer
# - Uses a Virtual IP (VIP) for the service
# - Distributes flows across backend servers
# - Supports Round-Robin and Least-Connections (simple approximation)
# - Handles multi-switch topologies by doing LB only on the core switch (s1)

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import MAIN_DISPATCHER, CONFIG_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, arp, ipv4
from ryu.lib import hub


class LoadBalancer(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(LoadBalancer, self).__init__(*args, **kwargs)

        # Core switch (s1) datapath ID in Mininet is 1
        self.core_dpid = 1

        # Backend servers are directly attached to the core switch s1
        # Assume:
        #   h1 -> s1-eth1 (port 1)
        #   h2 -> s1-eth2 (port 2)
        #   h3 -> s1-eth3 (port 3)
        self.servers = [
            {"ip": "10.0.0.1", "mac": "00:00:00:00:00:01", "port": 1, "active": True, "conn": 0},
            {"ip": "10.0.0.2", "mac": "00:00:00:00:00:02", "port": 2, "active": True, "conn": 0},
            {"ip": "10.0.0.3", "mac": "00:00:00:00:00:03", "port": 3, "active": True, "conn": 0},
        ]

        # Virtual IP / MAC exposed to clients
        self.vip = "10.0.0.100"
        self.vip_mac = "AA:BB:CC:DD:EE:FF"

        # Round-robin index
        self.rr_index = 0

        # Background health monitor (placeholder, can be extended later)
        self.health_check_thread = hub.spawn(self.health_monitor)

        self.logger.info("=== LoadBalancer app initialized ===")
        self.logger.info("VIP: %s (%s)", self.vip, self.vip_mac)
        for s in self.servers:
            self.logger.info("Server: %s (%s) on port %d",
                             s["ip"], s["mac"], s["port"])

    # ---------------------------------------------------------
    # 1. Health Monitor (placeholder)
    # ---------------------------------------------------------
    def health_monitor(self):
        while True:
            hub.sleep(2)

    # ---------------------------------------------------------
    # 2. Server selection algorithms
    # ---------------------------------------------------------
    def select_server_rr(self):
        """Round-Robin selection among active servers."""
        n = len(self.servers)
        for _ in range(n):
            s = self.servers[self.rr_index]
            self.rr_index = (self.rr_index + 1) % n
            if s["active"]:
                return s
        return self.servers[0]

    def select_server_lc(self):
        """Least-connections among active servers."""
        active = [s for s in self.servers if s["active"]]
        if not active:
            active = self.servers
        return min(active, key=lambda s: s["conn"])

    # ---------------------------------------------------------
    # 3. Switch Features Handler (table-miss)
    # ---------------------------------------------------------
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        dp = ev.msg.datapath
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        # Table-miss flow: send unmatched packets to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofp.OFPP_CONTROLLER,
                                          ofp.OFPCML_NO_BUFFER)]
        inst = [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, actions)]

        flow_mod = parser.OFPFlowMod(
            datapath=dp,
            priority=0,
            match=match,
            instructions=inst
        )
        dp.send_msg(flow_mod)

        self.logger.info("[LB] Installed table-miss flow on switch %s", dp.id)

    # ---------------------------------------------------------
    # 4. Packet-In Handler
    # ---------------------------------------------------------
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg = ev.msg
        dp = msg.datapath
        parser = dp.ofproto_parser
        ofp = dp.ofproto
        in_port = msg.match['in_port']
        dpid = dp.id

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocol(ethernet.ethernet)
        arp_pkt = pkt.get_protocol(arp.arp)
        ip_pkt = pkt.get_protocol(ipv4.ipv4)

        # Ignore non-ARP/IP (e.g., LLDP)
        if eth is None or eth.ethertype not in (0x0800, 0x0806):
            return

        # ---------------- ARP handling ----------------
        if arp_pkt:
            # Non-core switches: just flood ARP so it reaches s1 and clients
            if dpid != self.core_dpid:
                self.logger.info("[LB] (dpid %s) flooding ARP %s -> %s",
                                 dpid, arp_pkt.src_ip, arp_pkt.dst_ip)
                self._flood_packet(dp, msg.data, in_port)
                return

            # Core switch s1: handle VIP ARP
            if arp_pkt.opcode == arp.ARP_REQUEST and arp_pkt.dst_ip == self.vip:
                self.logger.info("[LB] ARP for VIP %s from %s on core switch → replying with VIP MAC",
                                 self.vip, arp_pkt.src_ip)
                self._send_arp_reply(dp, arp_pkt, in_port)
            else:
                # Non-VIP ARP on core: flood
                self.logger.info("[LB] Core switch flooding non-VIP ARP: %s asks for %s",
                                 arp_pkt.src_ip, arp_pkt.dst_ip)
                self._flood_packet(dp, msg.data, in_port)
            return

        # ---------------- IP handling ----------------
        if ip_pkt:
            src_ip = ip_pkt.src
            dst_ip = ip_pkt.dst

            # Non-core switches: flood IP so traffic can reach core
            if dpid != self.core_dpid:
                self.logger.info("[LB] (dpid %s) flooding IP %s -> %s toward core",
                                 dpid, src_ip, dst_ip)
                self._flood_packet(dp, msg.data, in_port)
                return

            # Core switch: only handle flows destined to VIP
            if dst_ip == self.vip:
                server = self.select_server_lc()
                server["conn"] += 1

                self.logger.info("[LB] New flow %s → VIP(%s) mapped to server %s (conn=%d)",
                                 src_ip, dst_ip, server["ip"], server["conn"])

                # Install forward + reverse flows on core switch
                self._install_flow_client_to_server(dp, src_ip, server, in_port)
                self._install_flow_server_to_client(dp, src_ip, server, in_port)

                # Forward this first packet immediately to the server port on s1
                self._send_packet_out(dp, msg.data, server["port"])
                return

            # Non-VIP IP on core: flood (or could ignore)
            self.logger.info("[LB] Core switch flooding non-VIP IP %s -> %s",
                             src_ip, dst_ip)
            self._flood_packet(dp, msg.data, in_port)
            return

    # ---------------------------------------------------------
    # 5. Flow Installation
    # ---------------------------------------------------------
    def _install_flow_client_to_server(self, dp, client_ip, server, in_port):
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        match = parser.OFPMatch(
            eth_type=0x0800,
            ipv4_src=client_ip,
            ipv4_dst=self.vip
        )

        actions = [
            parser.OFPActionSetField(ipv4_dst=server["ip"]),
            parser.OFPActionSetField(eth_dst=server["mac"]),
            parser.OFPActionOutput(server["port"])
        ]
        inst = [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, actions)]

        mod = parser.OFPFlowMod(
            datapath=dp,
            priority=10,
            match=match,
            instructions=inst,
            idle_timeout=300,
            hard_timeout=0
        )
        dp.send_msg(mod)

        self.logger.info("[LB] Installed flow on core: client %s → VIP %s → server %s",
                         client_ip, self.vip, server["ip"])

    def _install_flow_server_to_client(self, dp, client_ip, server, client_port):
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        match = parser.OFPMatch(
            eth_type=0x0800,
            ipv4_src=server["ip"],
            ipv4_dst=client_ip
        )

        actions = [
            parser.OFPActionSetField(ipv4_src=self.vip),
            parser.OFPActionSetField(eth_src=self.vip_mac),
            parser.OFPActionOutput(client_port)
        ]
        inst = [parser.OFPInstructionActions(ofp.OFPIT_APPLY_ACTIONS, actions)]

        mod = parser.OFPFlowMod(
            datapath=dp,
            priority=10,
            match=match,
            instructions=inst,
            idle_timeout=300,
            hard_timeout=0
        )
        dp.send_msg(mod)

        self.logger.info("[LB] Installed reverse flow on core: server %s → client %s via VIP %s",
                         server["ip"], client_ip, self.vip)

    # ---------------------------------------------------------
    # 6. ARP Reply Helper
    # ---------------------------------------------------------
    def _send_arp_reply(self, dp, arp_req, out_port):
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        pkt = packet.Packet()
        pkt.add_protocol(ethernet.ethernet(
            ethertype=0x0806,
            dst=arp_req.src_mac,
            src=self.vip_mac
        ))
        pkt.add_protocol(arp.arp(
            opcode=arp.ARP_REPLY,
            src_mac=self.vip_mac,
            src_ip=self.vip,
            dst_mac=arp_req.src_mac,
            dst_ip=arp_req.src_ip
        ))
        pkt.serialize()

        actions = [parser.OFPActionOutput(out_port)]
        out = parser.OFPPacketOut(
            datapath=dp,
            buffer_id=ofp.OFP_NO_BUFFER,
            in_port=ofp.OFPP_CONTROLLER,
            actions=actions,
            data=pkt.data
        )
        dp.send_msg(out)

        self.logger.info("[LB] Sent ARP reply on core: %s is-at %s",
                         self.vip, self.vip_mac)

    # ---------------------------------------------------------
    # 7. Packet-Out Helper
    # ---------------------------------------------------------
    def _send_packet_out(self, dp, data, out_port):
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        actions = [parser.OFPActionOutput(out_port)]
        out = parser.OFPPacketOut(
            datapath=dp,
            buffer_id=ofp.OFP_NO_BUFFER,
            in_port=ofp.OFPP_CONTROLLER,
            actions=actions,
            data=data
        )
        dp.send_msg(out)

    # ---------------------------------------------------------
    # 8. Flood helper
    # ---------------------------------------------------------
    def _flood_packet(self, dp, data, in_port):
        parser = dp.ofproto_parser
        ofp = dp.ofproto

        actions = [parser.OFPActionOutput(ofp.OFPP_FLOOD)]
        out = parser.OFPPacketOut(
            datapath=dp,
            buffer_id=ofp.OFP_NO_BUFFER,
            in_port=in_port,
            actions=actions,
            data=data
        )
        dp.send_msg(out)
