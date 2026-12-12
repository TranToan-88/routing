####################################################
# LSrouter.py
# Name: Tran Van Toan
# HUID: 24020666
#####################################################

import heapq
import json
from packet import Packet
from router import Router


class LSrouter(Router):
    """Link state routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)  # Initialize base class - DO NOT REMOVE
        self.heartbeat_time = heartbeat_time
        self.last_time = 0

        # port -> (neighbor_addr, cost)
        self.neighbors = {}
        # router_addr -> (seq_num, {neighbor_addr: cost})
        self.ls_db = {}
        # dst_addr -> out_port
        self.forwarding_table = {}
        self.seq_num = 0

        self._update_own_ls()

    def _get_own_links(self):
        links = {}
        for neighbor_addr, cost in self.neighbors.values():
            if neighbor_addr not in links or cost < links[neighbor_addr]:
                links[neighbor_addr] = cost
        return links

    def _update_own_ls(self):
        self.seq_num += 1
        self.ls_db[self.addr] = (self.seq_num, self._get_own_links())

    def _broadcast_ls(self, exclude_port=None):
        seq, links = self.ls_db[self.addr]
        content = json.dumps({"seq": seq, "links": links})
        for port in list(self.neighbors.keys()):
            if port != exclude_port:
                pkt = Packet(Packet.ROUTING, self.addr, None, content)
                self.send(port, pkt)

    def _recompute_routes(self):
        # Run Dijkstra from self.addr over self.ls_db
        dist = {self.addr: 0}
        first_hop = {}
        pq = [(0, self.addr)]

        while pq:
            d, u = heapq.heappop(pq)
            if d > dist.get(u, float("inf")):
                continue
            if u not in self.ls_db:
                continue

            _, neighbors = self.ls_db[u]
            for v, cost in neighbors.items():
                nd = d + cost
                if nd < dist.get(v, float("inf")):
                    dist[v] = nd
                    first_hop[v] = v if u == self.addr else first_hop[u]
                    heapq.heappush(pq, (nd, v))

        # Map neighbor_addr -> best port
        neighbor_to_port = {}
        neighbor_best_cost = {}
        for port, (n_addr, cost) in self.neighbors.items():
            if n_addr not in neighbor_best_cost or cost < neighbor_best_cost[n_addr]:
                neighbor_best_cost[n_addr] = cost
                neighbor_to_port[n_addr] = port

        new_table = {}
        for dst, hop in first_hop.items():
            if hop in neighbor_to_port:
                new_table[dst] = neighbor_to_port[hop]

        self.forwarding_table = new_table

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            out_port = self.forwarding_table.get(packet.dst_addr)
            if out_port is not None:
                self.send(out_port, packet)
        else:
            data = json.loads(packet.content)
            seq = data["seq"]
            links = data["links"]
            src = packet.src_addr

            if src == self.addr:
                return

            current_seq = self.ls_db[src][0] if src in self.ls_db else -1
            if seq > current_seq:
                self.ls_db[src] = (seq, links)
                # Flood packet to all other neighbors
                for out_port in list(self.neighbors.keys()):
                    if out_port != port:
                        fwd_pkt = Packet(Packet.ROUTING, src, None, packet.content)
                        self.send(out_port, fwd_pkt)
                self._recompute_routes()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbors[port] = (endpoint, cost)
        self._update_own_ls()
        self._recompute_routes()
        self._broadcast_ls()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbors:
            del self.neighbors[port]
            self._update_own_ls()
            self._recompute_routes()
            self._broadcast_ls()

    def handle_time(self, time_ms):
        """Handle current time in milliseconds."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self._broadcast_ls()

    def __repr__(self):
        return f"LSrouter(addr={self.addr}, table={self.forwarding_table})"