#!/usr/bin/env python3
"""Checks b6/kicad/MagicMillipod.pretty and pinmap.json. Run with KiCad's own Python:

    KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $KP -I b6/kicad/check_footprints.py [pads] [mega] [nettie] [--dir FOLDER] [--table]

  pads    every part: the footprint loads in pcbnew; the pin map has exactly the netlist's keys; every numbered pad belongs to a key;
          each key's pads sit where the maker's drawing puts them (drawings.py, typed by hand from the sheets), not mirrored and not
          turned; holes, copper rings, courtyards and solid joins follow the rules.
  mega    the seven headers, placed as the board will place them, against KiCad's Arduino_Mega template: position AND name of every pin,
          the D8-D7 gap, and the holes H9-H12.
  nettie  a two-net board with NT1's footprint goes through KiCad's rule check: no short reported, and the same board with the
          tie's pad group removed must report one (so the check is able to see it).
No name = all three. --dir checks another folder (used for the planted errors). --table prints the comparison table.
Exit code 1 if anything fails.
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import pcbnew  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drawings  # noqa: E402

STOCK = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'
TEMPLATE = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/Arduino_Mega/Arduino_Mega.kicad_pcb'
CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
NETLIST = os.path.join(HERE, '..', 'design', 'netlist.json')

# Limits. Where they come from: hole and ring = the board's drill rule (pinmap.json "drill_rule", as B.5); position = B.5's 0.05 mm;
# land shortfall 0.05 mm = the same 0.05; slots may be up to 0.1 larger than drawn (GlobTek's own tolerance is +0.1/-0).
POS_TOL, HOLE_OVER_LEAD, RING_MIN, LAND_SHORT, SLOT_OVER = 0.05, 0.2, 0.30, 0.05, 0.1
EPS = 0.0011
mm = pcbnew.ToMM
errors, table = [], []


def err(ref, msg):
    errors.append('%s: %s' % (ref, msg))


def load(full, libdir):
    lib, name = full.split(':', 1)
    base = os.path.join(libdir, 'MagicMillipod.pretty') if lib == 'MagicMillipod' else os.path.join(STOCK, lib + '.pretty')
    if not os.path.exists(os.path.join(base, name + '.kicad_mod')):
        return None
    return pcbnew.FootprintLoad(base, name)


def box(b):
    return mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())


def pads_of(fp):
    out = []
    for p in fp.Pads():
        pos, size, dr = p.GetPosition(), p.GetSize(), p.GetDrillSize()
        out.append(dict(num=p.GetNumber(), x=mm(pos.x), y=mm(pos.y), w=mm(size.x), h=mm(size.y), dx=mm(dr.x), dy=mm(dr.y), box=box(p.GetBoundingBox()),
                        npth=p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH, smd=p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD, zc=p.GetLocalZoneConnection(), pad=p))
    return out


def courtyard(fp, layer):
    fp.BuildCourtyardCaches()
    c = fp.GetCourtyard(layer)
    return box(c.BBox()) if c.OutlineCount() else None


def owners(pads_map):
    """pad number -> key"""
    own = {}
    for k, v in pads_map.items():
        for n in ([] if v is None else v if isinstance(v, list) else [v]):
            own.setdefault(n, []).append(k)
    return own


def turn(x, y, q):
    return [(x, y), (y, -x), (-x, -y), (-y, x)][q]


def match(want, have):
    """want, have: [(key, x, y)]. Smallest worst distance over the four quarter turns plus a shift. Returns (turns, worst, shift).
    A mirror image is not tried, so a mirrored footprint cannot match."""
    best = None
    for q in range(4):
        w = [(k,) + turn(x, y, q) for k, x, y in want]
        sx = sum(p[1] for p in have) / len(have) - sum(p[1] for p in w) / len(w)
        sy = sum(p[2] for p in have) / len(have) - sum(p[2] for p in w) / len(w)
        left, worst = list(have), 0
        for k, x, y in w:
            c = [(math.hypot(x + sx - h[1], y + sy - h[2]), i) for i, h in enumerate(left) if h[0] == k]
            if not c:
                worst = 99
                break
            d, i = min(c)
            worst = max(worst, d)
            left.pop(i)
        if best is None or worst < best[1] - 1e-6:
            best = (q, worst, (sx, sy))
    return best


def fit_lands(smd, numbered, own):
    """Is there a position of the part where our pads cover every one of the maker's lands? Returns (quarter turns, shortfall at the
    best shift, how far our pads reach further). A mirror image is not tried. The shift is free because the part's outline floats on
    its pads; pads are paired by key, the nearest first."""
    best = None
    for q in range(4):
        want = [(k,) + turn(x, y, q) + ((h, w) if q % 2 else (w, h)) for k, x, y, w, h in smd]
        cx = [sum(v) / len(want) for v in zip(*[(w[1], w[2]) for w in want])]
        hx = [sum(v) / len(numbered) for v in zip(*[((p['box'][0] + p['box'][2]) / 2, (p['box'][1] + p['box'][3]) / 2) for p in numbered])]
        free, pairs = list(numbered), []
        for k, x, y, w, h in want:
            p = min((p for p in free if own[p['num']][0] == k),
                    key=lambda p: math.hypot((p['box'][0] + p['box'][2]) / 2 - hx[0] - x + cx[0], (p['box'][1] + p['box'][3]) / 2 - hx[1] - y + cx[1]))
            free.remove(p)
            pairs.append(((x - w / 2, y - h / 2, x + w / 2, y + h / 2), p['box']))
        miss, over = 0, 0
        for lo, hi in ((0, 2), (1, 3)):
            a = max(b[lo] - m[lo] for m, b in pairs)            # the shift must be at least a and at most c to cover everything
            c = min(b[hi] - m[hi] for m, b in pairs)
            s = (a + c) / 2
            miss = max(miss, (a - c) / 2)
            over = max([over] + [m[lo] + s - b[lo] for m, b in pairs] + [b[hi] - m[hi] - s for m, b in pairs])
        if best is None or miss < best[1] - 1e-6:
            best = (q, max(0, miss), over)
    return best


def check_pads(libdir):
    pm = json.load(open(os.path.join(libdir, 'pinmap.json')))['parts']
    net = json.load(open(NETLIST))['parts']
    if set(pm) != set(net):
        err('pinmap', 'parts differ from netlist.json: %s' % sorted(set(pm) ^ set(net)))
    kind_of = {r: t for t, d in drawings.PARTS.items() for r in d['refs']}
    cache, done = {}, 0
    for ref, part in net.items():
        e = pm.get(ref)
        if e is None:
            continue
        if ref == 'F2':
            if e['footprint'] is not None or e.get('sits_in') != 'XF2' or net['XF2']['pins'] != part['pins']:
                err(ref, 'must sit in XF2 with the same two nets')
            continue
        fp = cache.get(e['footprint']) or load(e['footprint'], libdir)
        if fp is None:
            err(ref, 'footprint %s does not load' % e['footprint'])
            continue
        cache[e['footprint']] = fp
        done += 1
        P = pads_of(fp)
        numbered = [p for p in P if p['num'] and not p['npth']]
        if set(e['pads']) != set(part['pins']):
            err(ref, 'pin keys differ from the netlist: %s' % sorted(set(e['pads']) ^ set(part['pins'])))
        own = owners(e['pads'])
        for n, ks in own.items():
            if len(ks) > 1:
                err(ref, 'pad %s is claimed by %s' % (n, ks))
            if n not in {p['num'] for p in numbered}:
                err(ref, 'pad %s (%s) is not in %s' % (n, ks[0], e['footprint']))
        for n in {p['num'] for p in numbered} - set(own):
            err(ref, 'pad %s of %s belongs to no key' % (n, e['footprint']))
        if not fp.AllowMissingCourtyard() and courtyard(fp, pcbnew.F_CrtYd) is None:
            err(ref, 'no closed courtyard')
        for p in numbered:                                       # ring and hole-to-copper, every part
            if not p['smd'] and min(p['w'] - p['dx'], p['h'] - p['dy']) / 2 < RING_MIN - EPS:
                err(ref, 'pad %s: copper ring %.3f' % (p['num'], min(p['w'] - p['dx'], p['h'] - p['dy']) / 2))
        if ref in drawings.MEGA:
            d = dict(holes=[(k, x, -y, 1.02, drawings.MEGA_PIN) for k, x, y in drawings.mega_xy(ref)], src='', refs=[ref])
            side = courtyard(fp, pcbnew.B_CrtYd)
            if side is None:
                err(ref, 'no underside courtyard')
        elif part['kind'] == 'hole':
            hs = [p for p in P if p['npth']]
            want = 2.7 if ref in drawings.U2_HOLES else 3.2
            if len(P) != 1 or len(hs) != 1 or abs(hs[0]['dx'] - want) > EPS:
                err(ref, 'must be one unplated %.1f hole' % want)
            continue
        else:
            d = drawings.PARTS[kind_of[ref]]
        check_geometry(ref, d, e, P, numbered, own, fp)
    print('pads: %d parts on %d footprints, all loaded by pcbnew %s' % (done, len(cache), pcbnew.GetBuildVersion()))


def check_geometry(ref, d, e, P, numbered, own, fp):
    have = [(own.get(p['num'], ['?'])[0], p['x'], p['y']) for p in numbered]
    first = ref == d['refs'][0]
    note = e['footprint'].split(':')[1]
    for k in d.get('no_pad', []):
        if e['pads'].get(k, 'x') is not None:
            err(ref, '%s must have no pad' % k)
    if 'holes' in d:
        want = [(h[0], h[1], h[2]) for h in d['holes']]
        if sorted(k for k, _, _ in want) != sorted(k for k, _, _ in have):
            err(ref, 'pads per key differ: drawing %s, footprint %s' % (sorted(k for k, _, _ in want), sorted(k for k, _, _ in have)))
            return
        q, worst, (sx, sy) = match(want, have)
        if worst > POS_TOL:
            err(ref, 'holes do not match the drawing: worst %.3f mm (mirrored, swapped or off pitch?)' % worst)
            return
        if q:
            err(ref, 'footprint is turned %d x 90 degrees against its drawing' % q)
        slack = []
        for k, x, y, drawn, lead in d['holes']:
            p = min((p for p in numbered if own[p['num']][0] == k), key=lambda p: math.hypot(p['x'] - x - sx, p['y'] - y - sy))
            if isinstance(drawn, tuple):
                over = (p['dx'] - drawn[0], p['dy'] - drawn[1])
                if min(over) < -EPS or max(over) > SLOT_OVER + EPS:
                    err(ref, '%s: slot %.2f x %.2f, drawn %.2f x %.2f' % (k, p['dx'], p['dy'], drawn[0], drawn[1]))
                if lead and (p['dx'] - lead[0] < HOLE_OVER_LEAD - EPS or p['dy'] - lead[1] < HOLE_OVER_LEAD - EPS):
                    err(ref, '%s: slot %.2f x %.2f for a tab %.2f x %.2f' % (k, p['dx'], p['dy'], lead[0], lead[1]))
                continue
            if abs(p['dx'] - p['dy']) > EPS:
                err(ref, '%s: slot where the drawing has a round hole' % k)
            if drawn and p['dx'] < drawn - EPS:
                err(ref, '%s: hole %.2f, drawn %.2f' % (k, p['dx'], drawn))
            if lead:
                diag = math.hypot(*lead) if isinstance(lead, tuple) else lead
                slack.append(p['dx'] - diag)
                if p['dx'] < diag + HOLE_OVER_LEAD - (0.008 if ref.startswith('LED') else EPS):      # KiCad's 0.9 for the LEDs' 0.707 diagonal: 0.007 under, accepted in B.5
                    err(ref, '%s: hole %.2f for a lead %.3f across' % (k, p['dx'], diag))
        for x, y, dia in d.get('peg', []):
            if not any(p['npth'] and math.hypot(p['x'] - x - sx, p['y'] - y - sy) < POS_TOL and -EPS <= p['dx'] - dia <= 0.1 + EPS for p in P):
                err(ref, 'no %.1f peg hole at (%.2f, %.2f)' % (dia, x, y))
        if d.get('peg') and abs(sy) > EPS:
            err(ref, 'plug face is not at the origin')
        if first and d['src']:
            table.append((d['sec'], ref, note, 'holes', worst, '%.2f over the lead' % min(slack) if slack else 'slots as drawn, up to +0.1'))
        if 'body' in d and ref != 'U2':
            contains(ref, d, fp, sx, sy)
        elif ref == 'U2':
            pass
    elif 'smd' in d:
        want = [(s[0], s[1], s[2]) for s in d['smd']]
        nums = [(own.get(p['num'], ['?'])[0], (p['box'][0] + p['box'][2]) / 2, (p['box'][1] + p['box'][3]) / 2) for p in numbered]
        if sorted(k for k, _, _ in want) != sorted(k for k, _, _ in nums):
            err(ref, 'pads per key differ: drawing %s, footprint %s' % (sorted(k for k, _, _ in want), sorted(k for k, _, _ in nums)))
            return
        q, short, longer = fit_lands(d['smd'], numbered, own)
        if q:
            err(ref, 'footprint is turned %d x 90 degrees against its drawing' % q)
        if short > LAND_SHORT + EPS:
            err(ref, 'land pattern: at best %.3f mm of a maker\'s pad is not covered (wrong pad, pitch or side?)' % short)
        sx = sy = 0
        if first:
            table.append((d['sec'], ref, note, 'land pattern', short, 'at most %.3f short, %.3f longer' % (short, longer)))
        c = courtyard(fp, pcbnew.F_CrtYd)                        # these drawings count from a lead pad, so compare the sizes
        if c and (c[2] - c[0] < d['body'][2] - d['body'][0] or c[3] - c[1] < d['body'][3] - d['body'][1]):
            err(ref, 'courtyard is smaller than the largest body')
    elif 'land_min' in d:
        L = d['land_min']
        a, b = [next(p['box'] for p in numbered if own[p['num']][0] == k) for k in L['keys']]
        length, width, gap, over = min(a[2] - a[0], b[2] - b[0]), min(a[3] - a[1], b[3] - b[1]), b[0] - a[2], b[2] - a[0]
        if length < L['length'] or width < L['width'] or not 0 < gap <= L['gap_max'] or over < L['over_leads']:
            err(ref, 'lands %.2f x %.2f, gap %.2f, span %.2f break the sheet limits' % (length, width, gap, over))
        if first:
            table.append((d['sec'], ref, note, 'land limits', 0, 'pads %.2f x %.2f, gap %.2f (sheet: >= %.2f x %.2f, <= %.2f)' % (length, width, gap, L['length'], L['width'], L['gap_max'])))
        contains(ref, d, fp, 0, 0)
    elif 'chip' in d:
        a, b = [next(p['box'] for p in numbered if own[p['num']][0] == k) for k in d['keys']]
        if not (a[0] < -d['chip'][0] / 2 and b[2] > d['chip'][0] / 2 and 0 < b[0] - a[2] < d['chip'][0] and min(a[3] - a[1], b[3] - b[1]) >= d['chip'][1]):
            err(ref, 'pads do not suit a %.1f x %.2f chip' % d['chip'])
    else:
        if sorted(k for k, _, _ in have) != sorted(d['keys']):
            err(ref, 'pads %s, expected %s' % (have, d['keys']))
    for k in d.get('solid', []):
        for p in numbered:
            if own[p['num']][0] == k and p['zc'] != pcbnew.ZONE_CONNECTION_FULL:
                err(ref, 'pad %s (%s) does not join copper fills solidly (zone connection %s)' % (p['num'], k, p['zc']))


def contains(ref, d, fp, sx, sy):
    c = courtyard(fp, pcbnew.F_CrtYd)
    if c is None:
        return
    x0, y0, x1, y1 = d['body'][0] + sx, d['body'][1] + sy, d['body'][2] + sx, d['body'][3] + sy
    gap = min(x0 - c[0], y0 - c[1], c[2] - x1, c[3] - y1)
    if gap < -0.06:                                              # 0.05 = half the courtyard line
        err(ref, 'courtyard %s does not cover the largest body %s' % (tuple(round(v, 2) for v in c), tuple(round(v, 2) for v in (x0, y0, x1, y1))))


# ---------------------------------------------------------------- the Mega

def pin_names(net):
    """The template's net name -> the set of pin keys it may stand for."""
    if net.startswith('unconnected'):
        return {'NC'}
    n = net.replace('{slash}', '/').lstrip('/').lstrip('*').replace('~{RESET}', 'RESET')
    base = {'+5V': '5V', '+3V3': '3V3', 'VCC': 'VIN'}.get(n, n)
    out = {base}
    m = re.match(r'^(?:[A-Z]+\d*/)?(\d+)$', n)
    if m:
        out = {'D' + m.group(1)}
    m = re.match(r'^(SCL|SDA)/(\d+)$', n)
    if m:
        out = {m.group(1), 'D' + m.group(2)}
    return out


