####################################################
# DVrouter.py
# Name: Tran Van Toan
# HUID: 24020666
#####################################################

import json
from packet import Packet
from router import Router

INFINITY = 16


class DVrouter(Router):
    """Distance vector routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0

        # port -> (neighbor_addr, cost)
        self.adj_ports = {}
        # neighbor_addr -> {dst_addr: cost}
        self.neighbor_vectors = {}
        # dst_addr -> cost
        self.dist_vector = {self.addr: 0}
        # dst_addr -> out_port
        self.forwarding_table = {}

    def _send_vectors(self):
        for port, (neighbor_addr, _) in list(self.adj_ports.items()):
            # Poison Reverse: advertise INFINITY if next-hop for dst is this port
            advertised = {}
            for dst, cost in self.dist_vector.items():
                if dst != self.addr and self.forwarding_table.get(dst) == port:
                    advertised[dst] = INFINITY
                else:
                    advertised[dst] = cost
            pkt = Packet(Packet.ROUTING, self.addr, None, json.dumps(advertised))
            self.send(port, pkt)

    def _recompute_dv(self):
        destinations = {self.addr}
        for neighbor_addr, _ in self.adj_ports.values():
            destinations.add(neighbor_addr)
        for vec in self.neighbor_vectors.values():
            destinations.update(vec.keys())

        new_dv = {self.addr: 0}
        new_table = {}

        for dst in destinations:
            if dst == self.addr:
                continue

            best_cost = INFINITY
            best_port = None

            for port, (neighbor_addr, link_cost) in self.adj_ports.items():
                if neighbor_addr == dst:
                    total_cost = link_cost
                else:
                    n_vec = self.neighbor_vectors.get(neighbor_addr, {})
                    total_cost = link_cost + n_vec.get(dst, INFINITY)

                if total_cost >= INFINITY:
                    total_cost = INFINITY

                if total_cost < best_cost:
                    best_cost = total_cost
                    best_port = port

            if best_cost < INFINITY and best_port is not None:
                new_dv[dst] = best_cost
                new_table[dst] = best_port
            else:
                new_dv[dst] = INFINITY

        changed = (new_dv != self.dist_vector) or (new_table != self.forwarding_table)
        self.dist_vector = new_dv
        self.forwarding_table = new_table

        if changed:
            self._send_vectors()

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.forwarding_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            if port not in self.adj_ports:
                return
            neighbor_addr = self.adj_ports[port][0]
            received_dv = json.loads(packet.content)
            self.neighbor_vectors[neighbor_addr] = received_dv
            self._recompute_dv()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.adj_ports[port] = (endpoint, cost)
        self._recompute_dv()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.adj_ports:
            endpoint, _ = self.adj_ports.pop(port)
            still_connected = any(n == endpoint for n, _ in self.adj_ports.values())
            if not still_connected and endpoint in self.neighbor_vectors:
                del self.neighbor_vectors[endpoint]
            self._recompute_dv()

    def handle_time(self, time_ms):
        """Handle current time in milliseconds."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._send_vectors()

    def __repr__(self):
        return f"DVrouter(addr={self.addr}, dv={self.dist_vector}, table={self.forwarding_table})"