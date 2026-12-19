#!/usr/bin/env python3
"""Gates the schematic: KiCad's ERC report, and the schematic's netlist against design/netlist.json pin by pin.

Run after (build.sh does all three):
    kicad-cli sch erc --format json --severity-all -o build/erc.json magicmillipod_b6.kicad_sch
    kicad-cli sch export netlist --format kicadsexpr -o build/schematic.net magicmillipod_b6.kicad_sch
Checks:
  - ERC: no violation of any severity. Nothing is excluded or lowered in the project's ERC settings.
  - Netlist: the same parts as netlist.json (power flags "#..." and the off-board parts of schematic_setup.json
    aside), each with netlist.json's value, pinmap.json's footprint and DNP flag, and every pad on the net that
    netlist.json gives its pin (pinmap.json: pin name -> pad); a pin netlist.json leaves unconnected must be on
    no net with another pin. Same net names as netlist.json, no extra and none missing.
Writes build/sch_summary.md. Exit 0 all good, 1 any difference or ERC violation, 2 a report is missing.
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(HERE, 'build')
sys.path.insert(0, HERE)
from sexpr import find, first, parse  # noqa: E402

ERC = os.path.join(BUILD, 'erc.json')
NET = os.path.join(BUILD, 'schematic.net')
for p in (ERC, NET):
    if not os.path.exists(p):
        print('SCH_CHECK: %s not found' % p)
        sys.exit(2)
NL = json.load(open(os.path.join(ROOT, 'design', 'netlist.json')))['parts']
PMAP = json.load(open(os.path.join(HERE, 'pinmap.json')))['parts']
SETUP = json.load(open(os.path.join(HERE, 'schematic_setup.json')))
OFFBOARD = {p['ref'] for p in SETUP['offboard_parts']}
fails = []

# ---- ERC
erc = json.load(open(ERC))
viol = [v for s in erc.get('sheets', []) for v in s.get('violations', [])]
erc_rows = Counter((v['type'], v['severity']) for v in viol)
for v in viol:
    fails.append('ERC %s (%s): %s -- %s' % (v['type'], v['severity'], v['description'],
                                         ' / '.join(i['description'] for i in v.get('items', []))))

# ---- netlist
top = parse(open(NET).read())[0]
comps = {}
for c in find(first(top, 'components'), 'comp'):
    ref = first(c, 'ref')[1]
    props = {first(p, 'name')[1] for p in find(c, 'property')}
    comps[ref] = {'value': first(c, 'value')[1], 'footprint': (first(c, 'footprint') or [None, ''])[1],
                  'dnp': 'dnp' in props, 'no_bom': 'exclude_from_bom' in props}
actual, net_names = {}, set()
for n in find(first(top, 'nets'), 'net'):
    name = first(n, 'name')[1]
    nodes = [(first(nd, 'ref')[1], first(nd, 'pin')[1]) for nd in find(n, 'node')]
    if name.startswith('unconnected-('):
        if len(nodes) != 1:
            fails.append('net %s joins %d pins' % (name, len(nodes)))
        name = None
    else:
        net_names.add(name)
    for ref, pin in nodes:
        if (ref, pin) in actual:
            fails.append('%s pin %s is on two nets' % (ref, pin))
        actual[(ref, pin)] = name

expected, exp_nets = {}, set()
NL = {r: p for r, p in NL.items() if PMAP[r]['footprint'] is not None}   # F2 stands in XF2: not on the board, not in the board netlist
for ref, part in NL.items():
    for pname, net in part['pins'].items():
        if PMAP[ref]['footprint'] is None:       # F2 stands in XF2: drawn as a fuse (pins 1, 2), not on the board
            expected[(ref, str(list(part['pins']).index(pname) + 1))] = net
        else:
            pad = PMAP[ref]['pads'][pname]
            for pd in ([] if pad is None else pad if isinstance(pad, list) else [pad]):
                expected[(ref, pd)] = net
        if net:
            exp_nets.add(net)

board_refs = {r for r in comps if not r.startswith('#') and r not in OFFBOARD}
for r in sorted(set(NL) - board_refs):
    fails.append('%s is in netlist.json but not in the schematic netlist' % r)
for r in sorted(board_refs - set(NL)):
    fails.append('%s is in the schematic but not in netlist.json' % r)
for r in sorted(board_refs & set(NL)):
    c, part = comps[r], NL[r]
    if c['value'] != part['value']:
        fails.append('%s value %r, netlist.json %r' % (r, c['value'], part['value']))
    if c['footprint'] != (PMAP[r]['footprint'] or ''):
        fails.append('%s footprint %s, pinmap.json %s' % (r, c['footprint'], PMAP[r]['footprint']))
    if c['dnp'] != (not part['fitted']):
        fails.append('%s DNP %s, netlist.json fitted %s' % (r, c['dnp'], part['fitted']))
checked = 0
for key in sorted(set(expected) | {k for k in actual if k[0] in NL}):
    ref, pad = key
    if key not in expected:
        fails.append('%s pad %s is in the schematic (net %s) but no netlist.json pin maps to it' % (ref, pad, actual[key]))
    elif key not in actual:
        fails.append('%s pad %s (netlist.json net %s) is missing from the schematic' % (ref, pad, expected[key]))
    elif actual[key] != expected[key]:
        fails.append('%s pad %s: schematic net %s, netlist.json %s' % (ref, pad, actual[key], expected[key]))
    else:
        checked += 1
board_nets = {n for n in net_names if any(actual.get(k) == n for k in actual if k[0] in NL)}
for n in sorted(exp_nets - board_nets):
    fails.append('net %s is in netlist.json but not in the schematic' % n)
for n in sorted(board_nets - exp_nets):
    fails.append('net %s is in the schematic but not in netlist.json' % n)

L = ['# Schematic check (generated by sch_check.py; do not edit)', '',
     'ERC (`kicad-cli sch erc`, every severity): **%d** violation(s).' % len(viol), '']
if erc_rows:
    L += ['| Type | Severity | Count |', '|---|---|---|'] + ['| %s | %s | %d |' % (t, s, n) for (t, s), n in sorted(erc_rows.items())] + ['']
L += ['Netlist (`kicad-cli sch export netlist`) against design/netlist.json: %d parts, %d pads compared, %d nets; '
      '%d pads match. Off-board symbols not compared: %s.' % (len(board_refs), len(expected), len(exp_nets), checked,
                                                             ', '.join(sorted(OFFBOARD)) or 'none'), '']
if fails:
    L += ['## DIFFERENCES', ''] + ['- ' + x for x in fails]
with open(os.path.join(BUILD, 'sch_summary.md'), 'w') as fh:
    fh.write('\n'.join(L) + '\n')
print('\n'.join(L))
if fails:
    print('\nSCH_CHECK FAILED: %d problem(s)' % len(fails))
    sys.exit(1)
print('\nSCH_CHECK PASSED: ERC clean; %d pads on %d nets match netlist.json' % (checked, len(exp_nets)))
