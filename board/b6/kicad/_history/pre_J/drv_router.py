"""Grid router for the few wires make_power.py cannot place by hand (brief H item 2: the four wires at U7).
Used only by make_power.stage_drv().  0.05 mm grid, two layers, A* with 8 directions and vias.  Every other net's copper (pads,
tracks, vias, the copper() areas in SPECS, mounting-hole circles, board edge) is a wall inflated by clearance + half the width.
The wide GND fill is not a wall (a wire may cross it, the fill is cut round the wire).  Result is checked by KiCad's own DRC."""
import heapq
import math

G = 0.05
NX, NY = 3001, 2001
CLEAR = 0.2
EPS = 0.01
VIA_D = 0.6


def _idx(l, i, j):
    return (l * NY + j) * NX + i


class Router:
    def __init__(self, pcbnew, board, specs, holes, keepout_top, keepout_both=()):
        self.pcbnew = pcbnew
        self.b = board
        mm = pcbnew.ToMM
        self.bare = [{}, {}]       # layer -> net -> list of row ints
        self.paths = {}
        fcu, bcu = pcbnew.F_Cu, pcbnew.B_Cu
        for fp in board.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                x0, y0 = mm(bb.GetX()), mm(bb.GetY())
                x1, y1 = x0 + mm(bb.GetWidth()), y0 + mm(bb.GetHeight())
                extra = 0.0
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    extra = 0.05
                net = p.GetNetname() or ('#nonet-%s-%s' % (fp.GetReference(), p.GetNumber()))
                for l, lay in ((0, fcu), (1, bcu)):
                    if p.IsOnLayer(lay) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        self.add(l, net, x0 - extra, y0 - extra, x1 + extra, y1 + extra)
        for t in board.GetTracks():
            net = t.GetNetname()
            if t.GetClass() == 'PCB_VIA':
                x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
                r = mm(t.GetWidth(fcu)) / 2
                for l in (0, 1):
                    self.add(l, net, x - r, y - r, x + r, y + r)
            else:
                l = 0 if t.GetLayer() == fcu else 1
                self.add_seg(l, net, mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()))
        for net, layers, rects in specs:
            for ln in layers:
                for r in rects:
                    self.add(0 if ln == 'top' else 1, net, *r)
        for hx, hy, cb in holes:
            if cb:
                for l in (0, 1):
                    self.add(l, '#hole', cb[0] - 0.25, cb[1] - 0.25, cb[2] + 0.25, cb[3] + 0.25)
        for r in keepout_top:
            self.add(0, '#keepout', *r)
        for r in keepout_both:
            for l in (0, 1):
                self.add(l, '#keepout', *r)
        # board edge: copper at least 0.5 from it
        for l in (0, 1):
            for r in ((-5, -5, 0.3, 105), (149.7, -5, 155, 105), (-5, -5, 155, 0.3), (-5, 99.7, 155, 105)):
                self.add(l, '#edge', *r)

    # ------------------------------------------------------------------ obstacles
    def add(self, l, net, x0, y0, x1, y1):
        rows = self.bare[l].get(net)
        if rows is None:
            rows = self.bare[l][net] = [0] * NY
        i0, i1 = max(0, math.ceil(x0 / G - 1e-9)), min(NX - 1, math.floor(x1 / G + 1e-9))
        j0, j1 = max(0, math.ceil(y0 / G - 1e-9)), min(NY - 1, math.floor(y1 / G + 1e-9))
        if i1 < i0 or j1 < j0:
            return
        m = ((1 << (i1 - i0 + 1)) - 1) << i0
        for j in range(j0, j1 + 1):
            rows[j] |= m

    def add_seg(self, l, net, x0, y0, x1, y1, w):
        n = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / 0.4)))
        h = w / 2
        for k in range(n):
            ax, ay = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            bx, by = x0 + (x1 - x0) * (k + 1) / n, y0 + (y1 - y0) * (k + 1) / n
            self.add(l, net, min(ax, bx) - h, min(ay, by) - h, max(ax, bx) + h, max(ay, by) + h)

    def free_map(self, net, w):
        """bytearray per layer: 1 where the centre of a track of width w of this net may be."""
        r = int(math.ceil((CLEAR + w / 2 + EPS) / G - 1e-9))
        out = []
        for l in (0, 1):
            tot = [0] * NY
            for n, rows in self.bare[l].items():
                if n == net:
                    continue
                for j in range(NY):
                    if rows[j]:
                        tot[j] |= rows[j]
            h = []
            for row in tot:
                if row:
                    acc = row
                    for k in range(1, r + 1):
                        acc |= (row << k) | (row >> k)
                    h.append(acc)
                else:
                    h.append(0)
            v = [0] * NY
            for j in range(NY):
                if h[j]:
                    for jj in range(max(0, j - r), min(NY, j + r + 1)):
                        v[jj] |= h[j]
            full = (1 << NX) - 1
            buf = bytearray()
            for j in range(NY):
                s = format(v[j] & full, '0%db' % NX)[::-1]
                buf += s.encode().translate(_TR)
            out.append(buf)
        return out

    # ------------------------------------------------------------------ search
    def route(self, net, w, sources, targets, via_ok=True, max_nodes=6_000_000, window=None, via_cost=60, prefer=None):
        """sources, targets: sets of (l, i, j).  Returns the node path [(l,i,j), ...] or None."""
        fm = self.free_map(net, w)
        vm = self.free_map(net, VIA_D) if via_ok else None
        tgt = {_idx(*t) for t in targets}
        if not tgt:
            return None
        tl = list(targets)
        ti = sum(t[1] for t in tl) / len(tl)
        tj = sum(t[2] for t in tl) / len(tl)
        dist = {}
        parent = {}
        heap = []
        cnt = 0
        for s in sources:
            k = _idx(*s)
            if not fm[s[0]][s[2] * NX + s[1]]:
                continue
            dist[k] = 0.0
            parent[k] = -1
            heap.append((self._h(s[1], s[2], ti, tj), cnt, k))
            cnt += 1
        heapq.heapify(heap)
        done = set()
        N = NX * NY
        nodes = 0
        D = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142))
        i0 = j0 = 0
        i1, j1 = NX - 1, NY - 1
        if window:
            i0, j0, i1, j1 = [int(round(v / G)) for v in window]
        found = None
        while heap:
            f, _, k = heapq.heappop(heap)
            if k in done:
                continue
            done.add(k)
            if k in tgt:
                found = k
                break
            nodes += 1
            if nodes > max_nodes:
                break
            l, rem = divmod(k, N)
            j, i = divmod(rem, NX)
            g = dist[k]
            fl = fm[l]
            for di, dj, c in D:
                ni, nj = i + di, j + dj
                if ni < i0 or ni > i1 or nj < j0 or nj > j1:
                    continue
                if not fl[nj * NX + ni]:
                    continue
                if di and dj and not (fl[j * NX + ni] and fl[nj * NX + i]):
                    continue
                nk = _idx(l, ni, nj)
                if nk in done:
                    continue
                ng = g + c
                if prefer is not None:
                    ng += prefer(l, ni, nj)
                if ng < dist.get(nk, 1e18):
                    dist[nk] = ng
                    parent[nk] = k
                    heapq.heappush(heap, (ng + self._h(ni, nj, ti, tj), cnt, nk))
                    cnt += 1
            if vm is not None and vm[0][j * NX + i] and vm[1][j * NX + i]:
                ol = 1 - l
                nk = _idx(ol, i, j)
                if nk not in done and fm[ol][j * NX + i]:
                    ng = g + via_cost
                    if ng < dist.get(nk, 1e18):
                        dist[nk] = ng
                        parent[nk] = k
                        heapq.heappush(heap, (ng + self._h(i, j, ti, tj), cnt, nk))
                        cnt += 1
        self.last_nodes = nodes
        self.last_done = done
        if found is None:
            return None
        path = []
        k = found
        while k != -1:
            l, rem = divmod(k, N)
            j, i = divmod(rem, NX)
            path.append((l, i, j))
            k = parent[k]
        path.reverse()
        self._fm = fm
        return path

    @staticmethod
    def _h(i, j, ti, tj):
        dx, dy = abs(i - ti), abs(j - tj)
        return (dx + dy) + (1.4142 - 2) * min(dx, dy)

    # ------------------------------------------------------------------ geometry from a node path
    def polyline(self, path, fm=None):
        """Split at layer changes; merge collinear nodes.  Returns ([(layer, [(x,y),...])], [(x,y) vias])."""
        pieces, vias = [], []
        cur = [path[0]]
        for a, c in zip(path, path[1:]):
            if a[0] != c[0]:
                pieces.append(cur)
                vias.append((a[1] * G, a[2] * G))
                cur = [c]
            else:
                cur.append(c)
        pieces.append(cur)
        out = []
        for pc in pieces:
            pts = [(n[1], n[2]) for n in pc]
            red = [pts[0]]
            for p, q in zip(pts[1:], pts[2:] + [None]):
                if q is None:
                    red.append(p)
                    break
                d1 = (p[0] - red[-1][0], p[1] - red[-1][1])
                d2 = (q[0] - p[0], q[1] - p[1])
                if d1[0] * d2[1] - d1[1] * d2[0] != 0 or (d1[0] * d2[0] + d1[1] * d2[1]) < 0:
                    red.append(p)
            out.append((pc[0][0], [(x * G, y * G) for x, y in red]))
        return out, vias

    def line_free(self, fl, p, q):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (G * 0.5)))
        for k in range(n + 1):
            x = (p[0] + (q[0] - p[0]) * k / n) / G
            y = (p[1] + (q[1] - p[1]) * k / n) / G
            for ii in (math.floor(x), math.ceil(x)):
                for jj in (math.floor(y), math.ceil(y)):
                    if not fl[jj * NX + ii]:
                        return False
        return True

    def pull(self, layer, pts, fm):
        """String-pull a polyline: drop corners whenever the straight line between neighbours is free (conservative test)."""
        fl = fm[layer]
        out = [pts[0]]
        i = 0
        while i < len(pts) - 1:
            k = len(pts) - 1
            while k > i + 1 and not self.line_free(fl, out[-1], pts[k]):
                k -= 1
            out.append(pts[k])
            i = k
        return out


_TR = bytes((1 if c == 48 else 0) if c in (48, 49) else 0 for c in range(256))
