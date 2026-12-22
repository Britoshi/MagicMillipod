#!/usr/bin/env python3
"""Reads the DRC report kicad-cli wrote (kicad/build/drc.json) and gates on it.

Run with KiCad's Python after `kicad-cli pcb drc` (build.sh does both). Writes kicad/build/drc_summary.md.
  - "unconnected items" are expected: the board has no tracks yet. They are only counted.
  - courtyards_overlap: measured here (size of the overlap of the two real courtyards) and compared with the two
    parts' outlines in design/placement.json. A pair passes only if placement.json lists it under "ganged" and the
    overlap is no deeper than the depth declared there (+0.05 mm).
  - every other violation must match an entry in kicad/drc_explained.json (type + the parts it names; where the entry
    lists "nets", every track or via it names must be on one of them).
  - schematic parity (the report must come from `kicad-cli pcb drc --schematic-parity`, with build/unrouted.kicad_sch
    beside the board): any difference between board and schematic fails; none can be explained away.
Exit 0 when every violation passes; 1 when anything does not; 2 when the report is missing.
"""
import json
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(HERE, 'build')
RPT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BUILD, 'drc.json')     # optional: the report of the finished board
if not os.path.exists(RPT):
    print('DRC_CHECK: %s not found (run kicad-cli pcb drc first)' % RPT)
    sys.exit(2)
drc = json.load(open(RPT))
explained = json.load(open(os.path.join(HERE, 'drc_explained.json')))['explained']
plc = json.load(open(os.path.join(ROOT, 'design', 'placement.json')))
shapes = {p['ref']: {'type': 'rect', 'x0': p['body'][0], 'y0': p['body'][1], 'x1': p['body'][2], 'y1': p['body'][3]} for p in plc['parts'] if p.get('body')}
# parts placed edge to edge on purpose; their courtyard overlap (up to the declared depth) is the only one allowed
ganged = {frozenset(g['refs']): g for g in plc.get('ganged', [])}
board = pcbnew.LoadBoard(os.path.join(BUILD, 'unrouted.kicad_pcb'))
fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
REF = re.compile(r'(?:Footprint|of|field of)\s+([A-Z]+[0-9]+[A-Z]?)\b')


def refs_of(v):
    out = set()
    for it in v['items']:
        out.update(REF.findall(it['description']))
    return out


NET = re.compile(r'^(?:Track|Via|Arc) \[([^\]]+)\]')


def nets_of(v):
    # nets of the tracks/vias a violation names; an entry with "nets" matches only when every one is listed
    out = set()
    for it in v['items']:
        out.update(NET.findall(it['description']))
    return out


def court(ref):
    fp = fps[ref]
    fp.BuildCourtyardCaches()
    return fp.GetCourtyard(pcbnew.F_CrtYd)


def shape_box(s):
    if s['type'] == 'circle':
        return (s['cx'] - s['r'], s['cy'] - s['r'], s['cx'] + s['r'], s['cy'] + s['r'])
    return (s['x0'], s['y0'], s['x1'], s['y1'])


def placement_overlap(a, b):
    """Overlap (w, h) of the two parts' outlines in placement.json, or None if they are apart."""
    if a not in shapes or b not in shapes:
        return None
    p, q = shape_box(shapes[a]), shape_box(shapes[b])
    w, h = min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1])
    return (w, h) if w >= -1e-6 and h >= -1e-6 else None


rows, new, used = {}, [], set()
parity = drc.get('schematic_parity')
if parity is None:
    new.append('schematic parity was not checked: run kicad-cli pcb drc with --schematic-parity')
for v in parity or []:
    new.append('schematic parity %s (%s): %s -- %s' % (v['type'], v['severity'], v['description'],
                                                       ' / '.join(i['description'] for i in v['items'])))
