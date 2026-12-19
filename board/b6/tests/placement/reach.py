"""Can every net reach all its pins past the drawn copper and the other nets' pads? One wire at a time, two layers, vias allowed.
Written by the main agent after placement version 2, whose fridge parts stood behind the UV copper. It ignores crowding: a pass means "a way exists", not "it can all be routed at once".
    KPY -I reach.py placement.json        exit 1 if any net is cut off"""
import sys, json, os
from collections import deque
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); B6 = os.path.dirname(os.path.dirname(HERE))
D = json.load(open(sys.argv[1])); N = json.load(open(B6 + '/design/netlist.json'))['parts']; M = json.load(open(B6 + '/kicad/pinmap.json'))['parts']
P = D['parts']; P = P if isinstance(P, dict) else {p['ref']: p for p in P}
G, GAP = 0.25, 0.2 + 0.1                         # grid; clearance 0.2 plus half a 0.2 mm wire
W, H = int(round(150 / G)), int(round(100 / G))
own = [[0] * (W * H) for _ in (0, 1)]            # pads:  0 free, n = blocked for all but net n, -1 = blocked for all
area = [[0] * (W * H) for _ in (0, 1)]           # drawn copper, the same; right round a pad it gives way, as a real fill does
ids = {}; pads = {}
def nid(n): return ids.setdefault(n, len(ids) + 1)
def paint(l, x0, y0, x1, y1, n, force=False):
    for j in range(max(0, int(y0 / G + .999)), min(H, int(y1 / G) + 1)):
        for i in range(max(0, int(x0 / G + .999)), min(W, int(x1 / G) + 1)):
            k = j * W + i; v = own[l][k]; own[l][k] = n if force or v in (0, n) else -1
core = []
for ref, p in P.items():
    if ref not in M or not M[ref].get('footprint'): continue
    lib, name = M[ref]['footprint'].split(':')
    d = B6 + '/kicad/MagicMillipod.pretty' if lib == 'MagicMillipod' else '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/' + lib + '.pretty'
    f = pcbnew.FootprintLoad(d, name); f.SetPosition(pcbnew.VECTOR2I(int(p['x'] * 1e6), int(p['y'] * 1e6))); f.SetOrientationDegrees(p['rotation'])
    key = {}
    for k, v in M[ref]['pads'].items():
        for q in (v if isinstance(v, list) else [v]): key[str(q)] = k
    pins = N.get(ref, {}).get('pins', {})
    for a in f.Pads():
        b = a.GetBoundingBox(); box = [v / 1e6 for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())]
        net = pins.get(key.get(a.GetNumber())) if a.GetNumber() else None
        lay = [0, 1] if a.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) else ([0] if a.IsOnLayer(pcbnew.F_Cu) else [1] if a.IsOnLayer(pcbnew.B_Cu) else [])
        if not lay: continue
        core.append((lay, box, nid(net) if net else -1))
        if net: pads.setdefault(net, []).append((ref, a.GetNumber(), lay, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
def inside(x, y, q):
    c = False; j = len(q) - 1
    for i in range(len(q)):
        if (q[i][1] > y) != (q[j][1] > y) and x < (q[j][0] - q[i][0]) * (y - q[i][1]) / (q[j][1] - q[i][1]) + q[i][0]: c = not c
        j = i
    return c
for a in D['copper_areas']:
    q = a['polygon']; n = nid(a['net'].split(',')[0]); xs = [v[0] for v in q]; ys = [v[1] for v in q]
    for l in [0 if 'top' in str(t) else 1 for t in a['layers']]:
        hit = [(i, j) for j in range(max(0, int(min(ys) / G)), min(H, int(max(ys) / G) + 2)) for i in range(max(0, int(min(xs) / G)), min(W, int(max(xs) / G) + 2)) if inside(i * G, j * G, q)]
        for i, j in hit:
            for dj in (-1, 0, 1):
                for di in (-1, 0, 1):
                    if 0 <= i + di < W and 0 <= j + dj < H:
                        k = (j + dj) * W + i + di; v = area[l][k]; area[l][k] = n if v in (0, n) else -1
for lay, b, n in core:
    for l in lay: paint(l, b[0] - GAP, b[1] - GAP, b[2] + GAP, b[3] + GAP, n)
for lay, b, n in core:
    for l in lay: paint(l, *b, n, force=True)
bad = 0
for net, ps in sorted(pads.items()):
    if len(ps) < 2: continue
    n = ids[net]; cell = lambda x, y: min(H - 1, max(0, round(y / G))) * W + min(W - 1, max(0, round(x / G)))
    goal = {}
    for r, num, lay, x, y in ps:
        for l in lay: goal.setdefault((l, cell(x, y)), set()).add((r, num))
    left = {(r, num) for r, num, *_ in ps}; r0 = ps[0]; q = deque((l, cell(r0[3], r0[4])) for l in r0[2]); seen = [bytearray(W * H), bytearray(W * H)]
    for l, k in q: seen[l][k] = 1
    while q and left:
        l, k = q.popleft()
        if (l, k) in goal: left -= goal[(l, k)]
        i = k % W
        for m, t in ((l, k - 1 if i else k), (l, k + 1 if i < W - 1 else k), (l, k - W), (l, k + W), (1 - l, k)):
            if 0 <= t < W * H and not seen[m][t] and (own[m][t] == n or own[m][t] == 0 and area[m][t] in (0, n)): seen[m][t] = 1; q.append((m, t))
    if left: bad += 1; print('CUT OFF  %-12s from %s: %s' % (net, r0[0], sorted({'%s.%s' % a for a in left})[:12]))
print('RESULT: %d nets with two or more pins, %d cut off' % (sum(len(v) > 1 for v in pads.values()), bad)); sys.exit(bool(bad))
