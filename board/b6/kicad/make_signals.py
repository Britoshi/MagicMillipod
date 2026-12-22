#!/usr/bin/env python3
"""Draws the signal wires on magicmillipod_b6.kicad_pcb.  Run after make_power.py (brief K), with KiCad's Python:
    sh build.sh ; $KPY make_power.py ; $KPY make_signals.py
Order: (1) the current-carrying nets, one at a time, at the widths below; (2) every other net together, by negotiated
congestion (sig_router.c: PathFinder, McMurchie & Ebeling 1995, A* inside; compiled here with clang into build/);
(3) GND pieces still apart after the fill; a via in any fill island that hangs on one pad.
Every GND pad is wired in (2), so the fill does not have to carry it.  Widths follow IPC-2221 (the W table of check_board.py) with margin.
Safe to rerun: the power board is kept in build/power.kicad_pcb and always the starting point.  make_power.py's copper is
never touched: it, the H rule areas and the board edge are walls."""
import collections
import json
import math
import os
import re
import shutil
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)     # python -I leaves the script's folder off the path
import mm_ids  # noqa: E402
BUILD = os.path.join(HERE, 'build')
OUT = os.path.join(HERE, 'magicmillipod_b6.kicad_pcb')
BASE = os.path.join(BUILD, 'power.kicad_pcb')
MARK = 'signals by make_signals.py'
PRO = [os.path.join(HERE, 'magicmillipod_b6.' + e) for e in ('kicad_pro', 'kicad_prl')]
KEEP = {p: open(p, 'rb').read() for p in PRO if os.path.exists(p)}
PLC = json.load(open(os.path.join(ROOT, 'design', 'placement.json')))
mm, tomm, FCU, BCU = pcbnew.FromMM, pcbnew.ToMM, pcbnew.F_Cu, pcbnew.B_Cu
CU = (FCU, BCU)

def fixed_uuids(path):
    """Give every item in the board file a UUID made from its own content.  make_power.py's UUIDs are new on every run, and
    KiCad uses them (a) to decide which of two zones of equal priority gets the copper where they overlap, so the filled
    areas differed from run to run, and (b) to order the items in the file.  With these both are the same every time."""
    text = open(path).read()
    stack, found, tops = [], [], []          # open brackets; (uuid span, its item, its top-level item)
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|\(|\)', text):
        if m.group() == '(':
            stack.append([m.start(), []])
        elif m.group() == ')':
            start, mine = stack.pop()
            body = text[start:m.end()]
            if body.startswith('(uuid '):
                stack[-1][1].append((start, m.end()))
            else:
                for span in mine:
                    found.append((span, body, len(tops)))
            if len(stack) == 1:
                tops.append(body)

    def bare(t):
        t = re.sub(r'\(uuid "[^"]*"\)', '', t)
        i = t.find('(filled_polygon')
        return t if i < 0 else t[:i]        # a zone's fill comes last and is what KiCad makes from it
    seen, new = collections.Counter(), {}
    for span, body, top in sorted(found, key=lambda f: (bare(tops[f[2]]), bare(f[1]), f[0])):
        key = (bare(tops[top]), bare(body))
        seen[key] += 1
        new[span] = '(uuid "%s")' % mm_ids.item_uuid('board', *key, seen[key])
    out, last = [], 0
    for (a, z), rep_ in sorted(new.items()):
        out += [text[last:a], rep_]
        last = z
    open(path, 'w').write(''.join(out) + text[last:])


b = pcbnew.LoadBoard(OUT)
if b.GetTitleBlock().GetComment(8) != MARK:
    shutil.copy2(OUT, BASE)
    shutil.copy2(PRO[0], BASE[:-len('pcb')] + 'pro')
    fixed_uuids(BASE)
b = pcbnew.LoadBoard(BASE)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())


# ------------------------------------------------------------------ geometry
def contour(ps, i=0):
    o = ps.COutline(i)
    return [(tomm(o.CPoint(j).x), tomm(o.CPoint(j).y)) for j in range(o.PointCount())]


