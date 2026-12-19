"""Copper geometry for the B.6 board checker: what is joined to what, how wide, and how large.

Everything is measured on real copper shapes (pads, tracks, vias, filled zones, copper graphics), per layer.
Needs KiCad's pcbnew.  Lengths in mm unless a name ends in _iu.

Width of a path   the largest disc that can travel from one terminal to the other without leaving the copper
                  (erode the copper by w/2; are the two terminals still reached by one piece?).  Copper that splits
                  round an obstacle is NOT added up, so the figure is on the safe side.
Landing           the length of copper that crosses a pad's outline (taken 0.1 mm outside it).  This is what a pad
                  with thermal spokes is judged by.
"""
import math
import re

import pcbnew

F, B = pcbnew.F_Cu, pcbnew.B_Cu
LAYERS = (F, B)
NAME = {F: "F.Cu", B: "B.Cu"}
PSET = pcbnew.SHAPE_POLY_SET
ERR = pcbnew.FromMM(0.005)
PLATING = 0.018        # mm: IPC-6012 class 2, thinnest allowed hole plating; used for what a via barrel carries
OZ1 = 0.035            # mm: 1 oz copper (decisions.md 4.3, O5)
REACH = 0.6            # mm: a pad's terminal region reaches this far out, so that a thermal gap does not hide the path


def iu(v):
    return int(round(pcbnew.FromMM(float(v))))


def mm(v):
    return pcbnew.ToMM(int(v))


def norm_net(n):
    """KiCad puts '/' before nets that come from a schematic label."""
    return n[1:] if n.startswith("/") else n


def is_unc(n):
    return n == "" or n.startswith("unconnected-(")


def area(ps):
    return ps.Area() / 1e12