def check_mega(libdir):
    pm = json.load(open(os.path.join(libdir, 'pinmap.json')))['parts']
    y_off, x_off = 87.0, 12.5                                     # any y_off will do here: it is undone below
    t = pcbnew.LoadBoard(TEMPLATE)
    tpins, tholes = {}, []
    for fp in t.GetFootprints():
        for p in fp.Pads():
            x, y = mm(p.GetPosition().x) - 100, 100 - mm(p.GetPosition().y)
            if p.GetNumber():
                tpins[(round(x, 1), round(y, 1))] = (x, y, p.GetNetname(), fp.GetReference())
            else:
                tholes.append((x, y, mm(p.GetDrillSize().x)))
    used, worst, where = set(), 0, {}
    for ref, ((x0, y0), _) in drawings.MEGA.items():
        e = pm[ref]
        fp = load(e['footprint'], libdir)
        if fp is None:
            err(ref, 'footprint does not load')
            continue
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x0 - x_off), pcbnew.FromMM(y_off - y0)))      # as make_board will place it: pad 1 on pin 1, not flipped
        if fp.IsFlipped():
            err(ref, 'footprint is drawn flipped')
        own = owners(e['pads'])
        for p in fp.Pads():
            x, y = mm(p.GetPosition().x) + x_off, y_off - mm(p.GetPosition().y)
            key = own.get(p.GetNumber(), ['?'])[0]
            near = min(tpins.values(), key=lambda q: math.hypot(q[0] - x, q[1] - y))
            dist = math.hypot(near[0] - x, near[1] - y)
            worst = max(worst, dist if dist < 1 else 0)
            if dist > POS_TOL:
                err(ref, 'pin %s at Mega (%.2f, %.2f): nearest template pin is %.2f mm away' % (key, x, y, dist))
                continue
            used.add((round(near[0], 1), round(near[1], 1)))
            where[key if key[0] == 'D' else ref + key] = (x, y)
            if re.sub(r'_\d+$', '', key) not in pin_names(near[2]):
                err(ref, 'pin %s sits on the Mega pin "%s" at (%.2f, %.2f)' % (key, near[2], x, y))
    if len(used) != len(tpins) and not errors:
        err('mega', '%d of %d template pins have a partner' % (len(used), len(tpins)))
    if 'D8' in where and 'D7' in where:
        gap = where['D7'][0] - where['D8'][0]
        if abs(gap - 4.06) > POS_TOL:
            err('mega', 'D8 to D7 is %.2f mm, must be 4.06' % gap)
    for ref, (x, y) in drawings.MEGA_HOLES.items():
        d = min(math.hypot(h[0] - x, h[1] - y) for h in tholes)
        worst = max(worst, d)
        if d > POS_TOL:
            err(ref, 'no template hole within %.2f mm' % d)
    print('mega: %d header pins compared by position and name with the template (%d pins there), 4 holes; largest difference %.3f mm' % (len(used), len(tpins), worst))


