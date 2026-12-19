"""A small two-layer maze router for the synthetic test board (make_synthetic.py).  Standard library only, not for real boards.

0.25 mm grid, A* with 45-degree steps, rip-up and re-route with rising prices until no two nets share copper."""
import heapq
import math
from array import array

P = 0.25
CLR = 0.222      # 0.2 plus what a 45-degree step may cut off a corner


class Router:
    def __init__(self, w, h, radii=(0.125, 0.3, 0.45)):
        self.nx, self.ny = int(w / P) + 1, int(h / P) + 1
        self.n = self.nx * self.ny
        self.radii = radii
        self.hard = {(r, l): array("H", bytes(2 * self.n)) for r in radii for l in (0, 1)}      # pads, zones, holes
        self.soft = {(r, l): array("H", bytes(2 * self.n)) for r in radii for l in (0, 1)}      # tracks and vias
        self.own = {}
        self.hist = {(l): array("f", bytes(4 * self.n)) for l in (0, 1)}
        self.w, self.h = w, h

    def _stamp(self, net, shape, layers, soft, clr=CLR):
        """shape = ('rect', x0, y0, x1, y1) | ('disc', x, y, r) | ('seg', x0, y0, x1, y1, r)"""
        tab = self.soft if soft else self.hard
        for r in self.radii:
            g = r + clr
            if shape[0] == "rect":
                x0, y0, x1, y1 = shape[1:]
                e = g
            elif shape[0] == "disc":
                x0, y0, x1, y1 = shape[1], shape[2], shape[1], shape[2]
                e = g + shape[3]
            else:
                x0, y0, x1, y1 = min(shape[1], shape[3]), min(shape[2], shape[4]), max(shape[1], shape[3]), max(shape[2], shape[4])
                e = g + shape[5]
            e -= 1e-6
            for j in range(max(0, math.ceil((y0 - e) / P)), min(self.ny - 1, math.floor((y1 + e) / P)) + 1):
                y = j * P
                for i in range(max(0, math.ceil((x0 - e) / P)), min(self.nx - 1, math.floor((x1 + e) / P)) + 1):
                    x = i * P
                    if shape[0] == "seg":
                        ax, ay, bx, by = shape[1:5]
                        L = (bx - ax) ** 2 + (by - ay) ** 2
                        t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L)) if L else 0
                        d = math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay))
                    else:
                        d = math.hypot(max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0))
                    if d < e:
                        k = j * self.nx + i
                        for l in layers:
                            tab[(r, l)][k] += 1
                            o = self.own.setdefault(net, {}).setdefault((soft, r, l), {})
                            o[k] = o.get(k, 0) + 1

    def block(self, net, shape, layers=(0, 1), clr=CLR):
        self._stamp(net, shape, layers, False, clr)

    def _lift(self, net, sign):
        for (soft, r, l), o in self.own.get(net, {}).items():
            t = (self.soft if soft else self.hard)[(r, l)]
            for k, c in o.items():
                t[k] += sign * c

    def rip(self, net):
        for key in [k for k in self.own.get(net, {}) if k[0]]:
            t = self.soft[(key[1], key[2])]
            for k, c in self.own[net].pop(key).items():
                t[k] -= c

    def astar(self, src, goal, hw, vr, price, near):
        """src: {(cell, layer)}, goal: set of (cell, layer).  near = (x, y) cells to aim at."""
        nx = self.nx
        H = [self.hard[(hw, 0)], self.hard[(hw, 1)]]
        S = [self.soft[(hw, 0)], self.soft[(hw, 1)]]
        VH, VS = [self.hard[(vr, 0)], self.hard[(vr, 1)]], [self.soft[(vr, 0)], self.soft[(vr, 1)]]
        hist = self.hist
        gx0, gy0, gx1, gy1 = near

        def h(k):
            x, y = k % nx, k // nx
            dx, dy = max(gx0 - x, x - gx1, 0), max(gy0 - y, y - gy1, 0)
            return max(dx, dy) + 0.414 * min(dx, dy)
        best, prev, q = {}, {}, []
        for k, l in src:
            best[(k, l)] = 0.0
            heapq.heappush(q, (h(k), 0.0, k, l, 8))
        steps = ((1, 1.0), (nx + 1, 1.414), (nx, 1.0), (nx - 1, 1.414), (-1, 1.0), (-nx - 1, 1.414), (-nx, 1.0), (-nx + 1, 1.414))
        while q:
            f, g, k, l, d0 = heapq.heappop(q)
            if g > best.get((k, l), 1e18) + 1e-9:
                continue
            if (k, l) in goal:
                path = [(k, l)]
                while (k, l) in prev:
                    k, l = prev[(k, l)]
                    path.append((k, l))
                return path
            x = k % nx
            for d, (s, c) in enumerate(steps):
                m = k + s
                if m < 0 or m >= self.n or abs(m % nx - x) > 1 or H[l][m]:
                    continue
                ng = g + c * (1 + hist[l][m]) + (price * (1 + hist[l][m]) if S[l][m] else 0) + (0.4 if d != d0 and d0 != 8 else 0)
                if ng < best.get((m, l), 1e18) - 1e-9:
                    best[(m, l)] = ng
                    prev[(m, l)] = (k, l)
                    heapq.heappush(q, (ng + h(m), ng, m, l, d))
            o = 1 - l
            if not VH[0][k] and not VH[1][k] and not H[o][k]:
                ng = g + 12 + (price if VS[0][k] or VS[1][k] else 0)
                if ng < best.get((k, o), 1e18) - 1e-9:
                    best[(k, o)] = ng
                    prev[(k, o)] = (k, l)
                    heapq.heappush(q, (ng + h(k), ng, k, o, 8))
        return None

    def cells(self, rects):
        """Grid cells inside rectangles [(x0, y0, x1, y1, layers)]."""
        out = set()
        for x0, y0, x1, y1, layers in rects:
            for j in range(max(0, math.ceil(y0 / P - 1e-6)), min(self.ny - 1, math.floor(y1 / P + 1e-6)) + 1):
                for i in range(max(0, math.ceil(x0 / P - 1e-6)), min(self.nx - 1, math.floor(x1 / P + 1e-6)) + 1):
                    for l in layers:
                        out.add((j * self.nx + i, l))
        return out

    def route(self, nets, log=print, rounds=40):
        """nets: {name: {'hw', 'vr', 'terms': [cells of each pad], 'tree': cells already joined}}.  Returns {name: [paths]}."""
        result = {}
        order = sorted(nets, key=lambda n: (-nets[n]["hw"], nets[n].get("span", 0)))
        price = 2.0
        todo = list(order)
        for rnd in range(rounds):
            for n in todo:
                self.rip(n)
                d = nets[n]
                for m in [n] + d.get("also", []):      # 'also' = another name for the same copper: never an obstacle
                    self._lift(m, -1)
                tree, left, paths = set(d["tree"]), [t for t in d["terms"]], []
                if not tree:
                    tree |= left.pop(0)
                ok = True
                while left:
                    xs = [k % self.nx for k, _ in tree]
                    ys = [k // self.nx for k, _ in tree]
                    box = (min(xs), min(ys), max(xs), max(ys))
                    cx = lambda t: min(max(box[0] - k % self.nx, k % self.nx - box[2], 0) + max(box[1] - k // self.nx, k // self.nx - box[3], 0) for k, _ in t)  # noqa: E731
                    left.sort(key=cx)
                    t = left.pop(0)
                    if t & tree:
                        tree |= t
                        continue
                    H = self.hard
                    free = {(k, l) for k, l in t if not H[(d["hw"], l)][k]} or t
                    p = self.astar(free, tree, d["hw"], d["vr"], price, box)
                    if p is None:
                        ok = False
                        log("  no way for %s" % n)
                        break
                    paths.append(p)
                    tree |= set(p) | t
                for m in [n] + d.get("also", []):
                    self._lift(m, 1)
                for p in paths:
                    for s in self.shapes(p, d["hw"], d["vr"]):
                        self._stamp(n, s[0], s[1], True)
                result[n] = paths if ok else None
            bad = []
            for n in order:
                if result[n] is None:
                    bad.append(n)
                    continue
                d, hit = nets[n], False
                own = [self.own.get(m, {}) for m in [n] + d.get("also", [])]
                sub = lambda r, l, k: sum(o.get((True, r, l), {}).get(k, 0) for o in own)      # noqa: E731
                for p in result[n]:
                    for i, (k, l) in enumerate(p):
                        S = self.soft[(d["hw"], l)][k] - sub(d["hw"], l, k)
                        via = i and p[i - 1][1] != l or i + 1 < len(p) and p[i + 1][1] != l
                        if via:
                            S += sum(self.soft[(d["vr"], m)][k] - sub(d["vr"], m, k) for m in (0, 1))
                        if S:
                            hit = True
                            self.hist[l][k] += 0.6
                if hit:
                    bad.append(n)
            log("round %d: %d nets in conflict, price %.1f" % (rnd + 1, len(bad), price))
            if not bad:
                return result
            dead = [n for n in bad if result[n] is None]
            if rnd > 2 and dead:
                raise SystemExit("router: walled in: " + ", ".join(dead))
            todo = bad[rnd % 3:] + bad[:rnd % 3]
            price = min(price * 1.5, 60)
        raise SystemExit("router: nets still in conflict: " + ", ".join(bad))

    def shapes(self, path, hw, vr):
        out = []
        pts = [(k % self.nx * P, k // self.nx * P, l) for k, l in path]
        i = 0
        while i + 1 < len(pts):
            if pts[i][2] != pts[i + 1][2]:
                out.append((("disc", pts[i][0], pts[i][1], vr), (0, 1)))
                i += 1
                continue
            j = i + 1
            dx, dy = pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]
            while j + 1 < len(pts) and pts[j + 1][2] == pts[i][2] and abs(pts[j + 1][0] - pts[j][0] - dx) < 1e-6 and abs(pts[j + 1][1] - pts[j][1] - dy) < 1e-6:
                j += 1
            out.append((("seg", pts[i][0], pts[i][1], pts[j][0], pts[j][1], hw), (pts[i][2],)))
            i = j
        return out