def grown(ps, d):
    q = PSET(ps)
    if d > 0:
        q.Inflate(iu(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
    elif d < 0:
        q.Deflate(iu(-d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
    return q


def inter(a, b):
    q = PSET(a)
    q.BooleanIntersection(b)
    return q


def minus(a, b):
    q = PSET(a)
    q.BooleanSubtract(b)
    return q


def union(polys):
    q = PSET()
    for p in polys:
        q.Append(p)
    q.Simplify()
    return q


def pieces(ps):
    """Split a polygon set into its separate outlines (each with its own holes)."""
    return [_piece(ps, i) for i in range(ps.OutlineCount())]


def _piece(ps, i):
    q = PSET()
    q.AddOutline(ps.COutline(i))
    for h in range(ps.HoleCount(i)):
        q.AddHole(ps.CHole(i, h))
    return q


def touches(a, b):
    ba, bb = a.BBox(), b.BBox()
    if not ba.Intersects(bb):
        return False
    return inter(a, b).Area() > 0


def box(x0, y0, x1, y1):
    q = PSET()
    q.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        q.Append(iu(x), iu(y))
    return q


def poly_of(pts):
    q = PSET()
    q.NewOutline()
    for x, y in pts:
        q.Append(iu(x), iu(y))
    return q


def disc(x, y, r, n=32):
    return poly_of([(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)])


def barrel_area(drill):
    """Copper cross-section of one plated via, mm2."""
    return math.pi * max(drill - PLATING, 0) * PLATING


def ipc_width(I, dT=10.0, k=0.048, oz=1.0):
    """IPC-2221 outer layer, the formula of decisions.md 4.3: I = 0.048 dT^0.44 A^0.725 (A in square mils)."""
    a = (I / (k * dT ** 0.44)) ** (1 / 0.725)
    return a / (1.378 * oz) * 0.0254


def bbox(p):
    b = p.BBox()
    return (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())


def apart(a, b):
    return a[0] > b[2] or b[0] > a[2] or a[1] > b[3] or b[1] > a[3]


def barrel_touches(it, layer, node):
    """Does a via's or plated pad's copper on this layer touch the piece `node`?  (Distance test: fast on big pours.)"""
    p = it.polys[layer]
    c = it.obj.GetPosition()
    if node.Contains(c):
        return True
    bb = p.BBox()
    if not node.Collide(c, int(math.hypot(bb.GetWidth(), bb.GetHeight()) / 2)):
        return False
    return touches(node, p)


class Item:
    __slots__ = ("kind", "net", "obj", "polys", "ref", "num", "pos", "drill", "pth", "bb")

    def __init__(self, kind, net, obj, polys, ref=None, num=None, pos=None, drill=0.0, pth=False):
        self.kind, self.net, self.obj, self.polys, self.ref, self.num = kind, net, obj, polys, ref, num
        self.pos, self.drill, self.pth = pos, drill, pth
        self.bb = {l: bbox(p) for l, p in polys.items()}


def file_nets(path):
    """{uuid: net} of every track, arc, via and board drawing as WRITTEN in the file ('' = none).

    Needed because KiCad gives a track another net when it loads a board: a track labelled UV_SW that lies across GND copper
    comes out of LoadBoard() as GND, and then neither KiCad's rule check nor anything built on pcbnew sees the conflict."""
    text = open(path, encoding="utf-8").read()
    table = dict(re.findall(r'^\s*\(net (\d+) "([^"]*)"\)\s*$', text, re.M))     # only files before KiCad 10 number their nets
    out = {}
    for m in re.finditer(r'^\s*\((?:segment|arc|via|gr_line|gr_rect|gr_poly|gr_circle|gr_arc|gr_curve)\b.*?\(uuid "([^"]+)"\)', text, re.M | re.S):
        n = re.search(r'\(net (?:"([^"]*)"|(\d+))\)', m.group(0))
        out[m.group(1)] = "" if n is None else n.group(1) if n.group(1) is not None else table.get(n.group(2), "")
    return out


class Copper:
    def __init__(self, board, written=None):
        """written = file_nets(): the nets the file gives to tracks and vias; they win over what pcbnew made of them at load."""
        self.board = board
        self.renamed, self.unread = [], 0
        self.written = written or {}
        self.items = []
        self.by_net = {}
        self._cache = {}
        self._graphs = {}
        self.gfx = []
        err = pcbnew.FromMM(0.005)
        for fp in board.GetFootprints():
            for p in fp.Pads():
                polys = {}
                for l in LAYERS:
                    if p.IsOnLayer(l) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                        q = PSET()
                        p.TransformShapeToPolygon(q, l, 0, err, pcbnew.ERROR_INSIDE)
                        q.Simplify()
                        if q.Area() > 0:
                            polys[l] = q
                if polys:
                    pos = p.GetPosition()
                    self._add(Item("pad", norm_net(p.GetNetname()), p, polys, fp.GetReference(), p.GetNumber(),
                                   (mm(pos.x), mm(pos.y)), mm(min(p.GetDrillSize().x, p.GetDrillSize().y)),
                                   p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))
            for g in fp.GraphicalItems():
                self._gfx(g, fp.GetReference())
        for t in board.GetTracks():
            polys = {}
            via = t.GetClass() == "PCB_VIA"
            for l in LAYERS:
                if via or t.IsOnLayer(l):
                    q = PSET()
                    t.TransformShapeToPolygon(q, l, 0, err, pcbnew.ERROR_INSIDE)
                    if q.Area() > 0:
                        polys[l] = q
            pos = t.GetPosition()
            name = norm_net(t.GetNetname())
            if written is not None:
                w = written.get(t.m_Uuid.AsString())
                if w is None:
                    self.unread += 1
                elif norm_net(w) != name:
                    self.renamed.append((norm_net(w), name, mm(pos.x), mm(pos.y)))
                    name = norm_net(w)
            self._add(Item("via" if via else "track", name, t, polys, pos=(mm(pos.x), mm(pos.y)),
                           drill=mm(t.GetDrillValue()) if via else 0.0, pth=via))
        for z in board.Zones():
            if z.GetIsRuleArea():
                continue
            polys = {}
            for l in LAYERS:
                if z.IsOnLayer(l) and z.HasFilledPolysForLayer(l):
                    q = PSET(z.GetFilledPolysList(l))
                    if q.OutlineCount():
                        q.Simplify()
                        polys[l] = q
            if polys:
                self._add(Item("fill", norm_net(z.GetNetname()), z, polys))
        for d in board.GetDrawings():
            self._gfx(d, None)

    def _add(self, it):
        self.items.append(it)
        self.by_net.setdefault(it.net, []).append(it)

    def _gfx(self, g, ref):
        """Copper graphics.  A net-tie footprint joins its two pads with one of these; it carries no net of its own."""
        if g.GetClass() not in ("PCB_SHAPE", "FP_SHAPE", "PCB_TEXT", "PCB_TEXTBOX", "FP_TEXT"):
            return
        for l in LAYERS:
            if g.IsOnLayer(l):
                q = PSET()
                g.TransformShapeToPolygon(q, l, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                q.Simplify()
                if q.Area() > 0:
                    net = norm_net(g.GetNetname()) if hasattr(g, "GetNetname") and g.GetNetname() else None
                    if ref is None:              # KiCad hands nets to drawings as well: go by the file
                        net = norm_net(self.written.get(g.m_Uuid.AsString(), net or "")) or None
                    if net:
                        self._add(Item("gfx", net, g, {l: q}, ref))
                    else:
                        self.gfx.append(Item("gfx", None, g, {l: q}, ref))

    # ------------------------------------------------------------------------------------------------ net copper
    def net_poly(self, net, layer, skip=None):
        key = (net, layer)
        if skip is None and key in self._cache:
            return self._cache[key]
        q = union([it.polys[layer] for it in self.by_net.get(net, []) if layer in it.polys and not (skip and skip(it))])
        if skip is None:
            self._cache[key] = q
        return q

    def pads(self, ref, pred=None):
        return [it for its in self.by_net.values() for it in its if it.kind == "pad" and it.ref == ref and (pred is None or pred(it))]

    def barrels(self, net):
        return [it for it in self.by_net.get(net, []) if it.pth]

    # ------------------------------------------------------------------------------------------------ path width
    def graph(self, net, w, layers=LAYERS, skip=None, cut=None):
        """Nodes = pieces of the net's copper that a disc of diameter w can move in; edges = plated barrels."""
        key = (net, round(w, 4), tuple(layers)) if skip is None and cut is None else None
        if key in self._graphs:
            return self._graphs[key]
        nodes = []
        for l in layers:
            base = self.net_poly(net, l, skip)
            if cut is not None:
                base = minus(base, cut)
            for p in pieces(grown(base, -w / 2) if w > 0 else base):
                nodes.append((l, grown(p, w / 2) if w > 0 else p))
        edges = []
        boxes = [bbox(p) for _, p in nodes]
        for b in self.barrels(net):
            if skip and skip(b) or not b.polys:
                continue
            hit = []
            for i, (l, p) in enumerate(nodes):
                if l in b.polys and not apart(b.bb[l], boxes[i]) and barrel_touches(b, l, p):
                    hit.append(i)
            if len(hit) > 1:
                cap = 1e9 if b.kind == "pad" else barrel_area(b.drill)
                edges += [(hit[0], h, cap) for h in hit[1:]]
        if key is not None:
            if len(self._graphs) > 40:
                self._graphs.clear()
            self._graphs[key] = (nodes, edges)
        return nodes, edges

    @staticmethod
    def terminal(pads, reach=REACH):
        """Terminal region per layer: the pads' copper, grown by `reach`."""
        out = {}
        for it in pads:
            for l, p in it.polys.items():
                out.setdefault(l, []).append(grown(p, reach))
        return out

    @staticmethod
    def _hits(nodes, term):
        return {i for i, (l, p) in enumerate(nodes) if any(touches(p, t) for t in term.get(l, []))}

    def joined(self, net, ta, tb, w, layers=LAYERS, skip=None, cut=None):
        nodes, edges = self.graph(net, w, layers, skip, cut)
        a, b = self._hits(nodes, ta), self._hits(nodes, tb)
        if len(layers) == 1:
            return bool(a & b)
        adj = {}
        for i, j, _ in edges:
            adj.setdefault(i, set()).add(j)
            adj.setdefault(j, set()).add(i)
        seen, todo = set(a), list(a)
        while todo:
            for j in adj.get(todo.pop(), ()):
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        return bool(seen & b)

    def width(self, net, ta, tb, layers=LAYERS, top=12.0, skip=None):
        """Largest disc diameter that gets from ta to tb (0 = no path at all); measured to 0.02 mm, capped at `top`."""
        if not self.joined(net, ta, tb, 0.0, layers, skip):
            return 0.0
        lo, hi = 0.0, top
        if self.joined(net, ta, tb, top, layers, skip):
            return top
        while hi - lo > 0.02:
            m = (lo + hi) / 2
            if self.joined(net, ta, tb, m, layers, skip):
                lo = m
            else:
                hi = m
        return lo

    def via_flow(self, net, ta, tb, w):
        """Plated copper (mm2) that can carry current between the layers on the way from ta to tb, using only copper at
        least w wide.  1e9 = the path never depends on a via."""
        nodes, edges = self.graph(net, w)
        a, b = self._hits(nodes, ta), self._hits(nodes, tb)
        if a & b:
            return 1e9
        n = len(nodes)
        S, T = n, n + 1
        cap = {}

        def add(i, j, c):
            cap[(i, j)] = cap.get((i, j), 0) + c
            cap[(j, i)] = cap.get((j, i), 0) + c
        for i, j, c in edges:
            add(i, j, c)
        for i in a:
            add(S, i, 1e9)
        for i in b:
            add(i, T, 1e9)
        nb = {}
        for i, j in cap:
            nb.setdefault(i, set()).add(j)
        flow = 0.0
        for _ in range(500):
            prev, todo = {S: None}, [S]
            while todo and T not in prev:
                i = todo.pop(0)
                for j in nb.get(i, ()):
                    if j not in prev and cap[(i, j)] > 1e-9:
                        prev[j] = i
                        todo.append(j)
            if T not in prev:
                break
            path, j = [], T
            while prev[j] is not None:
                path.append((prev[j], j))
                j = prev[j]
            f = min(cap[e] for e in path)
            for i, j in path:
                cap[(i, j)] -= f
                cap[(j, i)] += f
            flow += f
        return flow

    # ------------------------------------------------------------------------------------------------ landings
    def ring(self, it, layer, off=0.1, step=0.05):
        """(copper length crossing the pad's outline, outline length), mm, taken `off` outside the pad."""
        if layer not in it.polys:
            return 0.0, 0.0
        key = ("ring", id(it), layer, off, step)
        if key in self._cache:
            return self._cache[key]
        net = self.net_poly(it.net, layer)
        g = grown(it.polys[layer], off)
        tot = hit = 0.0
        for o in range(g.OutlineCount()):
            c = g.COutline(o)
            n = c.PointCount()
            for k in range(n):
                p, q = c.CPoint(k), c.CPoint((k + 1) % n)
                L = math.hypot(q.x - p.x, q.y - p.y) / 1e6
                m = max(1, int(math.ceil(L / step)))
                for s in range(m):
                    f = (s + 0.5) / m
                    tot += L / m
                    if net.Contains(pcbnew.VECTOR2I(int(p.x + f * (q.x - p.x)), int(p.y + f * (q.y - p.y)))):
                        hit += L / m
        self._cache[key] = (hit, tot)
        return hit, tot

    # ------------------------------------------------------------------------------------------------ connectivity
    def islands(self, net, skip=None, cut=None):
        """Groups of pads of one net that copper really joins: [set of pad indices], plus the pad list."""
        nodes, edges = self.graph(net, 0.0, LAYERS, skip, cut)
        parent = list(range(len(nodes)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, j, _ in edges:
            parent[find(i)] = find(j)
        pads = [it for it in self.by_net.get(net, []) if it.kind == "pad" and not (skip and skip(it))]
        groups = {}
        boxes = [bbox(p) for _, p in nodes]
        for k, it in enumerate(pads):
            roots = set()
            for l, p in it.polys.items():
                if cut is not None:
                    p = minus(p, cut)
                    if p.Area() <= 0:
                        continue
                for i, (nl, np_) in enumerate(nodes):
                    if nl == l and not apart(it.bb[l], boxes[i]) and (barrel_touches(it, l, np_) if cut is None else touches(np_, p)):
                        roots.add(find(i))
            if not roots:
                roots = {"none%d" % k}
            roots = list(roots)
            for r in roots[1:]:
                if isinstance(r, int) and isinstance(roots[0], int):
                    parent[find(r)] = find(roots[0])
            groups[k] = roots[0]
        out = {}
        for k, r in groups.items():
            out.setdefault(find(r) if isinstance(r, int) else r, []).append(k)
        return list(out.values()), pads

    def shorts(self):
        """Different nets whose copper overlaps on one layer: [(net a, net b, layer, x, y)]."""
        out = []
        for l in LAYERS:
            nets = [(n, self.net_poly(n, l)) for n in self.by_net if n != ""]
            nets = [(n, p, p.BBox()) for n, p in nets if p.OutlineCount()]
            nets.sort(key=lambda t: t[1].TotalVertices(), reverse=True)
            big = nets[0] if nets else None
            rest = nets[1:]
            suspects = []
            if big:
                allp = PSET()
                for _, p, _ in rest:
                    allp.Append(p)
                if inter(big[1], allp).Area() > 1e6:          # 1e-6 mm2
                    suspects += [(big, r) for r in rest]
            for i in range(len(rest)):
                for j in range(i + 1, len(rest)):
                    if rest[i][2].Intersects(rest[j][2]):
                        suspects.append((rest[i], rest[j]))
            for a, b in suspects:
                q = inter(a[1], b[1])
                if q.Area() > 1e6:
                    c = q.BBox().Centre()
                    out.append((a[0], b[0], l, mm(c.x), mm(c.y)))
        return out

    def gap(self, net_a, polys_b, layers=LAYERS, top=60.0):
        """Smallest distance (mm) on one layer between net_a's copper and polygons {layer: poly}; None if above `top`.
        Between two shapes that do not touch, the shortest way always starts at a corner of one of them."""
        best = None
        for l in layers:
            a = self.net_poly(net_a, l)
            b = polys_b.get(l)
            if not a.OutlineCount() or b is None or not b.OutlineCount():
                continue
            if touches(a, b):
                return 0.0
            for p, q in ((a, b), (b, a)):
                lines = [q.COutline(i) for i in range(q.OutlineCount())] + [q.CHole(i, j) for i in range(q.OutlineCount()) for j in range(q.HoleCount(i))]
                for i in range(p.OutlineCount()):
                    c = p.COutline(i)
                    for k in range(c.PointCount()):
                        v = c.CPoint(k)
                        d = min(mm(n.Distance(v)) for n in lines)
                        if best is None or d < best:
                            best = d
        return best if best is not None and best <= top else None
