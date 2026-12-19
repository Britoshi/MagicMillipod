#!/usr/bin/env python3
"""Writes the circuit diagram kicad/magicmillipod_b6.kicad_sch from design/netlist.json and kicad/pinmap.json.

    python3 kicad/make_schematic.py [--overwrite]      (any Python 3; build.sh runs it with KiCad's)

Writes:
    kicad/magicmillipod_b6.kicad_sch    the schematic (one A-size sheet, blocks of parts, a net label on every pin)
    kicad/build/unrouted.kicad_sch   the same schematic beside build/unrouted.kicad_pcb, for the board/schematic check
    kicad/MagicMillipod.kicad_sym    project symbols: Pico, Audio FX Mini, the 5-hole regulator row, the amplifier
    kicad/sym-lib-table, kicad/build/sym-lib-table   symbol library tables for the two folders
    kicad/MagicMillipod.pretty/      the project footprints (make_footprints.py), read here for the BOM flags

Every part of netlist.json is drawn with its reference and value from netlist.json, the footprint from pinmap.json,
and symbol pin numbers equal to the footprint's pad numbers (pinmap.json "pads"), so KiCad's netlist and the board
agree pin by pin. Each pin carries a global label with its net name (unused pins get a no-connect flag). Symbol UUIDs
come from kicad/mm_ids.py, the same ones make_board.py writes into the footprints, which is how KiCad pairs them.
Layout and symbol choices: kicad/schematic_setup.json.

Overwrite guard: a schematic or symbol library that KiCad has saved (its "generator" is no longer this script) is
never overwritten; the script stops with exit 3 unless --overwrite is given.
"""
import copy
import json
import math
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(HERE, 'build')
sys.path.insert(0, HERE)
import mm_ids  # noqa: E402
from sexpr import Q, dump, find, first, parse, q  # noqa: E402

KICAD_APP = os.environ.get('KICAD_APP', '/Applications/KiCad/KiCad.app')
SYMDIR = os.path.join(KICAD_APP, 'Contents/SharedSupport/symbols')
FPDIR = os.path.join(KICAD_APP, 'Contents/SharedSupport/footprints')
SCH = os.path.join(HERE, 'magicmillipod_b6.kicad_sch')
SCH_BUILD = os.path.join(BUILD, 'unrouted.kicad_sch')
LIB = os.path.join(HERE, 'MagicMillipod.kicad_sym')
GENERATOR = 'make_schematic.py'
PROJECTS = ('magicmillipod_b6', 'unrouted')      # kicad/magicmillipod_b6.kicad_pro and kicad/build/unrouted.kicad_pro
G = 2.54                                      # placement grid (pins of every symbol land on the 1.27 mm grid)

NL = json.load(open(os.path.join(ROOT, 'design', 'netlist.json')))['parts']
PMAP = json.load(open(os.path.join(HERE, 'pinmap.json')))['parts']
S = json.load(open(os.path.join(HERE, 'schematic_setup.json')))
problems = []


def die(code, msgs):
    for m in msgs:
        print('  - ' + m)
    print('MAKE_SCHEMATIC FAILED (%d problem(s))' % len(msgs))
    sys.exit(code)


