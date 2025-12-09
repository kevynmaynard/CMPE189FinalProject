# topo.py
#
# Extended topology for SDN Load Balancer:
#
#                  s1  (core LB switch)
#             /      |       \
#           h1      h2       h3     (backend servers)
#            |       |
#           s2      s4       (two client regions)
#          /  \    /  \
#        s3   (clients A)    s5
#       / \                 /   \
#   a1..a10            b1..b10   (20 client hosts total)
#
# All hosts in 10.0.0.0/24 for simplicity.
#
# Usage:
#   sudo mn --custom topo.py --topo lbtopo \
#          --controller=remote,ip=127.0.0.1,port=6653 \
#          --switch ovs,protocols=OpenFlow13

from mininet.topo import Topo


class LbTopo(Topo):
    def build(self, **_opts):
        # Core load-balancer switch
        s1 = self.addSwitch('s1')

        # Client region A switches
        s2 = self.addSwitch('s2')
        s3 = self.addSwitch('s3')

        # Client region B switches
        s4 = self.addSwitch('s4')
        s5 = self.addSwitch('s5')

        # Backend servers (same IP/MACs as lb.py expects)
        h1 = self.addHost('h1', ip='10.0.0.1/24', mac='00:00:00:00:00:01')
        h2 = self.addHost('h2', ip='10.0.0.2/24', mac='00:00:00:00:00:02')
        h3 = self.addHost('h3', ip='10.0.0.3/24', mac='00:00:00:00:00:03')

        # Clients in region A: a1..a10
        a1  = self.addHost('a1',  ip='10.0.0.10/24')
        a2  = self.addHost('a2',  ip='10.0.0.11/24')
        a3  = self.addHost('a3',  ip='10.0.0.12/24')
        a4  = self.addHost('a4',  ip='10.0.0.13/24')
        a5  = self.addHost('a5',  ip='10.0.0.14/24')
        a6  = self.addHost('a6',  ip='10.0.0.15/24')
        a7  = self.addHost('a7',  ip='10.0.0.16/24')
        a8  = self.addHost('a8',  ip='10.0.0.17/24')
        a9  = self.addHost('a9',  ip='10.0.0.18/24')
        a10 = self.addHost('a10', ip='10.0.0.19/24')

        # Clients in region B: b1..b10
        b1  = self.addHost('b1',  ip='10.0.0.20/24')
        b2  = self.addHost('b2',  ip='10.0.0.21/24')
        b3  = self.addHost('b3',  ip='10.0.0.22/24')
        b4  = self.addHost('b4',  ip='10.0.0.23/24')
        b5  = self.addHost('b5',  ip='10.0.0.24/24')
        b6  = self.addHost('b6',  ip='10.0.0.25/24')
        b7  = self.addHost('b7',  ip='10.0.0.26/24')
        b8  = self.addHost('b8',  ip='10.0.0.27/24')
        b9  = self.addHost('b9',  ip='10.0.0.28/24')
        b10 = self.addHost('b10', ip='10.0.0.29/24')

        # === Links ===
        # Servers directly on core LB switch (s1)
        # These should end up on s1-eth1/2/3
        self.addLink(h1, s1)   # s1-eth1: h1
        self.addLink(h2, s1)   # s1-eth2: h2
        self.addLink(h3, s1)   # s1-eth3: h3

        # Region A backbone: s2 and s3 connected via s1
        self.addLink(s2, s1)   # s1-eth4
        self.addLink(s3, s2)   # s2-ethX (chained switch)

        # Region B backbone: s4 and s5 connected via s1
        self.addLink(s4, s1)   # s1-eth5
        self.addLink(s5, s4)   # s4-ethX

        # Attach region A clients:
        # Put some on s2 and some on s3
        for host in [a1, a2, a3, a4, a5]:
            self.addLink(host, s2)
        for host in [a6, a7, a8, a9, a10]:
            self.addLink(host, s3)

        # Attach region B clients:
        # Put some on s4 and some on s5
        for host in [b1, b2, b3, b4, b5]:
            self.addLink(host, s4)
        for host in [b6, b7, b8, b9, b10]:
            self.addLink(host, s5)


# This lets Mininet find the topology by name "lbtopo"
topos = {
    'lbtopo': (lambda: LbTopo())
}