def item_poly(t, layer):
    s = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(s, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
    return s


class Item:
    def __init__(self, net, kind, layers, polys, ref='', num='', pos=(0, 0)):
        self.net, self.kind, self.layers, self.polys, self.ref, self.num, self.pos = net, kind, layers, polys, ref, num, pos


def order(i):
    """A sort key made of geometry only.  KiCad saves tracks, zones and footprints in the order of their UUIDs, which are new
    on every run, so nothing that reaches the router may keep the board's own order."""
    return (i.net, i.kind, i.ref, i.num, i.layers,
            tuple(tuple((round(x, 4), round(y, 4)) for k in range(i.polys[l].OutlineCount()) for x, y in contour(i.polys[l], k)) for l in i.layers))


def footprints():
    return sorted(b.GetFootprints(), key=lambda f: f.GetReference())


def items():
    out = []
    for f in footprints():
        for p in f.Pads():
            npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            polys = {l: item_poly(p, l) for l in CU if p.IsOnLayer(l) or npth}
            out.append(Item('' if npth else p.GetNetname(), 'npth' if npth else 'pad', tuple(polys), polys,
                            f.GetReference(), p.GetNumber(), (tomm(p.GetPosition().x), tomm(p.GetPosition().y))))
    for t in b.GetTracks():
        ls = CU if t.GetClass() == 'PCB_VIA' else (t.GetLayer(),)
        out.append(Item(t.GetNetname(), 'via' if t.GetClass() == 'PCB_VIA' else 'track', tuple(ls), {l: item_poly(t, l) for l in ls},
                        pos=(tomm(t.GetPosition().x), tomm(t.GetPosition().y))))
    return sorted(out, key=order)


def zone_items():
    """(walls, fills): the outlines of every non-GND copper area, and the filled pieces of every area."""
    walls, fills = [], []
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        l = FCU if z.IsOnLayer(FCU) else BCU
        if z.GetNetname() != 'GND':
            s = pcbnew.SHAPE_POLY_SET(z.Outline())
            s.Fracture()
            for i in range(s.OutlineCount()):
                p = pcbnew.SHAPE_POLY_SET()
                p.AddOutline(s.COutline(i))
                walls.append(Item(z.GetNetname(), 'zone', (l,), {l: p}))
        s = z.GetFilledPolysList(l)
        for i in range(s.OutlineCount()):
            p = pcbnew.SHAPE_POLY_SET()
            p.AddOutline(s.COutline(i))
            fills.append(Item(z.GetNetname(), 'fill', (l,), {l: p}))
    return sorted(walls, key=order), sorted(fills, key=order)


def touch(a, c):
    for l in a.layers:
        if l in c.polys:
            if not a.polys[l].BBox().Intersects(c.polys[l].BBox()):
                continue
            s = pcbnew.SHAPE_POLY_SET(a.polys[l])
            s.BooleanIntersection(c.polys[l])
            if s.OutlineCount():
                return True
    return False


def clusters(its, hold=('pad',)):
    """its: one net's items.  Returns lists of items joined by copper, only those holding a pad."""
    par = list(range(len(its)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    boxes = [{l: i.polys[l].BBox() for l in i.layers} for i in its]
    for i in range(len(its)):
        for j in range(i + 1, len(its)):
            if find(i) != find(j) and any(l in boxes[j] and boxes[i][l].Intersects(boxes[j][l]) for l in boxes[i]) and touch(its[i], its[j]):
                par[find(i)] = find(j)
    g = collections.defaultdict(list)
    for i, it in enumerate(its):
        g[find(i)].append(it)
    return [c for c in g.values() if any(i.kind in hold for i in c)]


def by_net(all_items):
    d = collections.defaultdict(list)
    for i in all_items:
        d[i.net].append(i)
    return d


# No via copper within 0.1 mm (fab/check_fab.py) of the copper of any pad of a factory-soldered part (SMD attribute), whatever
# the nets: solder runs into a via in or at a pad.  Vias are placed with VIA_PAD_GAP, a little more than the limit.
VIA_PAD_GAP = 0.15


SMD_PADS = []


def smd_pads():
    """The copper outlines of every pad of every factory-soldered part, in an order made of geometry only (parts never move)."""
    if not SMD_PADS:
        SMD_PADS.extend(item_poly(p, l) for f in footprints() if f.GetAttributes() & pcbnew.FP_SMD
                        for p in sorted(f.Pads(), key=lambda p: (p.GetNumber(), p.GetPosition().x, p.GetPosition().y))
                        for l in CU if p.IsOnLayer(l))
    return SMD_PADS


def rule_areas():
    """The board's rule areas and those inside footprints (the tooling holes' copper-free discs)."""
    return [z for z in list(b.Zones()) + [z for f in footprints() for z in f.Zones()] if z.GetIsRuleArea()]


# GND pads that KiCad's rule check found starved of thermal spokes: other nets stay this much further off them
STARVED = {('U6', '10'), ('U6', '1'), ('JP1', '2'), ('R27', '2'), ('SW3', '2'), ('SW4', '2'), ('C28', '2'), ('C29', '2')}
STARVED_EXTRA = 0.6
SOUND = (0.8, 24.5, 51.8, 54.2)        # make_power.py's sound ground pour (gate G7); its neck to U5 is x 23.9 to 26.6
# where a GND wire may not go, so the sound ground stays joined to the rest at U5's pad only: (layers, no vias, box)
GND_BAN = [(1, 0, (SOUND[0] - 0.6, SOUND[1] - 0.6, SOUND[2] + 0.6, SOUND[1])),
           (1, 0, (SOUND[0] - 0.6, SOUND[1], SOUND[0], SOUND[3])), (1, 0, (SOUND[2], SOUND[1], SOUND[2] + 0.6, SOUND[3])),
           (1, 0, (SOUND[0] - 0.6, SOUND[3], 23.9, SOUND[3] + 0.6)), (1, 0, (26.6, SOUND[3], SOUND[2] + 0.6, SOUND[3] + 0.6)),
           (0, 1, (SOUND[0] - 0.9, SOUND[1] - 0.9, SOUND[2] + 0.9, SOUND[3] + 0.9))]


# ------------------------------------------------------------------ the router job
def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


BODY = {p['ref']: p['body'] for p in PLC['parts'] if p.get('body')}
# hard keep-outs for new wires (BOARD_NOTES.md section 3): (layer mask 1 top / 2 bottom, rectangle)
KEEPOUT = [(1, BODY[r]) for r in ('J2', 'J7', 'Q3', 'Q4', 'Q5')] + [
    (1, (80.0, 72.5, 92.0, 80.0)),       # where the strip's GND wire enters the fill (gate W.GND)
    (1, (23.9, 53.6, 26.6, 57.0))]       # the sound ground's neck to U5 (gate G7)
SOFT = [(1, 1.5, 0.8, 24.5, 51.8, 54.2),     # top, over the sound board's own ground pour
        (1, 1.0, 68.0, 58.0, 95.0, 90.0),    # top, round the W.GND path
    (1, 8.0, 24.0, 64.0, 58.0, 96.0)]   # top, round U11's tab: its GND area is the heatsink (gate G3, 600 mm2)


WHERE = []
def run(nets, w, clear, sclear, via=0.6, viacost=15, iters=60, extra_keep=(), log=False):
    """nets: {net name: [cluster, ...]}.  Returns (segments, vias, failed {net: n}, conflicting nets)."""
    walls, _ = zone_items()
    its = items() + walls
    codes = {}
    code = lambda n: codes.setdefault(n, len(codes))
    lines = ['G %g %g %g %g %g %d' % (w, clear, via, sclear, viacost, iters)]
    ids = {}

    def poly(pid, mask, netc, vb, extra, pts):
        lines.append('P %d %d %d %d %g %d %s' % (pid, mask, netc, vb, extra, len(pts), ' '.join('%.3f %.3f' % p for p in pts)))

    def emit(it):
        if id(it) in ids:
            return ids[id(it)]
        pid = ids[id(it)] = len(ids)
        netc = code(it.net) if it.net else -2
        same = len(it.layers) == 2 and it.kind in ('pad', 'via', 'npth')
        groups = [(3, it.layers[0])] if same else [(1 if l == FCU else 2, l) for l in it.layers]
        for mask, l in groups:
            for i in range(it.polys[l].OutlineCount()):
                poly(pid, mask, netc, 1 if it.kind in ('pad', 'via', 'npth') else 0,
                     0.05 if it.kind == 'npth' else STARVED_EXTRA if w < 1 and it.kind == 'pad' and (it.ref, it.num) in STARVED else 0.0,
                     contour(it.polys[l], i))
        return pid
    for it in its:
        emit(it)
    for s in smd_pads():        # layer mask 0: walls for vias only, for every net (a one-net job skips its own large pads)
        for i in range(s.OutlineCount()):
            poly(-1, 0, -2, 1, VIA_PAD_GAP - clear, contour(s, i))
    for z in rule_areas():
        if z.GetDoNotAllowTracks():
            mask = (1 if z.IsOnLayer(FCU) else 0) + (2 if z.IsOnLayer(BCU) else 0)
            poly(-1, mask, -2, 1, -clear, contour(z.Outline()))
    for mask, r in KEEPOUT + list(extra_keep):
        if list(nets) == ['GND'] and r[:2] == (23.9, 53.6):      # the neck is the sound return's own way to U5
            continue
        poly(-1, mask, -2, 0, -clear, box(*r))
    for f in footprints():      # stay off through-hole GND pads, so their thermal spokes keep their copper
        for p in f.Pads():
            if p.GetNetname() == 'GND' and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and w < 1:
                bb = p.GetBoundingBox()
                lines.append('K 3 4 %g %g %g %g' % (tomm(bb.GetX()) - 0.9, tomm(bb.GetY()) - 0.9, tomm(bb.GetRight()) + 0.9, tomm(bb.GetBottom()) + 0.9))
    for s in SOFT:
        lines.append('K %d %g %g %g %g %g' % s)
    for mask, novia, r in GND_BAN:
        lines.append('B %d %d %d %g %g %g %g' % ((code('GND'), mask, novia) + r))
    for f in footprints():      # the sound board's own ground pins: no bottom wire from outside reaches them
        for p in f.Pads():
            if f.GetReference() == 'U2' and p.GetNetname() == 'GND':
                x_, y_ = tomm(p.GetPosition().x), tomm(p.GetPosition().y)
                lines.append('B %d 2 0 %g %g %g %g' % (code('GND'), x_ - 1.6, y_ - 1.6, x_ + 1.6, y_ + 1.6))
    for n, cls in nets.items():
        parts = []
        for c in cls:
            k = [emit(i) for i in c]
            parts.append('%d %s' % (len(k), ' '.join(map(str, k))))
        lines.append('N %d %d %s' % (code(n), len(cls), ' '.join(parts)))
    job, res = os.path.join(BUILD, 'sig_job.txt'), os.path.join(BUILD, 'sig_routes.txt')
    open(job, 'w').write('\n'.join(lines) + '\n')
    p = subprocess.run([ROUTER, job, res], stderr=None if log else subprocess.DEVNULL)
    if p.returncode:
        raise SystemExit('router failed %d' % p.returncode)
    name = {v: k for k, v in codes.items()}
    segs, vias, failed, bad = [], [], {}, []
    for ln in open(res):
        f = ln.split()
        if f[0] == 'S':
            segs.append((name[int(f[1])], FCU if f[2] == '0' else BCU, tuple(map(float, f[3:]))))
        elif f[0] == 'V':
            vias.append((name[int(f[1])], float(f[2]), float(f[3])))
        elif f[0] == 'F':
            failed[name[int(f[1])]] = int(f[2])
        elif f[0] == 'X':
            WHERE.append((name[int(f[1])], 'TB'[int(f[2])], float(f[3]), float(f[4])))
        elif f[0] == 'C':
            bad.append(name[int(f[1])])
    return segs, vias, failed, bad


def add_track(netname, layer, width, x0, y0, x1, y1):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
    t.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
    t.SetWidth(mm(width))
    t.SetLayer(layer)
    t.SetNet(b.FindNet(netname))
    b.Add(t)


def add_via(netname, x, y, dia=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(FCU, BCU)
    v.SetWidth(mm(dia))
    v.SetDrill(mm(drill))
    v.SetNet(b.FindNet(netname))
    b.Add(v)


def via_fits(netname, x, y, dia, its):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for k in range(16):
        s.Append(mm(x + (dia / 2 + 0.21) * math.cos(k * math.pi / 8)), mm(y + (dia / 2 + 0.21) * math.sin(k * math.pi / 8)))
    me = Item(netname, 'via', CU, {l: s for l in CU})
    if any(z.GetDoNotAllowVias() and touch(me, Item('', 'area', CU, {l: z.Outline() for l in CU})) for z in rule_areas()):
        return False
    pt = pcbnew.VECTOR2I(mm(x), mm(y))
    if any(p.Collide(pt, mm(dia / 2 + VIA_PAD_GAP)) for p in smd_pads()):
        return False
    return not any(i.net != netname and touch(me, i) for i in its)


def draw(segs, vias, width):
    for n, l, p in segs:
        add_track(n, l, width, *p)
    for n, x, y in vias:
        add_via(n, x, y)


def stitch_islands():
    """A piece of GND fill that holds one through-hole GND pad and nothing else (no via, no track) hangs on that pad alone
    (KiCad then reports its thermal spokes as going to an isolated island): give it one via into the GND fill or a GND track
    on the other layer.  Returns the number of vias added."""
    save()
    all_ = items()
    fills = [i for i in zone_items()[1] if i.net == 'GND']
    ties = [i for i in all_ if i.net == 'GND' and i.kind in ('via', 'track')]
    pads = [i for i in all_ if i.net == 'GND' and i.kind == 'pad' and len(i.layers) == 2]
    holes = [i.pos for i in all_ if i.kind == 'via']
    added = 0
    for f in fills:
        l = f.layers[0]
        if any(touch(f, t) for t in ties) or sum(touch(f, p) for p in pads) != 1:
            continue
        other = [o for o in fills + ties if o.layers[0] != l and o.kind != 'via']
        box_ = f.polys[l].BBox()
        x0, y0, x1, y1 = (tomm(v) for v in (box_.GetX(), box_.GetY(), box_.GetRight(), box_.GetBottom()))
        spots = [(round(x0 + 0.1 * i, 3), round(y0 + 0.1 * j, 3)) for i in range(int((x1 - x0) * 10) + 1) for j in range(int((y1 - y0) * 10) + 1)]
        for x, y in spots:
            pt = pcbnew.VECTOR2I(mm(x), mm(y))
            if not f.polys[l].Collide(pt) or not any(o.polys[o.layers[0]].Collide(pt) for o in other):
                continue
            if via_fits('GND', x, y, 0.6, all_) and all(math.dist((x, y), p.pos) > 1.2 for p in pads) \
                    and all(math.dist((x, y), v) >= 0.9 for v in holes):
                add_via('GND', x, y)
                holes.append((x, y))
                added += 1
                print('  stitched a GND island at', x, y)
                break
        else:
            print('  GND island with no room for a via, bbox', round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))
    return added


def drop_dangling():
    """Remove every GND via that, on KiCad's own fill, has copper (fill, track or pad) on fewer than two layers."""
    save()
    others = [i for i in items() + zone_items()[1] if i.net == 'GND' and i.kind != 'via']
    drop = []
    for t in b.GetTracks():
        if t.GetClass() != 'PCB_VIA' or t.GetNetname() != 'GND':
            continue
        me = Item('GND', 'via', CU, {l: item_poly(t, l) for l in CU})
        if len({l for o in others for l in o.layers if touch(Item('GND', 'via', (l,), {l: me.polys[l]}), o)}) < 2:
            drop.append(t)
    for t in sorted(drop, key=lambda t: (t.GetPosition().x, t.GetPosition().y)):
        print('  removed a GND via with nothing on one side at', tomm(t.GetPosition().x), tomm(t.GetPosition().y))
        b.Delete(t)
    return len(drop)


def save():
    """Fill and write the board, then read it back with content-made UUIDs and fill again.  New tracks have random UUIDs,
    and the filler's corner points follow the order of the items, so only a re-read board gives the same fill every run."""
    global b
    b.GetTitleBlock().SetComment(8, MARK)
    for again in (True, False):
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(OUT, b)
        fixed_uuids(OUT)
        for p, data in KEEP.items():
            open(p, 'wb').write(data)
        if again:
            b = pcbnew.LoadBoard(OUT)


ROUTER = os.path.join(BUILD, 'sig_router')
subprocess.run(['clang', '-O3', '-ffast-math', '-o', ROUTER, os.path.join(HERE, 'sig_router.c')], check=True)

# ------------------------------------------------------------------ stage 1: the nets that carry current
# (net, from ref.pad, to ref.pad, width mm); widths tried in turn if the first does not fit
STAGE1 = [
    ('GND', 'U5.2', 'U2.2', (1.0, 0.8, 0.6)),       # the sound board's return (W.GND 1 A), inside its own pour
    ('SRC_S', 'Q1.1', 'Q2.1', (2.0, 1.5)),
    ('VIN_SETUP', 'J1.1', 'F1.1', (2.5, 2.0, 1.5)),
    ('VIN_SETUP_F', 'F1.2', 'Q1.5', (2.5, 2.0, 1.5)),
    ('VIN_PROT', 'Q2.5', 'U5.1', (1.5, 1.0, 0.8)),
    ('VIN_PROT', 'Q2.5', 'U3.1', (1.5, 1.0, 0.8)),
    ('VIN_PROT', 'Q2.5', 'U11.1', (1.0, 0.6)),
    ('+5V', 'U3.3', 'J6.1', (1.5, 1.2, 0.8)),
    ('+5V', 'U3.3', 'J5.1', (1.5, 1.2, 0.8)),
    ('+5V', 'U3.3', 'J4.1', (1.5, 1.2, 0.8)),
    ('GND', 'U3.2', 'J6.3', (1.5, 1.0, 0.6)),
    ('GND', 'U3.2', 'J5.3', (1.5, 1.0, 0.6)),
    ('GND', 'U3.2', 'J4.3', (1.5, 1.0, 0.6)),
    ('+5V_SFX', 'U5.3', 'U2.1', (1.2, 0.8, 0.5)),
    ('V8_REG', 'U11.3', 'D7.2', (0.8, 0.5)),
    ('V8_REG', 'D7.2', 'R42.1', (0.5,)),
    ('VIN_MEGA', 'D7.1', 'J16.8', (0.8, 0.5)),
    ('SPK_P', 'J10.1', 'J11.1', (0.6, 0.4)),
    ('SPK_N', 'J10.2', 'J11.2', (0.6, 0.4)),
]
# the three source pads side by side of Q1 and Q2, joined by one bar each
for x, ys in ((13.04, (89.44, 91.98)), (31.05, (91.68, 94.2))):
    add_track('SRC_S', FCU, 1.0, x, ys[0], x, ys[1])
report = []
for n, a, z, widths in STAGE1:
    cl = clusters(by_net(items() + (zone_items()[1] if n != 'GND' else []))[n])    # GND: draw the return even where the fill joins
    has = lambda c, pin: any(i.kind == 'pad' and '%s.%s' % (i.ref, i.num) == pin for i in c)
    ca, cz = next(c for c in cl if has(c, a)), next(c for c in cl if has(c, z))
    if ca is cz:
        report.append((n, a, z, 'already joined'))
        continue
    for w in widths:
        segs, vias, failed, bad = run({n: [ca, cz]}, w, 0.25, 0.25, via=0.8, viacost=3000 if w >= 2 else 250, iters=1)
        if not failed:
            break
    if failed:
        report.append((n, a, z, 'NOT ROUTED'))
        continue
    draw(segs, [], w)
    for _, x, y in vias:
        if w >= 1:       # 1.78 A and 3 A needs more plating than one barrel: up to four vias inside the track's own width
            others = items() + zone_items()[0]
            # the usual offsets first; where factory pads rule some out, further spots on a 0.05 mm grid, nearest first,
            # no further than half the track's width (the track's rounded end on both layers covers them)
            offs = [(-0.55, -0.55), (-0.55, 0.55), (0.55, -0.55), (0.55, 0.55), (-0.95, 0), (0.95, 0), (0, -0.95), (0, 0.95)]
            half = int(w / 2 / 0.05 + 1e-9)
            offs += sorted(((i * 0.05, j * 0.05) for i in range(-half, half + 1) for j in range(-half, half + 1)
                            if math.hypot(i, j) * 0.05 <= w / 2 + 1e-9), key=lambda o: (round(math.hypot(*o), 6), o))
            old_ = [(tomm(t.GetPosition().x), tomm(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
            spots = [(x + dx, y + dy) for dx, dy in offs]
            spots = [q for q in spots if all(math.dist(q, k) >= 0.95 for k in old_) and via_fits(n, q[0], q[1], 0.8, others)]
            cap, keep_ = 4 if w >= 2 else 2, []
            # greedy, nearest first; if that leaves a place empty, sweeps across the free spots; the fullest group wins
            for key in (None, lambda q: (q[0], q[1]), lambda q: (q[1], q[0]), lambda q: (-q[0], q[1]), lambda q: (-q[1], q[0])):
                got = []
                for q in spots if key is None else sorted(spots, key=key):
                    if len(got) < cap and all(math.dist(q, k) >= 0.95 for k in got):
                        got.append(q)
                if len(got) > len(keep_):
                    keep_ = got
            for q in keep_:
                add_via(n, q[0], q[1], 0.8, 0.4)
            print('  via group at', (x, y), len(keep_))
            if not keep_:
                raise SystemExit('make_signals: no via of the group at %s fits (%s)' % ((x, y), n))
        else:
            add_via(n, x, y, 0.8, 0.4)
    report.append((n, a, z, '%.2f mm, %d vias %s' % (w, len(vias), [(x, y) for _, x, y in vias])))
for r in report:
    print('stage1', *r)
save()
if '--stage1' in sys.argv:
    raise SystemExit

# ------------------------------------------------------------------ stages 2 and 3: every other net, together
netmap = {}
grouped = by_net(items() + zone_items()[1])
for n, its in grouped.items():
    if n and n != 'GND' and not n.startswith('unconnected-'):
        cl = clusters(its)
        if len(cl) > 1:
            netmap[n] = cl
netmap = {n: c for n, c in netmap.items() if len(c) > 1}
# short wires first
span = lambda n: (lambda xs, ys: max(xs) - min(xs) + max(ys) - min(ys))([i.pos[0] for c in netmap[n] for i in c if i.kind == 'pad'],
                                                                         [i.pos[1] for c in netmap[n] for i in c if i.kind == 'pad'])
netmap = {n: netmap[n] for n in sorted(netmap, key=span)}
# GND does not rely on the fill, which the signal wires chop into pieces: every GND pad is wired (0.25 mm) as part of the same
# negotiation, to the tree that starts at J1's sleeve (main ground) or at U5's pad (sound ground).  The fill comes on top.
gnd = [i for i in items() if i.net == 'GND']
groups = clusters(gnd, hold=('pad', 'via'))
root_pads = {('J1', '2'), ('J1', '3'), ('U5', '2')}
root = [i for c in groups if any(k.kind == 'pad' and (k.ref, k.num) in root_pads for k in c) for i in c]
netmap['GND'] = [root] + [c for c in groups if c[0] not in root and any(k.kind == 'pad' for k in c)]
print('signal nets to route:', len(netmap), 'connections:', sum(len(c) - 1 for c in netmap.values()))
segs, vias, failed, bad = run(netmap, 0.25, 0.2, 0.25, iters=160, log=True)
print('failed', failed, 'still overlapping', bad)
for w_ in WHERE:
    print('  at', *w_)
if bad:
    segs = [s for s in segs if s[0] not in bad]
    vias = [v for v in vias if v[0] not in bad]
draw(segs, vias, 0.25)

# ------------------------------------------------------------------ GND: join what the new wires cut off the fill
for turn in range(4):
    save()
    cl = clusters(by_net(items() + zone_items()[1])['GND'], hold=('pad', 'via'))
    cl.sort(key=lambda c: -sum(i.kind == 'pad' for i in c))
    print('GND pieces', len(cl))
    if len(cl) == 1:
        break
    for w in (0.5, 0.25):
        segs, vias, failed, bad = run({'GND': cl}, w, 0.2, 0.2, iters=1)
        draw(segs, vias, w)
        print('  GND wires at', w, 'not reached', failed, 'drew', len(segs), len(vias))
        for c in cl[1:]:
            print('    piece', [('%s.%s' % (i.ref, i.num)) if i.kind == 'pad' else i.kind for i in c if i.kind in ('pad', 'via')][:6])
        if not failed:
            break
        save()
        cl = clusters(by_net(items() + zone_items()[1])['GND'], hold=('pad', 'via'))
        cl.sort(key=lambda c: -sum(i.kind == 'pad' for i in c))
        if len(cl) == 1:
            break
# ground, judged on the fill KiCad makes from the saved file (its rule check refills the same way): again until nothing changes
stitch_islands()
for turn in range(6):
    if not drop_dangling() + stitch_islands():
        break
save()
left_ = {}
for n_, g_ in by_net(items() + zone_items()[1]).items():
    if n_ and not n_.startswith('unconnected-'):
        k_ = len(clusters(g_))
        if k_ > 1:
            left_[n_] = k_
print('done: nets still in pieces', left_)