cy_lines = []
for v in drc['violations']:
    t, refs = v['type'], refs_of(v)
    rows.setdefault((t, v['severity']), [0, 0])
    rows[(t, v['severity'])][0] += 1
    if t == 'courtyards_overlap':
        a, b = sorted(refs)
        inter = pcbnew.SHAPE_POLY_SET(court(a))
        inter.BooleanIntersection(court(b))
        if inter.OutlineCount():
            bb = inter.BBox()
            w, h = pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
            depth = min(w, h)
        else:
            w = h = depth = 0.0
        po = placement_overlap(a, b)
        if po and min(po) > 1e-6:
            why = 'placement.json outlines overlap too (%.2f x %.2f mm)' % po
        elif po:
            why = 'placement.json outlines touch (placed edge to edge on purpose); the real courtyards reach past the joint'
        else:
            gap = max(max(shape_box(shapes[a])[0], shape_box(shapes[b])[0]) - min(shape_box(shapes[a])[2], shape_box(shapes[b])[2]),
                      max(shape_box(shapes[a])[1], shape_box(shapes[b])[1]) - min(shape_box(shapes[a])[3], shape_box(shapes[b])[3]))
            why = 'placement.json outlines are %.2f mm apart: the real courtyard is bigger than the placement outline' % gap
        size = ('%.2f mm (overlap %.2f x %.2f mm)' % (depth, w, h)) if depth > 0 else 'touching (0 mm)'
        g = ganged.get(frozenset((a, b)))
        if g is None:
            why = 'NOT DECLARED in placement.json "ganged": ' + why
            new.append('courtyards_overlap: %s / %s %s, not declared in placement.json "ganged"' % (a, b, size))
        elif depth > g.get('courtyards_overlap_by', 0.0) + 0.05:
            why = 'declared ganged, but %.2f mm is deeper than the declared %.2f mm' % (depth, g['courtyards_overlap_by'])
            new.append('courtyards_overlap: %s / %s %s, deeper than the %.2f mm declared in placement.json "ganged"'
                       % (a, b, size, g['courtyards_overlap_by']))
        else:
            why = 'declared in placement.json "ganged" (%.2f mm allowed): %s' % (g.get('courtyards_overlap_by', 0.0), g.get('reason', ''))
            rows[(t, v['severity'])][1] += 1
        cy_lines.append((depth, '| %s / %s | %s | %s |' % (a, b, size, why)))
        continue
    hit = None
    for k, e in enumerate(explained):
        if e['type'] == t and set(e['refs']) == refs and ('nets' not in e or (nets_of(v) and nets_of(v) <= set(e['nets']))):
            hit = k
            break
    if hit is None:
        new.append('%s (%s): %s -- %s' % (t, v['severity'], v['description'],
                                          ' / '.join(i['description'].replace('\n', ' ') for i in v['items'])))
    else:
        used.add(hit)
        rows[(t, v['severity'])][1] += 1

L = ['# DRC on build/unrouted.kicad_pcb (generated by drc_check.py; do not edit)', '',
     'kicad-cli %s, zones refilled before the check, every severity. Unconnected items: **%d** (expected: no tracks yet).'
     % (drc.get('kicad_version', ''), len(drc.get('unconnected_items', []))), '',
     'Schematic parity against build/unrouted.kicad_sch (a copy of magicmillipod_b6.kicad_sch): %s.'
     % ('not checked' if parity is None else '**%d** difference(s)' % len(parity)), '',
     '| Type | Severity | Count | Explained |', '|---|---|---|---|']
for (t, sev), (n, ok) in sorted(rows.items()):
    L.append('| %s | %s | %d | %d |' % (t, sev, n, ok))
L += ['', '## Courtyard overlaps (only pairs declared in placement.json "ganged" pass)', '', '| Pair | Depth | Placement outlines |', '|---|---|---|']
L += [ln for _, ln in sorted(cy_lines, reverse=True)]
L += ['', '## Other violations and why they stay', '']
for k, e in enumerate(explained):
    L.append('- %s, %s: %s%s' % (e['type'], ' / '.join(e['refs']), e['why'], '' if k in used else ' (not reported this run)'))
if new:
    L += ['', '## NOT EXPLAINED', ''] + ['- ' + n for n in new]
with open(os.path.join(BUILD, 'drc_summary.md' if len(sys.argv) < 2 else 'drc_summary_final.md'), 'w') as fh:
    fh.write('\n'.join(L) + '\n')
print('\n'.join(L))
if new:
    print('\nDRC_CHECK FAILED: %d problem(s): violations not explained in drc_explained.json, or schematic parity' % len(new))
    sys.exit(1)
print('\nDRC_CHECK PASSED: %d violations, all courtyard pairs or explained; %d unconnected items; schematic parity 0 differences'
      % (len(drc['violations']), len(drc.get('unconnected_items', []))))