def f(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


# ---------------------------------------------------------------- symbol libraries
_libs = {}


def lib_syms(lib):
    if lib not in _libs:
        path = LIB_TMP if lib == 'MagicMillipod' else os.path.join(SYMDIR, lib + '.kicad_sym')
        top = parse(open(path).read())[0]
        _libs[lib] = {c[1]: c for c in find(top, 'symbol')}
    return _libs[lib]


def flat_symbol(lib, name):
    """The library symbol with any "extends" resolved, as KiCad embeds it in a schematic (name without library)."""
    syms = lib_syms(lib)
    if name not in syms:
        raise KeyError('%s:%s not in the symbol library' % (lib, name))
    s = syms[name]
    ext = first(s, 'extends')
    if ext is None:
        return copy.deepcopy(s)
    parent = flat_symbol(lib, ext[1])
    child_keys = {c[0] for c in s[2:] if isinstance(c, list)}
    child_props = {c[1] for c in find(s, 'property')}
    out = ['symbol', Q(name)]
    out += [copy.deepcopy(c) for c in parent[2:] if isinstance(c, list)
            and c[0] not in ('property', 'symbol', 'embedded_fonts') and c[0] not in child_keys]
    out += [copy.deepcopy(c) for c in s[2:] if isinstance(c, list) and c[0] not in ('extends', 'property', 'embedded_fonts', 'symbol')]
    out += [copy.deepcopy(c) for c in find(s, 'property')]
    out += [copy.deepcopy(c) for c in find(parent, 'property') if c[1] not in child_props]
    for sub in find(parent, 'symbol'):
        sub = copy.deepcopy(sub)
        sub[1] = Q(name + sub[1][len(parent[1]):])
        out.append(sub)
    out.append(['embedded_fonts', 'no'])
    return out


def sub_parts(sym, unit):
    out = []
    for c in find(sym, 'symbol'):
        m = re.match(r'.*_(\d+)_(\d+)$', c[1])
        u, st = int(m.group(1)), int(m.group(2))
        if u in (0, unit) and st in (0, 1):
            out.append(c)
    return out


def unit_count(sym):
    return max([int(re.match(r'.*_(\d+)_\d+$', c[1]).group(1)) for c in find(sym, 'symbol')] + [1])


def sym_pins(sym, unit):
    out = []
    for sp in sub_parts(sym, unit):
        for p in find(sp, 'pin'):
            at = first(p, 'at')
            ln = first(p, 'length')
            out.append({'type': p[1], 'number': str(first(p, 'number')[1]), 'name': str(first(p, 'name')[1]),
                        'x': float(at[1]), 'y': float(at[2]), 'a': float(at[3]) if len(at) > 3 else 0.0,
                        'length': float(ln[1]) if ln else 0.0})
    return out


def sym_bbox(sym, unit):
    xs, ys = [], []

    def pt(n):
        xs.append(float(n[1]))
        ys.append(float(n[2]))
    for sp in sub_parts(sym, unit):
        for g in sp[2:]:
            if not isinstance(g, list):
                continue
            if g[0] == 'rectangle':
                pt(first(g, 'start'))
                pt(first(g, 'end'))
            elif g[0] in ('polyline', 'bezier'):
                for xy in find(first(g, 'pts'), 'xy'):
                    pt(xy)
            elif g[0] == 'circle':
                c, r = first(g, 'center'), float(first(g, 'radius')[1])
                xs.extend([float(c[1]) - r, float(c[1]) + r])
                ys.extend([float(c[2]) - r, float(c[2]) + r])
            elif g[0] == 'arc':
                for k in ('start', 'mid', 'end'):
                    pt(first(g, k))
            elif g[0] == 'pin':
                at, ln = first(g, 'at'), first(g, 'length')
                a = math.radians(float(at[3]) if len(at) > 3 else 0)
                L = float(ln[1]) if ln else 0
                xs.extend([float(at[1]), float(at[1]) + L * math.cos(a)])
                ys.extend([float(at[2]), float(at[2]) + L * math.sin(a)])
    if not xs:
        return (-1.27, -1.27, 1.27, 1.27)
    return (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------- project symbols (MagicMillipod.kicad_sym)
def pin_list(spec):
    if isinstance(spec, str):
        a, b = (int(v) for v in spec.split('-'))
        return [str(k) for k in (range(a, b + 1) if b >= a else range(a, b - 1, -1))]
    return [str(v) for v in spec]


def pin_type(rules, name):
    for pat, t in rules:
        if re.search(pat, name):
            return t
    return 'passive'


def pin_text(t, kind, x, y, a, name, number, hide_number=False):
    return ('\t\t\t(pin %s line (at %s %s %d) (length 2.54)\n\t\t\t\t(name %s (effects (font (size 1.27 1.27))))\n'
            '\t\t\t\t(number %s (effects (font (size 1.27 1.27))))\n\t\t\t)\n') % (t, f(x), f(y), a, q(name), q(number))


def custom_symbol(name, spec, pins):
    """pins: {number: (display name, type)}; spec: setup entry with width and left/right/bottom pin numbers."""
    w = spec['width']
    left, right = pin_list(spec.get('left', [])), pin_list(spec.get('right', []))
    bottom = pin_list(spec.get('bottom', []))
    n = max(len(left), len(right), 1)
    top_y = math.ceil((n - 1) / 2.0) * G
    body_top, body_bot = top_y + G, top_y - (n - 1) * G - G
    body = ('\t\t(symbol %s\n\t\t\t(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n'
            % (q(name + '_0_1'), f(-w / 2), f(body_top), f(w / 2), f(body_bot)))
    pt = ''
    for k, num in enumerate(left):
        pt += pin_text(pins[num][1], 'line', -w / 2 - G, top_y - k * G, 0, pins[num][0], num)
    for k, num in enumerate(right):
        pt += pin_text(pins[num][1], 'line', w / 2 + G, top_y - k * G, 180, pins[num][0], num)
    for k, num in enumerate(bottom):
        x = (k - (len(bottom) - 1) / 2.0) * G * 2
        pt += pin_text(pins[num][1], 'line', x, body_bot - G, 90, pins[num][0], num)
    stack = spec.get('stack', {})
    pos = {}
    for k, num in enumerate(left):
        pos[num] = (-w / 2 - G, top_y - k * G, 0)
    for k, num in enumerate(right):
        pos[num] = (w / 2 + G, top_y - k * G, 180)
    for extra, base in stack.items():
        x, y, a = pos[base]
        pt += ('\t\t\t(pin passive line (at %s %s %d) (length 2.54) (hide yes)\n\t\t\t\t(name %s (effects (font (size 1.27 1.27))))\n'
               '\t\t\t\t(number %s (effects (font (size 1.27 1.27))))\n\t\t\t)\n') % (f(x), f(y), a, q(pins[extra][0]), q(extra))
    missing = set(pins) - set(left) - set(right) - set(bottom) - set(stack)
    if missing:
        problems.append('symbol %s: pins %s have no side in schematic_setup.json' % (name, sorted(missing)))
    props = [('Reference', spec['reference'], body_top + 1.27, False), ('Value', name, body_bot - (G + 1.27 if bottom else 1.27), False),
             ('Footprint', spec.get('footprint', ''), 0, True), ('Datasheet', '', 0, True), ('Description', spec['description'], 0, True)]
    ptxt = ''.join('\t\t(property %s %s (at 0 %s 0) (effects (font (size 1.27 1.27))%s))\n'
                   % (q(k), q(v), f(y), ' (hide yes)' if h else '') for k, v, y, h in props)
    off = spec.get('offboard', False)
    return ('\t(symbol %s\n\t\t(pin_names (offset 1.016))\n\t\t(exclude_from_sim %s)\n\t\t(in_bom %s)\n\t\t(on_board %s)\n%s%s'
            '\t\t(symbol %s\n%s\t\t)\n\t\t(embedded_fonts no)\n\t)\n'
            % (q(name), 'yes' if off else 'no', 'no' if off else 'yes', 'no' if off else 'yes', ptxt, body,
               q(name + '_1_1'), pt))


def pads_of(ref, pname):
    """pad numbers of one netlist pin (a list when several pads carry it; [] when the pin has no pad)"""
    pad = PMAP[ref]['pads'].get(pname)
    if pad is None:
        return []
    return list(pad) if isinstance(pad, list) else [pad]


def is_stock(ref):
    return ref in S['symbols_by_ref'] or NL[ref]['kind'] in S['symbols_by_kind']


def auto_spec(ref):
    """A symbol made from the part's own pins: first half of the pins on the left, the rest on the right.
    Extra pads of one pin (a MOSFET's three source pads) are hidden pins stacked on the first."""
    order, pins, stack = [], {}, {}
    for pname in NL[ref]['pins']:
        pads = pads_of(ref, pname)
        if not pads:
            continue
        disp = re.sub(r'^(GND)_\d+$', r'\1', pname)
        order.append(pads[0])
        pins[pads[0]] = (disp, 'passive')
        for extra in pads[1:]:
            pins[extra] = (disp, 'passive')
            stack[extra] = pads[0]
    half = (len(order) + 1) // 2
    longest = max([len(v[0]) for v in pins.values()] + [3])
    spec = {'reference': ref.rstrip('0123456789'), 'width': max(7.62, round(1.4 * longest / 2.54 + 0.6) * 2.54),
            'left': order[:half], 'right': order[half:], 'stack': stack,
            'description': NL[ref]['value'][:120], 'footprint': PMAP[ref]['footprint'] or ''}
    return spec, pins


def build_library():
    out = '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator %s)\n\t(generator_version "10.0")\n' % q(GENERATOR)
    for ref in NL:
        if not is_stock(ref):
            spec, pins = auto_spec(ref)
            out += custom_symbol('X_' + ref, spec, pins)
    for name, spec in S['custom_symbols'].items():
        if spec.get('offboard'):
            pins, spec = {}, dict(spec)
            nums = []
            for k, (pid, disp, t) in enumerate(spec['pins_left'] + spec['pins_right']):
                pins[str(k + 1)] = (disp, t)
                nums.append(str(k + 1))
            spec['left'] = nums[:len(spec['pins_left'])]
            spec['right'] = nums[len(spec['pins_left']):]
        else:
            ref = spec['part']
            spec = dict(spec, footprint=PMAP[ref]['footprint'])
            pins = {}
            for pname in NL[ref]['pins']:
                num = PMAP[ref]['pads'][pname]
                disp = re.sub(r'^(GND)_\d+$', r'\1', pname)
                pins[num] = (disp, pin_type(spec['pin_types'], pname))
        out += custom_symbol(name, spec, pins)
    return out + ')\n'


def offboard_pin_numbers(spec):
    return {pid: str(k + 1) for k, (pid, disp, t) in enumerate(spec['pins_left'] + spec['pins_right'])}


# ---------------------------------------------------------------- geometry of a placed symbol
def tf(x, y, r):
    """Library point (y up) -> offset on the sheet (y down) for a symbol turned r degrees counter-clockwise."""
    r %= 360
    return {0: (x, -y), 90: (-y, -x), 180: (-x, y), 270: (y, x)}[r]


def label_len(net):
    return 1.1 * len(net) + 3.2


def text_w(s, size=1.27):
    return 0.82 * size * len(s) + 0.5


class Item:
    def __init__(self, ref, unit, lib_id, rot, value, footprint, nets, flags, hide_ref=False, extra_text=None,
                 sym_uuid=None):
        self.ref, self.unit, self.lib_id, self.rot = ref, unit, lib_id, rot
        self.value, self.footprint, self.flags, self.hide_ref = value, footprint, flags, hide_ref
        self.uuid = sym_uuid or mm_ids.symbol_uuid(ref, unit)
        sym = SYMS[lib_id]
        self.units = unit_count(sym)
        x0, y0, x1, y1 = sym_bbox(sym, unit)
        cs = [tf(x, y, rot) for x in (x0, x1) for y in (y0, y1)]
        b = [min(c[0] for c in cs), min(c[1] for c in cs), max(c[0] for c in cs), max(c[1] for c in cs)]
        self.body = tuple(b)
        ext = list(b)
        self.pins, sides = [], set()
        seen_xy = set()
        for p in sym_pins(sym, unit):
            dx, dy = tf(p['x'], p['y'], rot)
            a = math.radians(p['a'])
            ox, oy = tf(-math.cos(a), -math.sin(a), rot)
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[(int(round(ox)), int(round(oy)))]
            sides.add(ang)
            if p['number'] not in nets:
                problems.append('%s unit %d: symbol pin %s (%s) has no entry in netlist.json/pinmap.json' % (ref, unit, p['number'], p['name']))
                continue
            net = nets[p['number']]
            if (round(dx, 3), round(dy, 3)) in seen_xy:
                self.pins.append({'number': p['number'], 'name': p['name'], 'type': p['type'], 'dx': dx, 'dy': dy, 'ang': ang, 'net': net, 'stacked': True})
                continue
            seen_xy.add((round(dx, 3), round(dy, 3)))
            L = label_len(net) if net else 1.0
            ex = {0: (dx, dy - 1.0, dx + L, dy + 1.0), 180: (dx - L, dy - 1.0, dx, dy + 1.0),
                  90: (dx - 1.0, dy - L, dx + 1.0, dy), 270: (dx - 1.0, dy, dx + 1.0, dy + L)}[ang]
            ext = [min(ext[0], ex[0]), min(ext[1], ex[1]), max(ext[2], ex[2]), max(ext[3], ex[3])]
            self.pins.append({'number': p['number'], 'name': p['name'], 'type': p['type'], 'dx': dx, 'dy': dy, 'ang': ang, 'net': net})
        # reference / value (and an optional extra line) on the side of the body that has no pins
        disp_ref = ref + (chr(ord('A') + unit - 1) if self.units > 1 else '')
        lines = ([] if hide_ref else [('Reference', disp_ref)]) + [('Value', value)] + ([('text', extra_text)] if extra_text else [])
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        step = 2.4
        self.texts = {}
        if 90 not in sides and 270 not in sides and len(lines) <= 3:
            # above and below: reference above, the rest below
            above, below = lines[:1] if not hide_ref else [], lines[1:] if not hide_ref else lines
            for k, (kind, s) in enumerate(above):
                self.texts[kind] = (cx, b[1] - 1.9 - k * step, 'center', s)
            for k, (kind, s) in enumerate(below):
                self.texts[kind] = (cx, b[3] + 1.9 + k * step, 'center', s)
        elif 0 not in sides:
            y = cy - (len(lines) - 1) * step / 2
            for k, (kind, s) in enumerate(lines):
                self.texts[kind] = (b[2] + 1.27, y + k * step, 'left', s)
        elif 90 not in sides:
            for k, (kind, s) in enumerate(lines):
                self.texts[kind] = (cx, b[1] - 1.9 - (len(lines) - 1 - k) * step, 'center', s)
        elif 270 not in sides:
            for k, (kind, s) in enumerate(lines):
                self.texts[kind] = (cx, b[3] + 1.9 + k * step, 'center', s)
        else:
            y = cy - (len(lines) - 1) * step / 2
            for k, (kind, s) in enumerate(lines):
                self.texts[kind] = (b[0] - 1.27, y + k * step, 'right', s)
        for kind, (x, y, j, s) in self.texts.items():
            w = text_w(s)
            xa = {'center': x - w / 2, 'left': x, 'right': x - w}[j]
            ext = [min(ext[0], xa), min(ext[1], y - 1.0), max(ext[2], xa + w), max(ext[3], y + 1.0)]
        m = 1.27
        self.ext = (ext[0] - m, ext[1] - m, ext[2] + m, ext[3] + m)
        self.w, self.h = self.ext[2] - self.ext[0], self.ext[3] - self.ext[1]
        self.x = self.y = 0.0

    def text(self):
        x, y = self.x, self.y
        fl = self.flags
        o = ['\t(symbol\n\t\t(lib_id %s)\n\t\t(at %s %s %d)\n\t\t(unit %d)\n' % (q(self.lib_id), f(x), f(y), self.rot, self.unit),
             '\t\t(exclude_from_sim %s)\n\t\t(in_bom %s)\n\t\t(on_board %s)\n\t\t(in_pos_files %s)\n\t\t(dnp %s)\n'
             % tuple('yes' if fl[k] else 'no' for k in ('exclude_from_sim', 'in_bom', 'on_board', 'in_pos_files', 'dnp')),
             '\t\t(uuid %s)\n' % q(self.uuid)]

        def prop(name, val, at=None, just='center', hide=False):
            px, py = at if at else (x, y)
            j = '' if just == 'center' else ' (justify %s)' % just
            # KiCad turns a field with its symbol: on a symbol turned 90/270 a field at 90 reads horizontally
            fa = 90 if self.rot in (90, 270) else 0
            return ('\t\t(property %s %s\n\t\t\t(at %s %s %d)\n\t\t\t(effects (font (size 1.27 1.27))%s%s)\n\t\t)\n'
                    % (q(name), q(val), f(px), f(py), fa, j, ' (hide yes)' if hide else ''))
        for kind, val in (('Reference', self.ref), ('Value', self.value)):
            if kind in self.texts:
                tx, ty, j, _ = self.texts[kind]
                o.append(prop(kind, val, (x + tx, y + ty), j))
            else:
                o.append(prop(kind, val, hide=True))
        o.append(prop('Footprint', self.footprint, hide=True))
        o.append(prop('Datasheet', '', hide=True))
        o.append(prop('Description', self.flags.get('description', ''), hide=True))
        for p in self.pins:
            o.append('\t\t(pin %s (uuid %s))\n' % (q(p['number']), q(mm_ids.item_uuid(self.uuid, 'pin', p['number']))))
        o.append('\t\t(instances\n')
        for proj in PROJECTS:
            o.append('\t\t\t(project %s\n\t\t\t\t(path %s (reference %s) (unit %d))\n\t\t\t)\n'
                     % (q(proj), q('/' + mm_ids.ROOT_SHEET), q(self.ref), self.unit))
        o.append('\t\t)\n\t)\n')
        if 'text' in self.texts:
            tx, ty, j, s = self.texts['text']
            o.append(free_text(s, x + tx, y + ty, 1.27, just=j, italic=True, key=(self.ref, 'extra')))
        for p in self.pins:
            px, py = x + p['dx'], y + p['dy']
            if p.get('stacked'):
                continue
            if p['net']:
                just = 'left' if p['ang'] in (0, 90) else 'right'
                o.append('\t(global_label %s\n\t\t(shape passive)\n\t\t(at %s %s %d)\n\t\t(fields_autoplaced yes)\n'
                         '\t\t(effects (font (size 1.27 1.27)) (justify %s))\n\t\t(uuid %s)\n\t)\n'
                         % (q(p['net']), f(px), f(py), p['ang'], just, q(mm_ids.item_uuid(self.uuid, 'label', p['number']))))
            else:
                o.append('\t(no_connect (at %s %s) (uuid %s))\n' % (f(px), f(py), q(mm_ids.item_uuid(self.uuid, 'nc', p['number']))))
        return ''.join(o)


def free_text(s, x, y, size, just='left', bold=False, italic=False, key=None):
    style = (' (bold yes)' if bold else '') + (' (italic yes)' if italic else '')
    j = '' if just == 'center' else ' (justify %s)' % just
    return ('\t(text %s\n\t\t(exclude_from_sim yes)\n\t\t(at %s %s 0)\n\t\t(effects (font (size %s %s)%s)%s)\n\t\t(uuid %s)\n\t)\n'
            % (q(s), f(x), f(y), f(size), f(size), style, j, q(mm_ids.item_uuid('text', *(key or (s, x, y))))))


# ---------------------------------------------------------------- footprint flags (BOM / position files), like the board
def fp_attr(fpid):
    lib, name = fpid.split(':')
    d = os.path.join(HERE, 'MagicMillipod.pretty') if lib == 'MagicMillipod' else os.path.join(FPDIR, lib + '.pretty')
    path = os.path.join(d, name + '.kicad_mod')
    if not os.path.exists(path):
        problems.append('footprint %s not found (%s)' % (fpid, path))
        return set()
    m = re.search(r'\(attr([^)]*)\)', open(path).read())
    return set(m.group(1).split()) if m else set()


# ---------------------------------------------------------------- guard, then build
def ours(path):
    if not os.path.exists(path):
        return True
    with open(path) as fh:
        head = fh.read(400)
    m = re.search(r'\(generator\s+"?([^")\s]+)', head)
    return bool(m) and m.group(1) == GENERATOR


if '--overwrite' not in sys.argv[1:]:
    hand = [p for p in (SCH, LIB) if not ours(p)]
    if hand:
        print('MAKE_SCHEMATIC STOPPED: %s was saved by KiCad (its generator is no longer %s); it is not overwritten.\n'
              'Move it aside (or keep it and stop generating), or run with --overwrite to replace it.' % (', '.join(hand), GENERATOR))
        sys.exit(3)

os.makedirs(BUILD, exist_ok=True)
# the project footprint library first: the BOM / position-file flags below are read from it, and ERC checks each
# symbol's footprint against it (make_board.py writes the same files again)
import make_footprints  # noqa: E402
pass  # B.6 footprint library is finished and read only: not rebuilt here
lib_text = build_library()
LIB_TMP = os.path.join(BUILD, '.MagicMillipod.kicad_sym.new')
with open(LIB_TMP, 'w') as fh:
    fh.write(lib_text)

# which symbol draws each part
def symbol_for(ref, kind):
    e = S['symbols_by_ref'].get(ref) or S['symbols_by_kind'].get(kind)
    if not e and ref in NL:
        e = {'lib_id': 'MagicMillipod:X_' + ref, 'rotation': 0}
    if not e:
        problems.append('%s (%s): no symbol in schematic_setup.json' % (ref, kind))
    return e


SYMS = {}


def need(lib_id):
    if lib_id not in SYMS:
        lib, name = lib_id.split(':')
        try:
            SYMS[lib_id] = flat_symbol(lib, name)
        except KeyError as e:
            problems.append(str(e))
            return False
    return True


items_by_ref = {}
pin_sets = {}
for ref, part in NL.items():
    e = symbol_for(ref, part['kind'])
    if not e or not need(e['lib_id']):
        continue
    pm = PMAP[ref]
    nets = {}
    if pm['footprint'] is None:      # F2: stands in XF2, no footprint; drawn as a fuse that is not on the board
        for k, (pname, net) in enumerate(part['pins'].items()):
            nets[str(k + 1)] = net
    for pname, net in part['pins'].items():
        if pm['footprint'] is None:
            break
        pads = pads_of(ref, pname)
        if not pads and net is not None:
            problems.append('%s pin %s: no pad in pinmap.json' % (ref, pname))
        for pad in pads:
            if pad in nets and nets[pad] != net:
                problems.append('%s pad %s joins pins on different nets' % (ref, pad))
            nets[pad] = net
    attr = fp_attr(pm['footprint']) if pm['footprint'] else set()
    fitted = part['fitted']
    lib_flags = SYMS[e['lib_id']]
    flags = {'exclude_from_sim': (first(lib_flags, 'exclude_from_sim') or ['', 'no'])[1] == 'yes',
             'in_bom': fitted and 'exclude_from_bom' not in attr,
             'on_board': pm['footprint'] is not None,
             'in_pos_files': fitted and pm['footprint'] is not None and 'exclude_from_pos_files' not in attr,
             'dnp': not fitted,
             'description': ''}
    sym = SYMS[e['lib_id']]
    units = unit_count(sym)
    all_pins = set()
    for u in range(1, units + 1):
        all_pins |= {p['number'] for p in sym_pins(sym, u)}
    pin_sets[ref] = all_pins
    if all_pins != set(nets):
        problems.append('%s: symbol %s pins %s, footprint pads from pinmap.json %s'
                        % (ref, e['lib_id'], sorted(all_pins), sorted(nets)))
        continue
    extra = None
    if part.get('label'):
        extra = 'board: "%s"' % part['label']
    if not fitted:
        extra = (extra + ', ' if extra else '') + 'NOT FITTED'
    items_by_ref[ref] = [Item(ref, u, e['lib_id'], e.get('rotation', 0), part['value'], pm['footprint'] or '', nets, flags,
                              extra_text=extra if u == 1 else None) for u in range(1, units + 1)]

for op in S['offboard_parts']:
    lib_id = op['symbol']
    if not need(lib_id):
        continue
    name = lib_id.split(':')[1]
    numbers = offboard_pin_numbers(S['custom_symbols'][name])
    nets = {numbers[pid]: net for pid, net in op['pins'].items()}
    flags = {'exclude_from_sim': True, 'in_bom': False, 'on_board': False, 'in_pos_files': False, 'dnp': False,
             'description': op['source']}
    items_by_ref[op['ref']] = [Item(op['ref'], 1, lib_id, 0, op['value'], '', nets, flags, extra_text='off-board: not on the PCB')]

flags_by_block = {}
need('power:PWR_FLAG')
for k, pf in enumerate(S['power_flags']):
    ref = '#FLG%02d' % (k + 1)
    it = Item(ref, 1, 'power:PWR_FLAG', 0, 'PWR_FLAG', '', {'1': pf['net']},
              {'exclude_from_sim': False, 'in_bom': True, 'on_board': True, 'in_pos_files': True, 'dnp': False,
               'description': pf['why']}, hide_ref=True)
    flags_by_block.setdefault(pf['block'], []).append(it)

PLC = json.load(open(os.path.join(ROOT, 'design', 'placement.json')))
POS = {p['ref']: (p['x'], p['y']) for p in PLC['parts']}
assigned = {}
for ref in NL:
    if ref not in POS:
        POS[ref] = (None, None)
for b in S['blocks']:
    b['refs'] = []
for ref in sorted(NL, key=lambda r: (re.sub(r'\d+$', '', r), int(re.sub(r'\D', '', r) or 0))):
    x, y = POS[ref]
    for b in S['blocks']:
        hit = False
        if 'kinds' in b and NL[ref]['kind'] in b['kinds']:
            hit = True
        if 'zone' in b and x is not None and b['zone'][0] <= x < b['zone'][2] and b['zone'][1] <= y < b['zone'][3] \
                and not ('kinds' in b and False):
            hit = True
        if 'prefix' in b and re.match(b['prefix'], ref):
            hit = True
        if hit:
            b['refs'].append(ref)
            break
    else:
        problems.append('%s is in no block' % ref)
S['blocks'] = [b for b in S['blocks'] if b.get('refs')]
placed = set()
for b in S['blocks']:
    for r in b['refs']:
        if r in placed:
            problems.append('%s is in two blocks' % r)
        placed.add(r)
missing = (set(NL) | {op['ref'] for op in S['offboard_parts']}) - placed
if missing:
    problems.append('parts in no block of schematic_setup.json: %s' % sorted(missing))
if problems:
    die(1, problems)

# ---------------------------------------------------------------- layout: blocks in columns, parts packed in rows
X0, Y0, COL_GAP, BLOCK_GAP, PAD, ITEM_GAP = 20.32, 27.94, 7.62, 7.62, 3.81, 2.54
TITLE, NOTE = 2.54, 1.5
cols = {}
for b in S['blocks']:
    cols.setdefault(b['column'], []).append(b)
body = []
frames = []
col_x = X0
extent = [0.0, 0.0]


def snap_up(v):
    return math.ceil(v / G - 1e-9) * G


for c in sorted(cols):
    width = max(b['width'] for b in cols[c])
    y = Y0
    for b in cols[c]:
        items = [it for r in b['refs'] for it in items_by_ref[r]] + flags_by_block.get(b['title'], [])
        wmax = max(it.w for it in items) + 2 * PAD
        bw = max(b['width'], wmax)
        notes = []
        for n in b.get('notes', []):
            notes += textwrap.wrap(n, int((bw - 2 * PAD) / (0.82 * NOTE)))
        head = PAD + TITLE + 1.5 + len(notes) * (NOTE * 1.7) + 1.5
        cx, rowy, rowh = col_x + PAD, y + head, 0.0
        for it in items:
            if cx + it.w > col_x + bw - PAD + 1e-6 and cx > col_x + PAD:
                cx, rowy, rowh = col_x + PAD, rowy + rowh + ITEM_GAP, 0.0
            it.x = snap_up(cx - it.ext[0])
            it.y = snap_up(rowy - it.ext[1])
            cx = it.x + it.ext[2] + ITEM_GAP
            rowh = max(rowh, it.y + it.ext[3] - rowy)
        bh = rowy + rowh + PAD - y
        frames.append((b['title'], notes, col_x, y, bw, bh))
        width = max(width, bw)
        extent = [max(extent[0], col_x + bw), max(extent[1], y + bh)]
        y += bh + BLOCK_GAP
    col_x += width + COL_GAP

PAPERS = [('A3', 420, 297), ('A2', 594, 420), ('A1', 841, 594), ('A0', 1189, 841)]
TB_W, TB_H, MARGIN = 112.0, 42.0, 12.0     # the title block in the bottom-right corner of KiCad's default sheet
for paper, PW, PH in PAPERS:
    if extent[0] + MARGIN <= PW and extent[1] + MARGIN <= PH:
        clash = any(x + w > PW - MARGIN - TB_W and y + h > PH - MARGIN - TB_H for _, _, x, y, w, h in frames)
        if not clash:
            break
else:
    die(1, ['the drawing (%.0f x %.0f mm) does not fit an A0 sheet' % tuple(extent)])

# ---------------------------------------------------------------- write
out = ['(kicad_sch\n\t(version 20250114)\n\t(generator %s)\n\t(generator_version "10.0")\n\t(uuid %s)\n\t(paper %s)\n'
       % (q(GENERATOR), q(mm_ids.ROOT_SHEET), q(paper)),
       '\t(title_block\n\t\t(title %s)\n\t\t(date %s)\n\t\t(rev %s)\n\t\t(comment 1 %s)\n\t)\n'
       % (q(S['title']), q(S['date']), q(S['rev']), q(S['comment']))]
out.append('\t(lib_symbols\n')
for lib_id in sorted(SYMS):
    node = copy.deepcopy(SYMS[lib_id])
    node[1] = Q(lib_id)
    out.append(dump(node, 2) + '\n')
out.append('\t)\n')
out.append(free_text('Every connection is made by net name: all pins with the same label are one net (global labels, no wires). '
                     'X = pin not connected. Pin numbers are the footprint pad numbers.', X0, Y0 - 5.08, 1.8, key=('legend',)))
for title, notes, x, y, w, h in frames:
    out.append('\t(rectangle\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke (width 0.3) (type dash))\n\t\t(fill (type none))\n\t\t(uuid %s)\n\t)\n'
               % (f(x), f(y), f(x + w), f(y + h), q(mm_ids.item_uuid('frame', title))))
    out.append(free_text(title, x + PAD, y + PAD + TITLE * 0.8, TITLE, bold=True, key=('title', title)))
    for k, n in enumerate(notes):
        out.append(free_text(n, x + PAD, y + PAD + TITLE + 1.5 + (k + 0.8) * NOTE * 1.7, NOTE, key=('note', title, k)))
for b in S['blocks']:
    for r in b['refs']:
        for it in items_by_ref[r]:
            out.append(it.text())
    for it in flags_by_block.get(b['title'], []):
        out.append(it.text())
out.append('\t(sheet_instances\n\t\t(path "/" (page "1"))\n\t)\n\t(embedded_fonts no)\n)\n')
sch_text = ''.join(out)


def write(path, text):
    with open(path + '.new', 'w') as fh:
        fh.write(text)
    os.replace(path + '.new', path)


def lib_table(entries):
    rows = ''.join('  (lib (name %s)(type "KiCad")(uri %s)(options "")(descr %s))\n' % (q(n), q(u), q(d)) for n, u, d in entries)
    return '(sym_lib_table\n  (version 7)\n%s)\n' % rows


stock_libs = sorted({lid.split(':')[0] for lid in SYMS} - {'MagicMillipod'})


def table_entries(prefix):
    return ([('MagicMillipod', prefix + 'MagicMillipod.kicad_sym', 'made by make_schematic.py')]
            + [(lib, '${KICAD10_SYMBOL_DIR}/%s.kicad_sym' % lib, '') for lib in stock_libs])


os.replace(LIB_TMP, LIB)
write(SCH, sch_text)
write(SCH_BUILD, sch_text)
write(os.path.join(BUILD, 'sym-lib-table'), lib_table(table_entries('${KIPRJMOD}/../')))
mine = lib_table(table_entries('${KIPRJMOD}/'))
tbl = os.path.join(HERE, 'sym-lib-table')
if os.path.exists(tbl) and open(tbl).read() != mine:
    names = set(re.findall(r'\(name "([^"]+)"\)', open(tbl).read()))
    if not names <= {n for n, _, _ in table_entries('')}:
        print('sym-lib-table kicad/sym-lib-table lists libraries this script does not make (%s): left as it is'
              % ', '.join(sorted(names - {n for n, _, _ in table_entries('')})))
    else:
        write(tbl, mine)
else:
    write(tbl, mine)

n_sym = sum(len(v) for v in items_by_ref.values())
n_lab = sum(1 for v in items_by_ref.values() for it in v for p in it.pins if p['net'])
n_nc = sum(1 for v in items_by_ref.values() for it in v for p in it.pins if not p['net'])
print('schematic    %s: %d parts (%d symbol units), %d power flags, %d net labels, %d no-connect flags, sheet %s'
      % (os.path.relpath(SCH, ROOT), len(items_by_ref), n_sym, len(S['power_flags']), n_lab, n_nc, paper))
print('library      %s: %s' % (os.path.relpath(LIB, ROOT), ', '.join(S['custom_symbols'])))
print('symbols      %s' % ', '.join(sorted(SYMS)))