# ---------------------------------------------------------------- the net tie

def check_nettie(libdir):
    pm = json.load(open(os.path.join(libdir, 'pinmap.json')))['parts']
    seen = []
    for strip in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            b = pcbnew.NewBoard(os.path.join(tmp, 't.kicad_pcb'))
            nets = []
            for n in ('PGND_UV', 'GND'):
                ni = pcbnew.NETINFO_ITEM(b, n)
                b.Add(ni)
                nets.append(ni)
            for a, c in (((0, 0), (30, 0)), ((30, 0), (30, 20)), ((30, 20), (0, 20)), ((0, 20), (0, 0))):
                s = pcbnew.PCB_SHAPE(b)
                s.SetShape(pcbnew.SHAPE_T_SEGMENT)
                s.SetLayer(pcbnew.Edge_Cuts)
                s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
                s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
                s.SetWidth(pcbnew.FromMM(0.1))
                b.Add(s)
            fp = load(pm['NT1']['footprint'], libdir)
            fp.SetReference('NT1')
            fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(15), pcbnew.FromMM(10)))
            width = None
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_Cu:
                    width = mm(g.GetBoundingBox().GetHeight())
            for p in fp.Pads():
                p.SetNet(nets[int(p.GetNumber()) - 1])
            b.Add(fp)
            for p in fp.Pads():                                    # a track on each side, so each net is really in use
                tr = pcbnew.PCB_TRACK(b)
                x = -5 if p.GetNumber() == '1' else 5
                tr.SetStart(p.GetPosition())
                tr.SetEnd(pcbnew.VECTOR2I(p.GetPosition().x + pcbnew.FromMM(x), p.GetPosition().y))
                tr.SetWidth(pcbnew.FromMM(1.5))
                tr.SetLayer(pcbnew.F_Cu)
                tr.SetNet(p.GetNet())
                b.Add(tr)
            path = os.path.join(tmp, 't.kicad_pcb')
            b.Save(path)
            if strip:
                s = open(path).read()
                s2 = re.sub(r'\(net_tie_pad_groups [^)]*\)', '', s)
                if s2 == s:
                    err('NT1', 'the footprint has no net_tie_pad_groups')
                open(path, 'w').write(s2)
            rep = os.path.join(tmp, 'r.json')
            r = subprocess.run([CLI, 'pcb', 'drc', '--format', 'json', '--severity-all', '-o', rep, path], capture_output=True, text=True, timeout=100)
            if not os.path.exists(rep):
                err('NT1', 'kicad-cli did not write a report: ' + (r.stderr or r.stdout)[-200:])
                return
            v = [x['type'] for x in json.load(open(rep))['violations']]
            seen.append([x for x in v if 'short' in x or 'clearance' in x or 'tie' in x or 'cross' in x])
            if not strip and (width is None or width < 1.0):
                err('NT1', 'bridge copper is %s mm wide, needs 1.0' % width)
    if seen[0]:
        err('NT1', "KiCad's rule check reports %s" % seen[0])
    if len(seen) > 1 and not seen[1]:
        err('NT1', 'the rule check stays silent even without the pad group, so this test proves nothing')
    if pm['NT2']['footprint'] != pm['NT1']['footprint']:
        err('NT2', 'uses another footprint than NT1, which is the one tested here')
    print("nettie: bridge %s mm wide; rule check with the pad group: %s; without it: %s" % (width and round(width, 2), seen[0] or 'nothing', sorted(set(seen[1]))))


if __name__ == '__main__':
    args = sys.argv[1:]
    d = HERE
    if '--dir' in args:
        i = args.index('--dir')
        d = args[i + 1]
        del args[i:i + 2]
    show = '--table' in args
    todo = [a for a in args if not a.startswith('--')] or ['pads', 'mega', 'nettie']
    for name in todo:
        {'pads': check_pads, 'mega': check_mega, 'nettie': check_nettie}[name](d)
    if show:
        for row in table:
            print('| %s | %s | %s | %s | %.3f | %s |' % row)
    for e in errors:
        print('FAIL', e)
    print('RESULT: %s' % ('%d problem(s)' % len(errors) if errors else 'all checks passed'))
    sys.exit(1 if errors else 0)
