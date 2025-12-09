## README CMPE189 Final Project SDN-Based Load Balancer

This code is for group AKP's final project for SJSU CMPE189 Software Defined Networks and Network Functions Virtualization Section 01, Fall 2025 Semester by Professor Younghee Park. 

## Description

This project presents the design and implementation of an SDN‑based load balancer using the Ryu controller and OpenFlow 1.3. The system introduces a Virtual IP (VIP) that clients use to access backend servers, while the controller transparently distributes flows using Round‑Robin and Least‑Connections scheduling algorithms. The load balancer dynamically installs forwarding rules, rewrites packet headers, and demonstrates fault tolerance by adapting to server failures. The implementation is validated in Mininet using a custom topology and evaluated through traffic monitoring and controlled failure scenarios. Results show that SDN‑based load balancing provides flexible, efficient, and adaptive traffic distribution without requiring specialized hardware.

## Dependencies

Mininet for topology emulation
Ryu as the SDN controller
OpenFlow 1.3 for switch-controller communication

## Installing 

Mininet - https://mininet.org/download/
Ryu - https://ryu.readthedocs.io/en/latest/getting_started.html
OpenFlow 1.3 - should be installed on mininet, if not
	sudo apt update
	sudo apt install openvswitch-switch openvswitch-common
	sudo systemctl enable ovs-vswitchd
	sudo systemctl start ovs-vswitchd

## Executing the Program

1. Open up mininet with Ryu and OpenFlow1.3 installed. 
2. Make sure the files are loaded into mininet. If not, create a shared folder.
3. Open up the folder with the load balancer Python file and run the command "ryu-manager --ofp-tcp-listen-port 6653 lb.py", this will start the load balancer
4. Create a new terminal and open the folder with the topology Python file and run the command "sudo mn topo.py --topo lbtopo --controller=remote,ip=127.0.0.1,port=6653 --switch ovs,protocols=OpenFlow13", this will create the network and add the controllers and hosts. 
5. In the same terminal as the topology creation, the user can add hosts with the command "h1 iperf -s &" with the 1 incrementing.
6. Once all the hosts are created, the VIP can be pinged with "a1 ping 10.0.0.100 -c 3" with 3 being how many hosts the user wants to ping.
7 From here other commands such as log-dumps can be ran. 

## Help

When pinging servers for the first time, it won't fully work. Ping it again and the algorithms should work. 

## Authors

Arya Kapadia 015605759
Kevyn Maynard 015481011
Parmvir Singh 015714972