#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MagicMillipod carrier board rev B.5: circuit SIMULATION with ngspice.

WHAT THIS IS
    Real circuit simulation (ngspice-45.2, the shared library bundled with KiCad
    10.0.9, driven through ctypes). Every simulated circuit is built FROM
    design/netlist.json: the parts, their values and the nets they sit on. Only the
    device models (tests/sim/models.lib) and the outside world (supplies, the Pico's
    pins, the level shifter's output stage, the regulator, the UV light, a pressed
    button, a mis-wired voltage, a 12 V adapter in the wrong socket) are written by hand, and the outside world is
    attached to netlist PINS (for example U1.GP14 or J4.4), so a re-wired pin moves
    the stimulus with it.

    Each result is compared with the matching hand-calculation line in
    tests/numbers/RESULTS.md (read at run time, by check number) with a tolerance
    fixed in this file before the first simulation was run, and with its datasheet
    limit. A check FAILS if it breaks its limit OR disagrees with the hand
    calculation by more than its tolerance. An ngspice problem (singular matrix,
    time step too small, no new plot, transient cut short) is an ERROR, never a pass.

HOW TO RUN (standard library only)
    python3 -I tests/sim/run_sim.py                  run every check, print the table
    python3 -I tests/sim/run_sim.py --write-results  the same, and write tests/sim/RESULTS.md
    Exit code 0 only if every check passes (no FAIL, no ERROR).

    tests/sim/mutants.py plants faults in an in-memory copy of netlist.json and
    shows that these checks catch them.
"""

import copy
import ctypes
import json
import math
import os
import re
import sys
import time
from ctypes import CFUNCTYPE, POINTER, Structure, c_bool, c_char_p, c_double, c_int, c_short, c_void_p

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NETLIST_PATH = os.path.join(ROOT, "design", "netlist.json")
HAND_PATH = os.path.join(ROOT, "tests", "numbers", "RESULTS.md")
MODELS_PATH = os.path.join(HERE, "models.lib")
RESULTS_PATH = os.path.join(HERE, "RESULTS.md")
LIBNGSPICE = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"


class SimError(Exception):
    """ngspice or netlist-building problem: the check becomes ERROR, never PASS."""


# =============================================================================
# 1. ngspice shared-library driver
# =============================================================================
class _VecInfo(Structure):
    _fields_ = [("v_name", c_char_p), ("v_type", c_int), ("v_flags", c_short),
                ("v_realdata", POINTER(c_double)), ("v_compdata", c_void_p), ("v_length", c_int)]


_SendChar = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
_SendStat = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
_ControlledExit = CFUNCTYPE(c_int, c_int, c_bool, c_bool, c_int, c_void_p)
_SendData = CFUNCTYPE(c_int, c_void_p, c_int, c_int, c_void_p)
_SendInitData = CFUNCTYPE(c_int, c_void_p, c_int, c_void_p)
_BGRunning = CFUNCTYPE(c_int, c_bool, c_int, c_void_p)

# Lines that mean the result cannot be trusted. Anything matching is an ERROR.
_BAD = re.compile(r"singular matrix|timestep too small|error|fatal|stepping failed|transient op started|"
                  r"unknown|could not|no such|not found|unrecognized|aborted|cannot", re.I)
_IGNORE = re.compile(r"can't find the initialization file spinit", re.I)
_DONE = re.compile(r"(gmin|source) stepping completed", re.I)
_STEPFAIL = re.compile(r"stepping failed", re.I)


class NgSpice:
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        if not os.path.exists(LIBNGSPICE):
            raise SimError(f"ngspice library not found at {LIBNGSPICE}")
        self.lib = ctypes.CDLL(LIBNGSPICE)
        self.out = []

        def _sc(s, i, p):
            self.out.append(s.decode(errors="replace"))
            return 0

        def _ss(s, i, p):
            return 0

        def _ce(status, unload, quit_, i, p):
            self.out.append(f"stderr ngspice exit request {status}")
            return 0

        def _bg(running, i, p):
            return 0

        # keep references, or ctypes frees the callbacks
        self._cb = (_SendChar(_sc), _SendStat(_ss), _ControlledExit(_ce), _SendData(), _SendInitData(), _BGRunning(_bg))
        lib = self.lib
        lib.ngSpice_Init.argtypes = [_SendChar, _SendStat, _ControlledExit, _SendData, _SendInitData, _BGRunning, c_void_p]
        lib.ngSpice_Command.argtypes = [c_char_p]
        lib.ngSpice_Circ.argtypes = [POINTER(c_char_p)]
        lib.ngGet_Vec_Info.restype = POINTER(_VecInfo)
        lib.ngGet_Vec_Info.argtypes = [c_char_p]
        lib.ngSpice_CurPlot.restype = c_char_p
        lib.ngSpice_AllVecs.restype = POINTER(c_char_p)
        lib.ngSpice_AllVecs.argtypes = [c_char_p]
        if lib.ngSpice_Init(*self._cb, None) != 0:
            raise SimError("ngSpice_Init failed")
        self.version = next((l for l in self.out if "ngspice-" in l), "ngspice (version line not seen)").replace("stdout", "").strip(" *")
        self.runs = 0

    def _cmd(self, s):
        return self.lib.ngSpice_Command(s.encode())

    def run(self, lines, tstop=None):
        """Load a netlist (list of lines, .end added), run it, return {vector name: list of floats}."""
        self.out.clear()
        self._cmd("destroy all")
        before = self.lib.ngSpice_CurPlot()
        before = before.decode() if before else ""
        arr = (c_char_p * (len(lines) + 2))(*[l.encode() for l in lines], b".end", None)
        rc = self.lib.ngSpice_Circ(arr)
        if rc != 0:
            raise SimError(f"ngSpice_Circ returned {rc}: " + " | ".join(self.out[-5:]))
        self._cmd("run")
        self.runs += 1
        bad = [l for l in self.out if _BAD.search(l) and not _IGNORE.search(l)]
        # ngspice tries dynamic gmin stepping, then true gmin stepping, then source stepping; a step that
        # fails is harmless when a later one reports "completed" (the operating point is then a real solution)
        if any(_DONE.search(l) for l in self.out):
            bad = [l for l in bad if not _STEPFAIL.search(l)]
        plot = self.lib.ngSpice_CurPlot()
        plot = plot.decode() if plot else ""
        vecs = {}
        if plot and plot != before and plot != "const":
            names = self.lib.ngSpice_AllVecs(plot.encode())
            k = 0
            while names[k]:
                n = names[k].decode()
                k += 1
                info = self.lib.ngGet_Vec_Info(f"{plot}.{n}".encode())
                if info and info.contents.v_realdata:
                    c = info.contents
                    vecs[n.lower()] = [c.v_realdata[j] for j in range(c.v_length)]
        self._cmd("remcirc")
        self._cmd("destroy all")
        if bad:
            raise SimError("ngspice: " + " | ".join(dict.fromkeys(l.replace("stderr ", "").replace("stdout ", "") for l in bad)))
        if not vecs:
            raise SimError(f"ngspice produced no new plot (before '{before}', after '{plot}')")
        if tstop is not None:
            t = vecs.get("time")
            if not t or t[-1] < tstop * 0.999:
                raise SimError(f"transient stopped at {t[-1] if t else 'nothing'} s, asked for {tstop} s")
        return vecs


# =============================================================================
# 2. The hand calculations (tests/numbers/RESULTS.md), read by check number
# =============================================================================
_PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}
_BASE = {"V", "A", "W", "J", "s", "C", "ohm", "x", "dB", "A2s", "F"}


def parse_quantity(text):
    m = re.fullmatch(r"\s*([-+]?[0-9.]+(?:e[-+]?\d+)?)\s*([A-Za-z0-9]*)\s*", text)
    if not m:
        raise SimError(f"cannot read the value '{text}'")
    num, unit = float(m.group(1)), m.group(2)
    if unit in _BASE or unit == "":
        return num, unit
    if unit[0] in _PREFIX and unit[1:] in _BASE:
        return num * _PREFIX[unit[0]], unit[1:]
    raise SimError(f"unknown unit in '{text}'")


def load_hand(path=HAND_PATH):
    rows = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = [c.strip() for c in line.split("|")]
            if len(cells) > 4 and re.fullmatch(r"\d+\.\d\d", cells[1] or ""):
                try:
                    val, unit = parse_quantity(cells[3])
                except SimError:
                    continue
                rows[cells[1]] = dict(id=cells[1], quantity=cells[2], value=val, unit=unit, text=cells[3],
                                      result=cells[6] if len(cells) > 6 else "")
    return rows


# =============================================================================
# 3. The netlist: parts -> SPICE elements, built from design/netlist.json
# =============================================================================
def load_netlist(path=NETLIST_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


with open(MODELS_PATH, encoding="utf-8") as _f:
    MODELS_TEXT = _f.read()
MODEL_PARAMS = set(re.findall(r"\b([A-Z][A-Z0-9_]+)\s*=", " ".join(l for l in MODELS_TEXT.splitlines() if l.lower().startswith(".param"))))

NET_ALIAS = {"GND": "0"}


def node(net):
    """SPICE node for a net name. '+12V' -> 'n_p12v', 'VIN_RAW' -> 'n_vin_raw', GND -> 0."""
    if net in NET_ALIAS:
        return NET_ALIAS[net]
    return "n_" + re.sub(r"[^a-z0-9]", "_", net.lower().replace("+", "p"))


def check_node_names(nl):
    seen = {}
    for part in nl["parts"].values():
        for net in part.get("pins", {}).values():
            if net is None:
                continue
            n = node(net)
            if seen.setdefault(n, net) != net:
                raise SimError(f"nets '{seen[n]}' and '{net}' map to the same SPICE node '{n}'")


def parse_resistor(v):
    m = re.fullmatch(r"\s*([0-9.]+)\s*([kKM]?)\s*(?:ohm)?\s*", v)
    if not m:
        raise SimError(f"cannot read resistor value '{v}'")
    return float(m.group(1)) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6}[m.group(2)]


def parse_capacitor(v):
    m = re.match(r"\s*([0-9.]+)\s*(pF|nF|uF|mF)\b", v)
    if not m:
        raise SimError(f"cannot read capacitor value '{v}'")
    c = float(m.group(1)) * {"pF": 1e-12, "nF": 1e-9, "uF": 1e-6, "mF": 1e-3}[m.group(2)]
    if "electrolytic" in v:
        vm = re.search(r"(\d+)\s*V\b", v)
        key = f"ESR_ELEC_{m.group(1).replace('.', 'P')}{m.group(2)[0].upper()}_{vm.group(1) if vm else '?'}V"
    else:
        key = "ESR_CER_100N"            # one ESR for every ceramic (models.lib)
    if key not in MODEL_PARAMS:
        raise SimError(f"no ESR in models.lib for capacitor '{v}' (looked for {key})")
    return c, key


ELECTRICAL = {"resistor", "capacitor", "capacitor_polarised", "fuse", "pmos", "nmos", "diode", "zener", "led",
              "jumper2", "jumper3", "tactile_switch", "dip_switch"}


def part_elements(ref, part, pinnode, scale, iparams, closed):
    """SPICE lines for one fitted part, and its DC-conducting node pairs (for the no-DC-path check)."""
    kind, val = part["kind"], part["value"]
    k = scale.get(ref, 1.0)
    ip = (" " + iparams[ref]) if ref in iparams else ""
    p = pinnode
    if kind == "resistor":
        r = parse_resistor(val) * k
        return [f"R{ref} {p('1')} {p('2')} {r:.6g}"], [(p("1"), p("2"))]
    if kind in ("capacitor", "capacitor_polarised"):
        a, b = ("+", "-") if kind == "capacitor_polarised" else ("1", "2")
        c, esr = parse_capacitor(val)
        mid = f"c_{ref.lower()}_esr"
        return [f"C{ref} {p(a)} {mid} {c * k:.6g}", f"RESR{ref} {mid} {p(b)} {{{esr}}}"], [(mid, p(b))]
    if kind == "fuse":
        if "3 A hold" in val:
            model = "MFR300"
        elif "5 A hold" in val:
            model = "MFR500"
        else:
            raise SimError(f"{ref}: no fuse model for '{val}'")
        return [f"X{ref} {p('1')} {p('2')} {model}{ip}"], [(p("1"), p("2"))]
    if kind in ("pmos", "nmos"):
        if "IRF4905" in val and kind == "pmos":
            model = "IRF4905"
        elif "IRLZ44N" in val and kind == "nmos":
            model = "IRLZ44N"
        else:
            raise SimError(f"{ref}: no MOSFET model for '{val}'")
        return [f"M{ref} {p('D')} {p('G')} {p('S')} {model}{ip}"], [(p("D"), p("S"))]
    if kind in ("diode", "zener", "led"):
        if kind == "zener" and "12V" in val:
            line = f"D{ref} {p('A')} {p('K')} DZ12"
        elif kind == "led":
            line = f"D{ref} {p('A')} {p('K')} DLED_GREEN"
        elif "1N5819" in val:
            line = f"X{ref} {p('A')} {p('K')} D1N5819{ip}"
        elif "BAT85" in val:
            line = f"X{ref} {p('A')} {p('K')} BAT85{ip}"
        elif "SB560" in val:
            line = f"D{ref} {p('A')} {p('K')} DSB560"
        else:
            raise SimError(f"{ref}: no diode model for '{val}'")
        return [line], [(p("A"), p("K"))]
    if kind == "jumper2":
        if part.get("default") == "closed" or ref in closed:
            return [f"RJ{ref} {p('1')} {p('2')} 1m"], [(p("1"), p("2"))]
        return [], []
    if kind == "jumper3":
        side = part.get("default")
        if side not in ("A", "B"):
            raise SimError(f"{ref}: unknown jumper default '{side}'")
        return [f"RJ{ref} {p('C')} {p(side)} 1m"], [(p("C"), p(side))]
    if kind in ("tactile_switch", "dip_switch"):
        return [], []                    # open unless a check closes them through the outside world
    raise SimError(f"{ref}: kind '{kind}' is not electrical")


class World:
    """The outside world, attached to netlist pins ('U1.GP14'), internal nodes ('~name') or ground ('0')."""

    def __init__(self, nl):
        self.nl = nl
        self.lines, self.edges, self.seed_nets = [], [], set()

    def n(self, spec):
        if spec == "0":
            return "0"
        if spec.startswith("~"):
            return "w_" + spec[1:]
        ref, _, pin = spec.partition(".")
        part = self.nl["parts"].get(ref)
        if part is None or pin not in part.get("pins", {}):
            raise SimError(f"outside world attaches to {spec}, which is not in the netlist")
        if part.get("fitted") is False:
            raise SimError(f"outside world attaches to {spec}, but {ref} is not fitted")
        net = part["pins"][pin]
        if net is None:
            raise SimError(f"outside world attaches to {spec}, which is not connected")
        self.seed_nets.add(net)
        return node(net)

    def add(self, name, nodes, value, dc=True):
        """dc: True = every pair of its nodes conducts DC; False = none; or a list of index pairs."""
        nn = [self.n(x) for x in nodes]
        self.lines.append(f"{name} {' '.join(nn)} {value}")
        pairs = [(0, 1)] if dc is True else ([] if dc is False else dc)
        self.edges += [(nn[a], nn[b]) for a, b in pairs]
        return nn


def build(nl, world, scale=None, iparams=None, sense=(), closed=()):
    """Collect every fitted electrical part reachable from the outside world's nets (walking through
    parts, stopping at GND) and return (element lines, DC edges, list of part refs)."""
    scale, iparams = scale or {}, iparams or {}
    check_node_names(nl)
    parts = nl["parts"]
    on_net = {}
    for ref, part in parts.items():
        if part.get("fitted") is False or part["kind"] not in ELECTRICAL:
            continue
        for pin, net in part["pins"].items():
            if net is not None:
                on_net.setdefault(net, []).append(ref)
    todo, seen_nets, used = list(world.seed_nets), set(), []
    while todo:
        net = todo.pop()
        if net in seen_nets or net == "GND":
            continue
        seen_nets.add(net)
        for ref in on_net.get(net, []):
            if ref not in used:
                used.append(ref)
                todo += [n for n in parts[ref]["pins"].values() if n is not None]
    lines, edges = [], []
    sense = set(sense)
    for ref in sorted(used):
        part = parts[ref]

        memo = {}

        def pinnode(pin, _ref=ref, _part=part, _memo=memo):
            if pin in _memo:
                return _memo[pin]
            if pin not in _part["pins"]:
                raise SimError(f"{_ref} has no pin '{pin}'")
            net = _part["pins"][pin]
            base = node(net) if net is not None else f"nc_{_ref.lower()}_{pin.lower()}"
            if (_ref, pin) in sense:
                s = f"s_{_ref.lower()}_{pin.lower()}"
                lines.append(f"VS_{_ref}_{pin} {base} {s} 0")
                edges.append((base, s))
                base = s
            _memo[pin] = base
            return base
        el, ed = part_elements(ref, part, pinnode, scale, iparams, closed)
        lines += el
        edges += ed
    for ref, pin in sense:
        if ref not in used:
            raise SimError(f"current sense asked on {ref}.{pin}, but {ref} is not in this circuit")
    return lines, edges, used


def floating_nodes(lines, edges):
    """Nodes with no DC path to ground (union-find over resistors, diodes, channels, sources)."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        parent[find(a)] = find(b)
    nodes = set()
    for l in lines:
        tok = l.split()
        if not tok or tok[0].startswith("."):
            continue
        c = tok[0][0].upper()
        cnt = {"R": 2, "C": 2, "L": 2, "D": 2, "V": 2, "I": 2, "B": 2, "M": 3, "S": 4}.get(c)
        if c == "X":
            cnt = len([t for t in tok[1:] if "=" not in t]) - 1
        if cnt:
            nodes.update(tok[1:1 + cnt])
    g = find("0")
    return sorted(n for n in nodes if n != "0" and find(n) != g)


class Sim:
    """Result of one simulation, read by net, pin, world node, source or sense name."""

    def __init__(self, vec, nl, floating, parts, is_op):
        self.vec, self.nl, self.floating, self.parts, self.is_op = vec, nl, floating, parts, is_op

    def _get(self, name):
        if name == "0":
            return 0.0 if self.is_op else [0.0] * len(self.vec["time"])
        if name not in self.vec:
            raise SimError(f"no vector '{name}' in the result")
        v = self.vec[name]
        return v[0] if self.is_op else v

    def net(self, net):
        return self._get(node(net))

    def pin(self, spec):
        ref, _, p = spec.partition(".")
        net = self.nl["parts"][ref]["pins"][p]
        if net is None:
            raise SimError(f"{spec} is not connected")
        return self.net(net)

    def w(self, name):
        return self._get("w_" + name)

    def i(self, src):
        """Current INTO the + terminal of a voltage source (SPICE convention)."""
        return self._get(src.lower() + "#branch")

    def isense(self, ref, pin):
        """Current from the net into that part's pin."""
        return self._get(f"vs_{ref.lower()}_{pin.lower()}#branch")

    def t(self):
        return self.vec["time"]


FLOATING_LOG = []          # (circuit tag, run title, floating nodes) of every run


def simulate(nl, title, world, analysis, tstop=None, scale=None, iparams=None, sense=(), closed=(), temp=25.0, save=None,
             nodeset=None):
    """nodeset {net name: volts}: a starting guess for the operating point (it does not force anything)"""
    lines, edges, used = build(nl, world, scale, iparams, sense, closed)
    alle = edges + world.edges
    allines = lines + world.lines
    flo = floating_nodes(allines, alle)
    FLOATING_LOG.append((title, flo))
    keep = [f"RKEEP_{n} {n} 0 1e12" for n in flo]     # lets the run finish; the gated check still FAILS
    net = ([f"* {title}"] + MODELS_TEXT.splitlines() + ["* ---- board (from design/netlist.json) ----"] + lines +
           ["* ---- outside world ----"] + world.lines + keep +
           [f".temp {temp}", ".options noacct"] + ([save] if save else []) +
           ([".nodeset " + " ".join(f"v({node(k)})={v:.6g}" for k, v in nodeset.items())] if nodeset else []) + [analysis])
    vec = NgSpice.get().run(net, tstop)
    return Sim(vec, nl, flo, used, analysis.strip().lower().startswith(".op"))


def cross(t, y, level, t_from=0.0, rising=True):
    """First time after t_from at which y crosses level (linear interpolation); None if never."""
    for k in range(1, len(t)):
        if t[k] < t_from:
            continue
        a, b = y[k - 1], y[k]
        if (rising and a < level <= b) or (not rising and a > level >= b):
            return t[k - 1] + (t[k] - t[k - 1]) * (level - a) / (b - a) if b != a else t[k]
    return None


def integrate(t, y, t0=None, t1=None):
    s = 0.0
    for k in range(1, len(t)):
        if (t0 is not None and t[k] < t0) or (t1 is not None and t[k - 1] > t1):
            continue
        s += 0.5 * (y[k] + y[k - 1]) * (t[k] - t[k - 1])
    return s


# =============================================================================
# 4. Checks, comparison with the hand calculation, reporting
# =============================================================================
#   Comparison kinds (tolerances are fixed here, before the first simulation was run):
#     ("two", rel, abs)         |sim - hand| <= max(rel x |hand|, abs)
#     ("upper", over, floor)    the hand line is an UPPER BOUND (a worst-case corner or a simplification
#                               that can only over-estimate): hand x floor <= sim <= hand x (1 + over)
#     ("bracket", lo, hi)       lo <= sim <= hi, the two ends taken from hand lines named in the note
#     ("info",)                 shown, not gated (only where the hand line itself is information)
DC_R = ("two", 0.01, 1e-3)       # resistor network with ideal sources: 1 % (or 1 mV)
DC_RD = ("two", 0.02, 1e-3)      # resistor network with a diode leakage or U4 output model: 2 %
TRAN_RC = ("two", 0.15, 0.0)     # first-order RC edges: 15 %
TRAN = ("two", 0.30, 0.0)        # transients with semiconductor and wiring assumptions: 30 %


class Report:
    def __init__(self, hand):
        self.hand, self.rows, self.notes = hand, [], {}

    def check(self, cid, circuit, quantity, sim, unit, limit=None, hand=None, cmp=None, note="", guard=None, hand_value=None):
        """limit: (op, value, source). hand: RESULTS.md check number. guard: words that must appear in that
        hand line's quantity (protects against a renumbered RESULTS.md). hand_value: (value, citation) when
        the hand figure is not a numbered table line."""
        row = dict(id=cid, circuit=circuit, quantity=quantity, sim=sim, unit=unit, limit=limit, hand=hand,
                   cmp=cmp, note=note, hand_val=None, hand_txt="", agree=None, lim_ok=None, status="PASS", why="")
        if hand is not None:
            h = self.hand.get(hand)
            if h is None:
                row.update(status="ERROR", why=f"hand line {hand} not found in RESULTS.md")
                self.rows.append(row)
                return row
            if guard and not all(g.lower() in h["quantity"].lower() for g in guard):
                row.update(status="ERROR", why=f"hand line {hand} no longer reads '{' / '.join(guard)}'")
                self.rows.append(row)
                return row
            row["hand_val"], row["hand_txt"] = h["value"], f"{hand}: {h['text']}"
        elif hand_value is not None:
            row["hand_val"], row["hand_txt"] = hand_value[0], hand_value[1]
        if sim is None or (isinstance(sim, float) and math.isnan(sim)):
            row.update(status="FAIL", why="no value (an edge or crossing never happened)")
            self.rows.append(row)
            return row
        if limit is not None:
            op, lv, _src = limit
            row["lim_ok"] = (sim <= lv) if op == "<=" else (sim >= lv)
        if row["hand_val"] is not None and cmp is not None and cmp[0] != "info":
            hv = row["hand_val"]
            if cmp[0] == "two":
                row["agree"] = abs(sim - hv) <= max(cmp[1] * abs(hv), cmp[2])
            elif cmp[0] == "upper":
                row["agree"] = hv * cmp[2] <= sim <= hv * (1 + cmp[1]) + 1e-15
            elif cmp[0] == "bracket":
                row["agree"] = cmp[1] <= sim <= cmp[2]
        if limit is None and (cmp is None or cmp[0] == "info") and row["hand_val"] is not None:
            row["status"] = "INFO"
        fails = []
        if row["lim_ok"] is False:
            fails.append("breaks its limit")
        if row["agree"] is False:
            fails.append("disagrees with the hand calculation")
        if fails:
            row.update(status="FAIL", why=" and ".join(fails))
        self.rows.append(row)
        return row

    def info(self, cid, circuit, quantity, sim, unit, limit=None, note=""):
        """Shown, not gated (circuit 6, a plug in the wrong socket): the limit is printed and an excess is named, but
        nothing FAILS, because the finding is the point. The verdicts are worked out from these rows."""
        row = dict(id=cid, circuit=circuit, quantity=quantity, sim=sim, unit=unit, limit=limit, hand=None, cmp=None, note=note,
                   hand_val=None, hand_txt="", agree=None, lim_ok=None, status="INFO", why="")
        if limit is not None and sim is not None and not (isinstance(sim, float) and math.isnan(sim)):
            op, lv, _src = limit
            row["lim_ok"] = (sim <= lv) if op == "<=" else (sim >= lv)
            if not row["lim_ok"]:
                row["why"] = "over its limit (information: a mis-plug finding)"
        self.rows.append(row)
        return row

    def error(self, cid, circuit, msg):
        self.rows.append(dict(id=cid, circuit=circuit, quantity="(simulation could not run)", sim=None, unit="",
                              limit=None, hand=None, cmp=None, note="", hand_val=None, hand_txt="", agree=None,
                              lim_ok=None, status="ERROR", why=msg))

    def floating(self, cid, circuit, runs):
        bad = [(t, f) for t, f in runs if f]
        note = "; ".join(f"{t}: {', '.join(f)}" for t, f in bad) or "every node of every run has a DC path to ground"
        self.check(cid, circuit, "nodes with no DC path to ground (a floating gate or input), all runs of this circuit",
                   float(sum(len(f) for _, f in bad)), "", limit=("<=", 0.0, "a node with no DC path is undefined in a real board"),
                   note=note)


def guarded(R, gid, circuit, fn):
    start = len(FLOATING_LOG)
    try:
        fn()
    except SimError as e:
        R.error(gid, circuit, str(e)[:400])
    return FLOATING_LOG[start:]


def fmt(v, unit=""):
    if v is None:
        return "-"
    if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
        return str(v)
    if unit in ("C", "x", "", "dB"):
        return f"{v:.4g} {unit}".strip()
    a = abs(v)
    for f, p in ((1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if a >= f * 0.9995:
            return f"{v / f:.4g} {p}{unit}"
    return f"{v:.3g} {unit}" if v else f"0 {unit}"


# =============================================================================
# 5. Pieces of the outside world used by several circuits
# =============================================================================
V12, SUP_TOL = 12.0, 0.05       # DEC s3: 12 V nominal; TN SUPPLY_TOL +/-5 %
V33 = 3.3                       # DEC 2.2; TN V33_TOL +/-3 %
R_TOL = 0.01                    # DEC s2: 1 % resistors
C4_TOL = 0.20                   # TN C4_TOL (assumption of the hand calculation)
BUTTON_R = 100.0                # TN BUTTON_R: 100 ohm of cable and contact
RTH_JA = 62.0                   # IRF4905 and IRLZ44N RthJA 62 C/W (TN PF_RTH, NF_RTH)
UV_PWM_F = 25e3                 # the code's UV PWM frequency since 2026-12-17 (UVLightController.hpp: analogWriteFreq, range 255); was 1 kHz
UV_PWM_STEPS = 255              # the code's analogWriteRange(255): duty N / 255
TJ_DESIGN = 125.0               # TN TJ_DESIGN: the 125 C junction design target (ASSUMED there)
C1_RIPPLE = 1.79                # TN C1_RIPPLE: Panasonic EEUFR1V471 listing figure, conditions not confirmed (ASSUMED there)
I_UV_MAX = 3.85                 # TN section 18: the largest UV light the board allows (F2's hold current at 50 C)
# Q2 over a real show (TN section 20, 2026-12-17). The show as the button code runs it (firmware_button/MagicMillipod, read
# 2026-12-17): introduction 52 s (UV 0), presentation 121 s (UV ramps 0.1 per second to full, holds, fades 0.1 per second from
# 80 s), exit 10 s (UV 0), Idle's blocking 1.01 s sound-board reset, then a visitor's press starts the next show at once.
SHOW_INTRO, SHOW_PRES, SHOW_EXIT, SHOW_IDLE_MIN = 52.0, 121.0, 10.0, 1.01   # TN SHOW_* (the state files' DURATIONs)
UV_RAMP_RATE, UV_FADE_AT, UV_FADE_RATE = 0.1, 80.0, 0.1                     # TN (PresentationState.hpp UV_RAMP_SPEED, UV_FADE_START, UV_FADE_SPEED)
UV_STUCK = None                 # None = the code as written; mutants.py plants 0.5 (the UV held at 50 % for the whole show)
SHOW_DT = 0.1                   # TN SHOW_DT: time step of the show integration, s
RTH_JC = 1.4                    # IRLZ44N RthJC (TN NF_RTH_JC)
Q2_CTH = (9.65e-3 * 14.22e-3 - math.pi * (4.08e-3 / 2) ** 2) * 1.14e-3 * 3.45e6   # TN Q2_CTH: the copper tab alone at the IRLZ44N
#                                 outline's smallest dimensions (PM 6e) x copper's 3.45 J/(cm3 K) (ASSUMED there): 0.49 J/K, DELIBERATELY LOW


def rail33(w, v=V33):
    w.add("VW_3V3", ["U1.3V3", "U1.GND_38"], f"DC {v:.6g}")


def pico_input(w, pin, tag, rpu=None, rpd=None, leak=0.0, e9=None, e9_i=120e-6):
    """A Pico pin set as an input. leak > 0 pushes current INTO the node (pessimistic for a LOW), < 0 sinks it."""
    if rpu:
        w.add(f"RW_PU_{tag}", [pin, "U1.3V3"], f"{rpu:.6g}")
    if rpd:
        w.add(f"RW_PD_{tag}", [pin, "0"], f"{rpd:.6g}")
    if leak > 0:
        w.add(f"IW_LK_{tag}", ["0", pin], f"DC {leak:.6g}", dc=False)
    elif leak < 0:
        w.add(f"IW_LK_{tag}", [pin, "0"], f"DC {-leak:.6g}", dc=False)
    if e9 == "const":
        w.add(f"XW_E9_{tag}", [pin, "0"], f"RP2350_E9_CONST i={e9_i:.6g}", dc=False)
    elif e9 == "curve":
        w.add(f"XW_E9_{tag}", [pin, "0"], "RP2350_E9_CURVE", dc=False)


def pico_drive(w, pin, tag, high):
    if high:
        w.add(f"RW_DRV_{tag}", [pin, "U1.3V3"], "{PICO_RH}")
    else:
        w.add(f"RW_DRV_{tag}", [pin, "0"], "{PICO_RL}")


def u4_uv_channel(w, rh=None):
    """74AHCT125 channel 4 (DEC 2.5): A = pin 12, Y = pin 11, VCC = pin 14, GND = pin 7. rh: output-high resistance
    override (the hand calculation's maximum-gate corner takes it as 0)."""
    w.add("XW_U4CH4", ["U4.12", "U4.11", "U4.14", "U4.7"], "AHCT125_CH" + (f" rh={rh:.6g}" if rh else ""), dc=[(1, 2), (1, 3)])


def regulator(w, vset=5.0):
    w.add("XW_U3", ["U3.VIN", "U3.GND", "U3.VOUT"], f"OKI78SR5 vset={vset:.6g}", dc=[(0, 1)])
    # the converter's own input bias path, so an unpowered 12 V side is not a floating node (ASSUMED 100k;
    # 0.25 mA at 25 V, far below anything checked)
    w.add("RW_U3IN", ["U3.VIN", "U3.GND"], "100k")


def main_supply(w, v, r_out=0.06, l_out=3e-6, value=None):
    """12 V adapter on J1: source, its output + cable + jack resistance and the cable's inductance
    (RESULTS.md section 16: supply and cable 0.05, jack 0.01, 3 uH: ASSUMED there and here)."""
    w.add("VW_SUP", ["~sup", "J1.2"], value or f"DC {v:.6g}")
    w.add("RW_LOOP", ["~sup", "~sup_r"], f"{r_out:.6g}")
    w.add("LW_LOOP", ["~sup_r", "J1.1"], f"{l_out:.6g}")


def thermal(nl, make, refs, t_amb, rth=RTH_JA, iters=40, extra=None):
    """Self-heating by iteration: Tj = Tamb + RthJA x P(Tj) for every MOSFET in refs.
    make(iparams) -> Sim with a current sense on each ref's D pin. Returns (sim, {ref: (P, Tj)}).
    extra: {ref: watts} added to the heat of the operating point (switching loss measured in a separate transient);
    the P returned is the operating point's own (conduction) heat, the Tj includes the extra.
    Tj above 400 C is reported as runaway (inf). If the loop has not settled to 0.05 C after iters runs but has
    stopped moving by more than 1 C (solver noise), the last result is used; otherwise it is an ERROR."""
    tj = {r: t_amb for r in refs}
    res = None
    moves = []
    for _ in range(iters):
        sim = make({r: f"temp={tj[r]:.4f}" for r in refs})
        new, pw = {}, {}
        for r in refs:
            pins = nl["parts"][r]["pins"]
            p = (sim.net(pins["D"]) - sim.net(pins["S"])) * sim.isense(r, "D")
            pw[r] = p
            new[r] = t_amb + rth * (p + (extra or {}).get(r, 0.0))
        res = {r: (pw[r], new[r]) for r in refs}
        if any(v > 400 for v in new.values()):
            return sim, {r: (pw[r], math.inf if new[r] > 400 else new[r]) for r in refs}
        moves.append(max(abs(new[r] - tj[r]) for r in refs))
        if moves[-1] < 0.05:
            return sim, res
        tj = {r: 0.5 * tj[r] + 0.5 * new[r] for r in refs}
    if max(moves[-5:]) < 1.0:
        return sim, res
    raise SimError(f"self-heating loop for {', '.join(refs)} did not settle (last moves {', '.join(f'{m:.2f}' for m in moves[-5:])} C)")


def lin(table, x):
    """Straight-line reading of a [(x, y), ...] table, extended with the end slopes."""
    pts = sorted(table)
    k = 1
    while k < len(pts) - 1 and x > pts[k][0]:
        k += 1
    (x0, y0), (x1, y1) = pts[k - 1], pts[k]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def show_counts(stuck=None):
    """TN section 20 (show_counts there): the UV duty count (int(brightness x 255), as UVLightController::SetBrightness) at the
    middle of every SHOW_DT step of one visitor's show cycle at the shortest repeat. stuck: the UV held at that brightness for the
    whole cycle (a planted fault). Returns (cycle length s as stepped, counts)."""
    b80 = min(1.0, UV_RAMP_RATE * UV_FADE_AT)
    lit_until = min(SHOW_PRES, UV_FADE_AT + b80 / UV_FADE_RATE)
    steps = int(round((SHOW_INTRO + SHOW_PRES + SHOW_EXIT + SHOW_IDLE_MIN) / SHOW_DT))
    counts = []
    for k in range(steps):
        e = (k + 0.5) * SHOW_DT - SHOW_INTRO
        if stuck is not None:
            b = stuck
        elif e < 0 or e >= lit_until:
            b = 0.0
        elif e < UV_FADE_AT:
            b = min(1.0, UV_RAMP_RATE * e)
        else:
            b = max(0.0, b80 - UV_FADE_RATE * (e - UV_FADE_AT))
        counts.append(int(min(1.0, max(0.0, b)) * UV_PWM_STEPS))
    return steps * SHOW_DT, counts


def over_shows(counts, psw, pcond, cth, t_air, max_shows=60):
    """TN section 20's heat model with the simulation's losses: one capacity cth on Q2's tab, RTH_JA - RTH_JC to the air, the
    junction RTH_JC above the tab with no capacity of its own. Heat per step: duty x pcond(Tj) (the model's full-on conduction at
    that junction temperature) + psw(Tj) while 0 < duty < 255. Back-to-back shows from a tab at t_air until the peak moves under
    0.01 C. Returns dict(peak, first, shows). Over 1000 C is a runaway (inf)."""
    rca = RTH_JA - RTH_JC
    decay = math.exp(-SHOW_DT / (rca * cth))
    tc = tj = t_air
    peaks = []
    for _ in range(max_shows):
        pk = t_air
        for n in counts:
            p = (psw(tj) if 0 < n < UV_PWM_STEPS else 0.0) + n / UV_PWM_STEPS * pcond(tj)
            t_end = t_air + rca * p
            tc = t_end + (tc - t_end) * decay
            tj = tc + RTH_JC * p
            if tj > 1000:
                return dict(peak=math.inf, first=(peaks or [math.inf])[0], shows=len(peaks) + 1)
            pk = max(pk, tj)
        peaks.append(pk)
        if len(peaks) > 1 and abs(peaks[-1] - peaks[-2]) < 0.01:
            break
    return dict(peak=max(peaks), first=peaks[0], shows=len(peaks))


# =============================================================================
# 6. Circuit 4: visitor button GP14 (J4 pin 4, R26, R27, C4, D5) and staff plug GP15 (J8, R28, D6)
# =============================================================================
P2_RPU_MIN = 32e3           # RP2350 pull-up minimum (PM 8)
P2_RPU_MAX = 86e3           # RP2350 pull-up maximum (PM 8)
RP_RPULL_MIN = 50e3         # RP2040 pull-up / pull-down minimum (PM 7)
RP_RPULL_MAX = 80e3
P2_RPD_MIN = 36e3           # RP2350 pull-down minimum (PM 8)
LIM_VIL = ("<=", 0.8, "RP2040 T646 / RP2350 T1436: VIL 0.8 V")
LIM_VIH = (">=", 2.0, "RP2040 T646 / RP2350 T1436: VIH 2.0 V")
LIM_OVER = ("<=", 0.5, "DEC s3: pin max = 3.3 V rail + 0.5 V")
LIM_RAIL_I = ("<=", 15e-3, "TN: the Pico itself draws 15 mA or more from its 3.3 V rail (ASSUMED there)")


def c4_button(R, nl):
    C = "4. Visitor button (J4.4 -> R26/R27/C4/D5 -> GP14)"
    pin = "U1.GP14"

    def level(contact, rail=V33, scale=None, d5_leak=None, **pk):
        w = World(nl)
        rail33(w, rail)
        pico_input(w, pin, "btn", **pk)
        if contact is not None:
            w.add("RW_BTN", ["J4.4", "J4.3"], f"{contact:.6g}")
        ip = {"D5": f"ileak={d5_leak:.6g}"} if d5_leak is not None else None
        return simulate(nl, "button level", w, ".op", scale=scale, iparams=ip).pin(pin)

    corner = {"R26": 1 - R_TOL, "R27": 1 + R_TOL}
    pess = dict(rpu=P2_RPU_MIN, e9="const")          # Pico 2 pessimistic model: 32k, constant 120 uA

    def dc():
        v = level(None, leak=-1e-6, d5_leak=0.0)
        R.check("4.01", C, "released, no internal pull-up, 1 uA leakage: GP14", v, "V", LIM_VIH, "2.01", DC_R, guard=["released"])
        v = level(1e-3, leak=1e-6, d5_leak=20e-6)
        R.check("4.02", C, "pressed (perfect contact), original Pico, no pull-up, 1 uA + D5 20 uA: GP14", v, "V", LIM_VIL, "2.02", DC_RD,
                guard=["perfect contact", "original"])
        v = level(BUTTON_R, rail=V33 * 1.03, scale=corner, d5_leak=20e-6, rpu=RP_RPULL_MIN, leak=1e-6)
        R.check("4.03", C, "pressed, 100 ohm, original Pico (pull-up 50k), worst corner: GP14", v, "V", LIM_VIL, "2.03", DC_RD, guard=["original", "worst corner"])
        v = level(1e-3, d5_leak=20e-6, **pess)
        R.check("4.04", C, "pressed (perfect contact), Pico 2 pessimistic (32k, E9 120 uA const, D5 20 uA): GP14", v, "V", LIM_VIL, "2.04", DC_RD,
                guard=["pessimistic", "perfect contact"])
        v = level(BUTTON_R, d5_leak=20e-6, **pess)
        R.check("4.05", C, "pressed, 100 ohm, Pico 2 pessimistic: GP14", v, "V", LIM_VIL, "2.05", DC_RD, guard=["pessimistic", "100 ohm"])
        v = level(BUTTON_R, rail=V33 * 1.03, scale=corner, d5_leak=20e-6, **pess)
        R.check("4.06", C, "pressed, 100 ohm, Pico 2 pessimistic, worst corner (3V3 +3 %, R26 -1 %, R27 +1 %): GP14", v, "V", LIM_VIL, "2.06", DC_RD,
                guard=["pessimistic", "worst corner"])
        v = level(BUTTON_R, rail=V33 * 1.03, scale=corner, d5_leak=2e-6, rpu=P2_RPU_MIN, e9="curve")
        R.check("4.07", C, "pressed, Pico 2 with the E9 CURVE (Fig. 153), D5 2 uA, worst corner: GP14 settles at", v, "V", LIM_VIL, "2.07", DC_RD,
                guard=["realistic"], note="the erratum curve cannot hold the pin in the 0.8-2.0 V band")

    def press_release():
        # press: contact closes at 1 ms; the hand line's corner: C4 +20 %, R27 +1 %, rail +3 %, pessimistic Pico 2
        w = World(nl)
        rail33(w, V33 * 1.03)
        pico_input(w, pin, "btn", **pess)
        w.add("VW_CTL", ["~ctl", "0"], "PWL(0 0 1m 0 1.0001m 1)")
        w.add("SW_BTN", ["J4.4", "J4.3", "~ctl", "0"], "SW_BTN", dc=False)
        s = simulate(nl, "button press", w, ".tran 2u 4m 0 2u", tstop=4e-3, scale={"C4": 1 + C4_TOL, "R27": 1 + R_TOL},
                     iparams={"D5": "ileak=20u"})
        tc = cross(s.t(), s.pin(pin), 0.8, 1e-3, rising=False)
        R.check("4.08", C, "press: contact closing to GP14 below 0.8 V (C4 +20 %, pessimistic Pico 2)", None if tc is None else tc - 1e-3, "s",
                ("<=", 40e-3, "TN: firmware debounce 40 ms"), "2.15", TRAN_RC, guard=["contact closing"])
        # release: contact opens at 1 ms after a long press; hand corner: rail -3 %, R26/R27 +1 %, C4 +20 %, plain input
        w = World(nl)
        rail33(w, V33 * 0.97)
        pico_input(w, pin, "btn", leak=-1e-6)
        w.add("VW_CTL", ["~ctl", "0"], "PWL(0 1 1m 1 1.0001m 0)")
        w.add("SW_BTN", ["J4.4", "J4.3", "~ctl", "0"], "SW_BTN", dc=False)
        s = simulate(nl, "button release", w, ".tran 5u 8m 0 5u", tstop=8e-3,
                     scale={"C4": 1 + C4_TOL, "R26": 1 + R_TOL, "R27": 1 + R_TOL}, iparams={"D5": "ileak=2u"})
        tc = cross(s.t(), s.pin(pin), 2.0, 1e-3, rising=True)
        R.check("4.09", C, "release: contact opening to GP14 above 2.0 V (C4 +20 %, rail -3 %)", None if tc is None else tc - 1e-3, "s",
                ("<=", 40e-3, "TN: firmware debounce 40 ms"), "2.16", TRAN_RC, guard=["contact opening"])

    def miswire():
        # wrong voltage on J4 pin 4 with the Pico powered; the hand calculation's corner: rail -3 %, R26 and R27 -1 %
        for cid, vext, hid in (("4.10", 5.2, "2.18"), ("4.12", V12 * (1 + SUP_TOL), "2.21")):
            w = World(nl)
            rail33(w, V33 * 0.97)
            pico_input(w, pin, "btn", leak=-1e-6)
            w.add("VW_FAULT", ["J4.4", "J4.3"], f"DC {vext:.6g}")
            s = simulate(nl, f"J4 pin 4 at {vext} V", w, ".op", scale={"R26": 1 - R_TOL, "R27": 1 - R_TOL}, sense=[("D5", "A")])
            over = s.pin(pin) - s.pin("U1.3V3")
            i_rail = s.i("VW_3V3")
            lab = f"{vext:.3g} V on J4 pin 4"
            R.check(cid, C, f"{lab}: GP14 above the 3.3 V rail", over, "V", LIM_OVER, hid, ("upper", 0.02, 0.75), guard=["above the 3.3 V rail"],
                    note="hand line = BAT85 maximum drop at the next table row: an upper bound")
            R.check(f"4.{int(cid[2:]) + 1:02d}", C, f"{lab}: current pushed into the 3.3 V rail", i_rail, "A", LIM_RAIL_I,
                    "2.19" if hid == "2.18" else "2.22", ("upper", 0.02, 0.70), guard=["current pushed into the 3.3 V rail"],
                    note="hand line ignores the diode drop: an upper bound")
            if hid == "2.21":
                R.check("4.14", C, f"{lab}: D5 current", s.isense("D5", "A"), "A", ("<=", 0.2, "BAT85 IF 200 mA"), "2.24",
                        ("upper", 0.02, 0.70), guard=["D5 current"])

    runs = []
    runs += guarded(R, "4.dc", C, dc)
    runs += guarded(R, "4.tran", C, press_release)
    runs += guarded(R, "4.fault", C, miswire)

    C8 = "4b. Staff plug (J8.1 -> R28/D6 -> GP15)"
    pin8 = "U1.GP15"

    def level8(contact, rail=V33, scale=None, d6_leak=None, **pk):
        w = World(nl)
        rail33(w, rail)
        pico_input(w, pin8, "stf", **pk)
        if contact is not None:
            w.add("RW_BTN", ["J8.1", "J8.2"], f"{contact:.6g}")
        ip = {"D6": f"ileak={d6_leak:.6g}"} if d6_leak is not None else None
        return simulate(nl, "staff level", w, ".op", scale=scale, iparams=ip).pin(pin8)

    def staff():
        v = level8(None, rail=V33 * 0.97, d6_leak=0.0, rpu=P2_RPU_MAX, leak=-1e-6)
        R.check("4.20", C8, "open, weakest pull-up (Pico 2, 86k), 1 uA, rail -3 %: GP15", v, "V", LIM_VIH, "14.01", DC_R, guard=["open"])
        v = level8(BUTTON_R, rail=V33 * 1.03, scale={"R28": 1 + R_TOL}, d6_leak=20e-6, rpu=RP_RPULL_MIN, leak=1e-6)
        R.check("4.21", C8, "J8 pressed, original Pico (50k, 1 uA + D6 20 uA), R28 +1 %, 100 ohm: GP15", v, "V", LIM_VIL, "14.02", DC_RD,
                guard=["original Pico"])
        v = level8(BUTTON_R, rail=V33 * 1.03, scale={"R28": 1 + R_TOL}, d6_leak=20e-6, rpu=P2_RPU_MIN, e9="const")
        R.check("4.22", C8, "J8 pressed, Pico 2 pessimistic (32k, 120 uA + D6 20 uA), R28 +1 %, 100 ohm: GP15", v, "V", LIM_VIL, "14.03", DC_RD,
                guard=["pessimistic"])
        for cid, vext, h1, h2 in (("4.23", 5.2, "14.08", "14.09"), ("4.25", V12 * (1 + SUP_TOL), "14.11", "14.12")):
            w = World(nl)
            rail33(w, V33 * 0.97)
            pico_input(w, pin8, "stf", leak=-1e-6)
            w.add("VW_FAULT", ["J8.1", "J8.2"], f"DC {vext:.6g}")
            s = simulate(nl, f"J8 pin 1 at {vext} V", w, ".op", scale={"R28": 1 - R_TOL})
            lab = f"{vext:.3g} V on J8 pin 1"
            R.check(cid, C8, f"{lab}: GP15 above the 3.3 V rail", s.pin(pin8) - s.pin("U1.3V3"), "V", LIM_OVER, h1, ("upper", 0.02, 0.75),
                    guard=["above the 3.3 V rail"])
            R.check(f"4.{int(cid[2:]) + 1:02d}", C8, f"{lab}: current pushed into the 3.3 V rail", s.i("VW_3V3"), "A", LIM_RAIL_I, h2,
                    ("upper", 0.02, 0.70), guard=["current pushed into the 3.3 V rail"])

    runs += guarded(R, "4b", C8, staff)
    R.floating("4.99", C, runs)


# =============================================================================
# 7. Circuit 5: one sound-trigger line T0 (GP4 -> R1 10k to +3V3, R19 1k -> sound board T0)
# =============================================================================
def c5_trigger(R, nl):
    C = "5. Sound trigger T0 (GP4, R1 10k pull-up, R19 1k series, sound board 100k pull-up)"
    pin, sfx = "U1.GP4", "U2.T0"
    LIM_SFX_HI = (">=", 2.31, "VS1000 3.12: VIH 0.7 x IOVDD 3.3 V (sound chip's own threshold)")

    def line(state, vio=3.3, rpd=None):
        w = World(nl)
        rail33(w)
        # sound board input: 100k pull-up to its own I/O rail (PM 2; TN SFX_RPU), CMOS input otherwise
        w.add("VW_SFXIO", ["~sfxio", "U2.GND_1"], f"DC {vio:.6g}")
        w.add("RW_SFXPU", [sfx, "~sfxio"], "100k")
        if state in ("low", "high"):
            pico_drive(w, pin, "t0", state == "high")
        elif state == "reset":
            pico_input(w, pin, "t0", rpd=rpd)
        elif state != "float":
            raise SimError(state)
        return simulate(nl, f"trigger {state}", w, ".op")

    def dc():
        s = line("low")
        R.check("5.01", C, "Pico drives LOW: sound-board pin (its pull-up on 3.3 V)", s.pin(sfx), "V",
                ("<=", 0.8, "RP2040 T646 VIL (task); VS1000 0.3 x IOVDD stricter at 1.8 V: 0.54 V"), "1.01", DC_R,
                guard=["drives LOW", "pull-up 3.3"])
        R.check("5.02", C, "Pico drives LOW: current the Pico pin sinks", s.pin(pin) / 125.0, "A",
                ("<=", 4e-3, "RP2040 T635 default drive 4 mA"), "1.02", DC_R, guard=["sinks", "pull-up 3.3"])
        s = line("high")
        R.check("5.03", C, "Pico drives HIGH: sound-board pin", s.pin(sfx), "V", LIM_SFX_HI, "1.03", DC_R, guard=["drives HIGH", "pull-up 3.3"])
        for cid, rpd, hid, g in (("5.04", RP_RPULL_MIN, "1.05", "50k"), ("5.05", RP_RPULL_MAX, "1.07", "80k"), ("5.06", P2_RPD_MIN, "1.32", "36k")):
            s = line("reset", rpd=rpd)
            R.check(cid, C, f"Pico in reset, pull-down {rpd / 1e3:.0f}k: sound-board pin", s.pin(sfx), "V", LIM_SFX_HI, hid, DC_R,
                    guard=["reset", g])
        s = line("float")
        R.check("5.07", C, "Pico pin floating (plain input, no pull): sound-board pin", s.pin(sfx), "V", LIM_SFX_HI, "1.09", DC_R,
                guard=["plain input", "pull-up 3.3"])
        s = line("low", vio=5.0)
        R.check("5.08", C, "Pico drives LOW, sound-board pull-up on 5 V (pessimistic bracket): sound-board pin", s.pin(sfx), "V",
                ("<=", 0.8, "RP2040 T646 VIL"), "1.12", DC_R, guard=["drives LOW", "pull-up 5"])
        s = line("high", vio=5.0)
        R.check("5.09", C, "Pico drives HIGH, sound-board pull-up on 5 V: sound-board pin", s.pin(sfx), "V", LIM_SFX_HI, "1.14", DC_R,
                guard=["drives HIGH", "pull-up 5"])
        s = line("float", vio=5.0)
        R.check("5.10", C, "Pico pin floating, sound-board pull-up on 5 V: Pico pin", s.pin(pin), "V",
                ("<=", 3.63, "RP2040 T643 IOVDD max (stricter than rail + 0.5 V)"), "1.21", DC_R, guard=["plain input", "Pico pin [pull-up 5"])

    runs = guarded(R, "5.dc", C, dc)
    R.floating("5.99", C, runs)


# =============================================================================
# 8. Circuit 3: USB only (12 V off, Pico on USB, firmware asks for UV). B.5: the UV light can have no supply here at all
# =============================================================================
def c3_usb_only(R, nl):
    C = "3. USB only: dead +5V rail held by R29 against D3 leakage; Q2 gate"
    LIM_GATE = ("<=", 1.0, "IRLZ44N VGS(th) minimum 1.0 V")

    def run(ileak, uv_cmd):
        w = World(nl)
        rail33(w)
        w.add("VW_VSYS", ["U1.VSYS", "U1.GND_38"], "DC 5.05")       # TN / RESULTS 12.25: USB 5.25 V less the Pico's own diode
        pico_drive(w, "U1.GP17", "uv", uv_cmd)
        u4_uv_channel(w)
        regulator(w)                                                    # unpowered: open (12 V off)
        w.add("RW_LIGHT", ["J7.1", "J7.2"], "4")                       # a 3 A light plugged into UV OUT, with nothing to feed it (B.5)
        return simulate(nl, f"USB only, D3 leak {ileak}", w, ".op", scale={"R29": 1 + R_TOL},
                        iparams={"D3": f"ileak={ileak:.6g}"}, sense=[("Q2", "D")])

    def dc():
        s = run(1e-3, False)
        R.check("3.01", C, "nothing commanded, D3 leakage 1 mA (datasheet max): +5V rail (LED1 must stay dark)", s.net("+5V"), "V",
                ("<=", 1.7, "LED1 knee 1.7 V (ASSUMED in TN)"), "12.08", DC_RD, guard=["nothing commanded"])
        for cid, ileak, h_rail, h_gate, lab in (("3.02", 40e-6, "12.10", "12.11", "typical 40 uA, 25 C"),
                                                 ("3.04", 0.6e-3, "12.12", "12.13", "typical 0.6 mA, 75 C"),
                                                 ("3.06", 1e-3, "12.14", "12.15", "datasheet max 1 mA, 25 C")):
            s = run(ileak, True)
            R.check(cid, C, f"UV commanded, D3 leakage {lab}: dead +5V rail", s.net("+5V"), "V",
                    ("<=", 0.5, "DEC s10: the rail stays under 0.5 V"), h_rail, DC_RD, guard=["dead +5V rail with UV commanded"])
            R.check(f"3.{int(cid[2:]) + 1:02d}", C, f"UV commanded, D3 leakage {lab}: Q2 gate", s.net("UV_GATE"), "V", LIM_GATE, h_gate, DC_RD,
                    guard=["Q2 gate if firmware commands UV ON"], note="hand: U4 output = its supply; sim: U4 output through its 87.5 ohm")
            # 3.08 (current through the UV light from a separate UV supply) is retired in B.5: with 12 V off nothing can feed UV OUT

    runs = guarded(R, "3.dc", C, dc)
    R.floating("3.99", C, runs)


# =============================================================================
# 8b. Circuit 1: 12 V input (J1 -> F1 -> Q1 IRF4905 with D1/R23 -> +12V), reversed input, plug-in inrush
# =============================================================================
LIM_Q1_VGS_MAX = ("<=", 20.0, "IRF4905 VGS abs max 20 V")


def c1_input(R, nl):
    C = "1. 12 V input: F1, Q1 reverse guard (D1, R23), C1/C5, regulator U3 into C2"

    def world(vin, load_a=None, load_r=None, value=None, r_out=0.06):
        w = World(nl)
        main_supply(w, vin, r_out=r_out, value=value)
        regulator(w)
        if load_a:
            # amplifier load on the 12 V rail: a set current while the rail is up (tanh: it can never push power back)
            a, b = w.n("J2.1"), w.n("J2.2")
            w.add("BW_LOAD", ["J2.1", "J2.2"], f"I={load_a:.6g}*tanh(V({a},{b})/0.5)", dc=False)
        if load_r:
            w.add("RW_LOAD", ["J2.1", "J2.2"], f"{load_r:.6g}")
        return w

    def fed(s, load_a, title):
        # energy check: Q1 must carry the load plus the little the regulator draws, nothing stranger
        i = s.isense("Q1", "D")
        if not (-1e-3 <= i <= load_a + 0.1):
            raise SimError(f"{title}: Q1 carries {i:.4g} A for a {load_a} A load: a non-physical operating point "
                           f"(or Q1 wired backwards)")
        return s

    ON12 = {"+12V": 11.9, "VIN_FUSED": 11.95, "Q1_GATE": 0.3}

    def vgs_on(s):                                   # PMOS: gate below source turns it on
        return s.net("+12V") - s.net("Q1_GATE")

    def forward():
        s = fed(simulate(nl, "12.0 V, 0.5 A", world(12.0, load_a=0.5), ".op", sense=[("Q1", "D")], nodeset=ON12), 0.5, "12.0 V, 0.5 A")
        R.check("1.01", C, "12.0 V in, 0.5 A load: +12V rail (drop through F1 typical 0.035 ohm and Q1 = "
                f"{(12.0 - s.net('+12V')) * 1e3:.1f} mV)", s.net("+12V"), "V", (">=", 7.0, "OKI-78SR minimum input 7 V"),
                note="no hand line at 0.5 A")
        sim, res = thermal(nl, lambda ip: fed(simulate(nl, "12.0 V, 3 A", world(12.0, load_a=3.0), ".op", iparams=ip, sense=[("Q1", "D")],
                                                       nodeset=ON12), 3.0, "12.0 V, 3 A"), ["Q1"], 25.0)
        drop_q1 = sim.net("VIN_FUSED") - sim.net("+12V")
        R.check("1.02", C, f"12.0 V in, 3 A: drop across Q1, self-heated in 25 C air (total VIN_RAW to +12V "
                f"{(sim.net('VIN_RAW') - sim.net('+12V')) * 1e3:.0f} mV)", drop_q1, "V", None, "4.13", ("upper", 0.05, 0.6),
                guard=["voltage drop across Q1 at 3 A"], note="hand uses the 10 V-gate 0.020 ohm row; the gate here gets about 11.6 V")
        R.check("1.03", C, "12.0 V in, 3 A: Q1 junction temperature, 25 C air", res["Q1"][1], "C", ("<=", 175.0, "IRF4905 TJ max"), "4.15",
                ("upper", 0.02, 0.68), guard=["junction temperature at 3 A, free air"])
        sim, res = thermal(nl, lambda ip: fed(simulate(nl, "11.4 V, 3 A, F1 R1max", world(11.4, load_a=3.0, r_out=1e-3), ".op",
                                                       iparams=dict(ip, F1="r=0.08"), sense=[("Q1", "D")], nodeset=ON12), 3.0,
                                              "11.4 V, 3 A"), ["Q1"], 25.0)
        R.check("1.04", C, "11.4 V at J1 (-5 %; no cable resistance, as the hand), 3 A, F1 at its 0.08 ohm R1max: +12V rail at the "
                "regulator", sim.net("+12V"), "V",
                (">=", 7.0, "OKI-78SR minimum input 7 V"), "13.05", DC_RD, guard=["after the fuse and Q1 at 3 A"])
        s = simulate(nl, "12.6 V, 0.5 A", world(12.6, load_a=0.5), ".op")
        R.check("1.05", C, "12.6 V in: Q1 gate drive (source minus gate)", vgs_on(s), "V", (">=", 4.0, "IRF4905 VGS(th) max 4 V: Q1 ON"),
                "4.01", ("bracket", 11.0, 12.6 * 1.001), guard=["+12 V in: gate-source voltage"],
                note="bracket: 11.0 V (RESULTS 4.03, zener at its 11.4 V minimum less the knee) to 12.6 V (4.01, zener not conducting)")
        s = simulate(nl, "25.2 V, 0.5 A", world(25.2, load_a=0.5), ".op")
        R.check("1.06", C, "25.2 V in (24 V +5 %): Q1 gate-source voltage, clamped by D1", vgs_on(s), "V", LIM_Q1_VGS_MAX, "4.07",
                ("bracket", 11.0, 12.7 * 1.001), guard=["+24 V in: gate-source voltage"], note="hand 12.7 V = zener at its 12.7 V maximum: upper end")
        guard_parts(s, "Q1_GATE", "+12V", "R23", "D1", "1.06")

    def guard_parts(s, gate, src, rref, dref, after):
        # 25.2 V in: current and heat in the gate zener and its resistor. Hand: zener at its 11.4 V minimum and the
        # resistor at -1 %, so its current and resistor power are upper bounds; the model's zener sits near 11.9 V
        rr = parse_resistor(nl["parts"][rref]["value"])
        i_r = s.net(gate) / rr
        vz = s.net(src) - s.net(gate)
        base = "4" if dref == "D1" else "5"
        cid = int(after.split(".")[1])
        R.check(f"{after.split('.')[0]}.{cid + 0:02d}a", C, f"25.2 V in: {dref} current (through {rref})", i_r, "A", None, f"{base}.10",
                ("upper", 0.02, 0.8), guard=["+24 V in", "current"])
        R.check(f"{after.split('.')[0]}.{cid + 0:02d}b", C, f"25.2 V in: {dref} power", i_r * vz, "W", ("<=", 0.5, "BZX55 Ptot 0.5 W"),
                f"{base}.11", ("two", 0.10, 0.0), guard=["+24 V in", "power"], note="hand: 11.4 V zener with the largest current")
        R.check(f"{after.split('.')[0]}.{cid + 0:02d}c", C, f"25.2 V in: {rref} power", i_r ** 2 * rr, "W",
                ("<=", 0.25, "DEC s2: 0.25 W resistors"), f"{base}.12", ("upper", 0.02, 0.55), guard=["+24 V in", "R2"],
                note="hand takes the zener at 9.1 V (lowest it may conduct): (25.2 - 9.1)^2 / 9.9k; at the zener's 12.7 V maximum "
                     "the power is 0.60x of that, hence the 0.55x floor")

    def reverse():
        for v, base in ((-12.6, "1.07"), (-25.2, "1.10")):
            s = simulate(nl, f"reversed {v} V", world(v, load_r=24.0), ".op")
            n = int(base[2:])
            if v == -12.6:
                R.check(base, C, "reversed 12 V (-12.6 V): Q1 gate drive toward ON", vgs_on(s), "V",
                        ("<=", 2.0, "IRF4905 VGS(th) min 2 V: Q1 OFF"), "4.17", ("two", 0.0, 0.1), guard=["-12 V in (reversed): gate drive"])
                R.check(f"1.{n + 1:02d}", C, "reversed 12 V: current into the board (24 ohm load on J2)", abs(s.i("VW_SUP")), "A",
                        ("<=", 1e-3, "ASSUMED 'near zero': a conducting Q1 would pass about 0.5 A"), "4.23", ("upper", 0.02, 0.0),
                        guard=["leakage through the blocking FET"], note="hand = IRF4905 IDSS 25 uA, an upper bound")
                R.check(f"1.{n + 2:02d}", C, "reversed 12 V: +12V rail (C1, C5 polarised; U3 has no reverse protection)", s.net("+12V"), "V",
                        (">=", -0.5, "ASSUMED: no part downstream may see more than 0.5 V reversed"),
                        hand_value=(0.0, "RESULTS.md section 4 note: the rail stays at 0 V"), cmp=("two", 0.0, 0.1))
            else:
                R.check(base, C, "reversed 24 V (-25.2 V): voltage Q1 blocks", s.net("+12V") - s.net("VIN_FUSED"), "V",
                        ("<=", 55.0, "IRF4905 V(BR)DSS 55 V"), "4.22", ("two", 0.01, 0.0), guard=["-24 V in (reversed): drain-source"])
                R.check(f"1.{n + 1:02d}", C, "reversed 24 V: current into the board", abs(s.i("VW_SUP")), "A",
                        ("<=", 1e-3, "ASSUMED 'near zero'"), "4.23", ("upper", 0.02, 0.0), guard=["leakage through the blocking FET"])

    def inrush():
        for v, cid in ((12.6, "1.12"), (25.2, "1.17")):
            w = World(nl)
            main_supply(w, v, value=f"PWL(0 0 10u 0 11u {v:.6g})")
            regulator(w)
            # amplifier board on J2: its own input capacitance (ASSUMED 1000 uF +20 %, 0.07 ohm) behind a 0.02 ohm jumper (ASSUMED)
            w.add("RW_AMPJ", ["J2.1", "~ampa"], "0.02")
            w.add("CW_AMP", ["~ampa", "~ampb"], "1.2m", dc=False)
            w.add("RW_AMPESR", ["~ampb", "J2.2"], "0.07")
            s = simulate(nl, f"inrush {v} V", w, ".tran 0.1u 3m 0 0.5u", tstop=3e-3, iparams={"F1": "r=0.02"},
                         scale={"C1": 1 + 0.2, "C5": 1 + 0.2}, sense=[("Q1", "D")], save=".save all @mq1[idio]")
            t = s.t()
            i_in = [-x for x in s.i("VW_SUP")]
            k = max(range(len(t)), key=lambda j: i_in[j])
            ipk, tpk = i_in[k], t[k]
            tdown = cross(t, i_in, ipk / math.e, tpk, rising=False)
            if v == 12.6:
                R.check(cid, C, f"12 V switched on (12.6 V step, 0.15 ohm loop, 3 uH): peak current (at {fmt(tpk - 10e-6, 's')})", ipk, "A",
                        ("<=", 260.0, "IRF4905 IDM / ISM 260 A"), "16.03", TRAN, guard=["12 V plug-in: peak current"],
                        note="loop as the hand calc: 0.06 ohm outside + F1 0.020 + C1 ESR 0.07; the amp's 1200 uF has its own 0.09 ohm")
                R.check("1.13", C, "12 V switched on: time for the current to fall from its peak to peak/e", None if tdown is None else tdown - tpk,
                        "s", None, "16.02", TRAN, guard=["time constant"])
                vds = [a - b for a, b in zip(s.net("VIN_FUSED"), s.net("+12V"))]
                p = [a * b for a, b in zip(vds, s.isense("Q1", "D"))]
                R.check("1.14", C, "12 V switched on: energy left in Q1 by the pulse", integrate(t, p), "J",
                        ("<=", 0.930, "IRF4905 EAS 930 mJ (yardstick, as the hand calc)"), "16.07", ("upper", 0.05, 0.0),
                        guard=["energy left in Q1"], note="hand assumes the body diode carries all of it at 1.6 V: an upper bound")
                R.check("1.15", C, "12 V switched on: peak current against the fuse's 40 A tripped-fault figure (information, as the hand calc)",
                        ipk, "A", None, "16.04", ("info",), guard=["fuse's 40 A"])
                idio = s.vec.get("@mq1[idio]")
                if idio:
                    ich = [a - b for a, b in zip(s.isense("Q1", "D"), idio)]
                    tch = next((t[j] for j in range(len(t)) if t[j] > 10e-6 and abs(ich[j]) > abs(idio[j]) and abs(ich[j]) > 1.0), None)
                    R.check("1.16", C, "12 V switched on: time until Q1's channel carries more than its body diode", None if tch is None else tch - 10e-6,
                            "s", None, "16.18", ("info",), guard=["gate time constant"])
            else:
                R.check(cid, C, "24 V switched on (25.2 V step): peak current", ipk, "A", ("<=", 260.0, "IRF4905 IDM / ISM 260 A"), "16.08", TRAN,
                        guard=["24 V plug-in: peak current"])
                R.check("1.18", C, "24 V switched on: highest +12V rail voltage (ringing)", max(s.net("+12V")), "V",
                        ("<=", 30.0, "TPA3116 abs max 30 V"), "16.15", ("two", 0.05, 0.0), guard=["highest voltage on the 12 V rail"])

    runs = []
    runs += guarded(R, "1.fwd", C, forward)
    runs += guarded(R, "1.rev", C, reverse)
    runs += guarded(R, "1.inrush", C, inrush)
    R.floating("1.99", C, runs)


# =============================================================================
# 8c. Circuit 2: UV switch (GP17 -> U4 ch 4 -> R13 100 ohm -> Q2 IRLZ44N, R18 10k) and the UV branch guard Q3.
#     B.5: the UV branch is fed from the 12 V input J1 through F2 and Q3, and the light plugs into UV OUT (J7 pins 1 and 2)
# =============================================================================
def c2_uv(R, nl):
    C = "2. UV switch: GP17 -> U4 -> R13 -> Q2 (R18), D4; UV branch guard Q3 (D2, R24) and F2 on the 12 V input; UV OUT J7"
    LIM_TJ = ("<=", 175.0, "IRLZ44N TJ max 175 C")

    def world(vset=5.0, gp17="high", vin=12.0, light_r=None, light_i=None, light_l=None, u4=True, force_gate=None,
              u4_rh=None, supply=None, stiff=False):
        w = World(nl)
        rail33(w)
        # B.5: one adapter on J1 feeds the board and, through F2 and Q3, the UV light. stiff: an ideal 12 V (only Q2's own edges show)
        main_supply(w, vin, value=supply, **({"r_out": 1e-4, "l_out": 1e-9} if stiff else {}))
        regulator(w, vset)
        if u4:
            u4_uv_channel(w, u4_rh)
        if gp17 in ("high", "low"):
            pico_drive(w, "U1.GP17", "uv", gp17 == "high")
        elif gp17 is not None:
            w.add("VW_GP", ["~gp", "0"], gp17)
            w.add("RW_GP", ["~gp", "U1.GP17"], "{PICO_RH}")
        if force_gate is not None:
            w.add("VW_GATE", ["Q2.G", "0"], f"DC {force_gate:.6g}")
        if light_i is not None:
            # a light drawing a set current; tanh keeps it a load (no current without voltage), so ngspice
            # cannot find the non-physical solution a bare current source allows (seen: P at 42 V, -421 A)
            a, b = w.n("J7.1"), w.n("J7.2")
            w.add("BW_LIGHT", ["J7.1", "J7.2"], f"I={light_i:.6g}*tanh(V({a},{b})/0.5)", dc=False)
        elif light_l:
            w.add("RW_LIGHT", ["J7.1", "~lt"], f"{light_r:.6g}")
            w.add("LW_LIGHT", ["~lt", "J7.2"], f"{light_l:.6g}")
        else:
            w.add("RW_LIGHT", ["J7.1", "J7.2"], f"{light_r:.6g}")
        return w

    def gate():
        for cid, vset, hid, lim, rh in (("2.01", 4.8, "6.01", (">=", 4.0, "IRLZ44N: lowest VGS with a guaranteed RDS(on) (4 V row)"), None),
                                        ("2.02", 5.0, "6.02", (">=", 4.0, "IRLZ44N 4 V row"), None),
                                        ("2.03", 5.2, "6.03", ("<=", 16.0, "IRLZ44N VGS abs max 16 V"), 1e-3)):
            s = simulate(nl, f"UV on, rail {vset}", world(vset=vset, light_r=4.0, u4_rh=rh), ".op")
            R.check(cid, C, f"GP17 HIGH, +5V rail {vset} V: Q2 gate" + (" (U4 output resistance 0, the hand's highest-gate corner)" if rh else ""),
                    s.net("UV_GATE"), "V", lim, hid, DC_RD, guard=["gate voltage when ON"])

    def switching():
        drv = "PWL(0 0 2u 0 2.002u 3.3 42u 3.3 42.002u 0)"
        s = simulate(nl, "UV switching 5 A resistive", world(vset=4.8, gp17=drv, light_r=2.4), ".tran 2n 80u 0 5n", tstop=80e-6,
                     sense=[("Q2", "D")])
        t, vd, idr = s.t(), s.net("UV_LIGHT_N"), s.isense("Q2", "D")
        voff = vd[0]
        a, b = cross(t, vd, 0.9 * voff, 2e-6, False), cross(t, vd, 0.1 * voff, 2e-6, False)
        c, d = cross(t, vd, 0.1 * voff, 42e-6, True), cross(t, vd, 0.9 * voff, 42e-6, True)
        ok = None not in (a, b, c, d)
        R.check("2.04", C, f"turn-on: drain falls 90 % -> 10 % (12 V, 5 A resistive, rail 4.8 V); gate ends at "
                f"{s.net('UV_GATE')[int(len(t) * 0.45)]:.2f} V", (b - a) if ok else None, "s", None, "6.14", ("upper", 0.30, 0.20),
                guard=["switching time, turn-on"], note="hand uses the MAXIMUM Qgd at a 44 V swing; here the swing is 12 V: expect 0.2-0.6 x")
        R.check("2.05", C, "GP17 edge to Q2 fully on (drain below 10 %)", (b - 2e-6) if ok else None, "s",
                ("<=", 2e-6, "ASSUMED: 5 % of the 25 kHz PWM period (the code since 2026-12-17); was 10 us, 1 % of 1 kHz"),
                note="the limit was re-based for 25 kHz with this figure already known; 2.31 to 2.36 show what the edges do to the fade")
        R.check("2.06", C, "turn-off: drain rises 10 % -> 90 %", (d - c) if ok else None, "s", None,
                hand_value=(1.747e-6, "RESULTS.md 6.14 note: turn-off 1.747 us"), cmp=("upper", 0.30, 0.20))
        if ok:
            pw = [x * y for x, y in zip(vd, idr)]
            e_on = integrate(t, pw, cross(t, vd, 0.98 * voff, 2e-6, False), cross(t, vd, 0.02 * voff, 2e-6, False))
            e_off = integrate(t, pw, cross(t, vd, 0.02 * voff, 42e-6, True), cross(t, vd, 0.98 * voff, 42e-6, True))
            R.check("2.07", C, f"switching loss at 25 kHz, 5 A, 12 V (E_on {fmt(e_on, 'J')} + E_off {fmt(e_off, 'J')}) x 25 kHz",
                    (e_on + e_off) * UV_PWM_F, "W", None, "19.04", ("upper", 0.05, 0.05), guard=["switching loss at 25 kHz, 5 A, 12 V"],
                    note=f"hand = half V x I x t per edge with the maximum gate charge: an upper bound. At the old 1 kHz: {fmt((e_on + e_off) * 1e3, 'W')}")
        # turn-off with 5 uH of light wiring (TN / RESULTS 7.07 ASSUMED 5 uH): D4 must clamp the drain
        s = simulate(nl, "UV turn-off with 5 uH", world(vset=4.8, gp17=drv, light_r=2.4, light_l=5e-6), ".tran 2n 80u 0 5n",
                     tstop=80e-6)
        t, vd = s.t(), s.net("UV_LIGHT_N")
        pk = max(v for tt, v in zip(t, vd) if tt > 42e-6)
        R.check("2.08", C, "turn-off with 5 uH of light wiring: highest Q2 drain voltage (D4 clamps it to the supply)", pk, "V",
                ("<=", 13.0, "D4's job (DEC 2.6): the drain stays within 1 V of the 12 V supply; IRLZ44N 55 V absolute"))

    def lit(s, i_light, title):
        # Sanity check on a UV-light operating point: Q2 can carry at most the light's current, and never backwards.
        # ngspice once reported a 'converged' point that breaks this (UV_LIGHT_P at 42 V, -418 A through Q2 and
        # 421 A forward through a reverse-biased D4); the starting guess UV_ON avoids it, and this turns any repeat
        # into an ERROR instead of a number. (Less than the light's current is physical: Q2 not fully on.)
        i = s.isense("Q2", "D")
        if not (-1e-3 <= i <= 1.01 * i_light + 1e-3):
            raise SimError(f"{title}: Q2 carries {i:.4g} A of a {i_light} A light: a non-physical operating point "
                           f"(or Q2 wired backwards)")
        return s

    UV_ON = {"UV_LIGHT_P": 11.8, "UV_LIGHT_N": 0.1}      # starting guess: Q3 and Q2 on

    def heat():
        def mk(i_light, ta, force=None):
            t = f"Q2 heat {i_light} A {ta} C"
            return lambda ip: lit(simulate(nl, t, world(vset=4.8, light_i=i_light, u4=force is None,
                                                        gp17="high" if force is None else None, force_gate=force),
                                           ".op", iparams=ip, sense=[("Q2", "D")], temp=ta, nodeset=UV_ON), i_light, t)
        for (cp, ct), i_l, ta, hp, ht in ((("2.09", "2.10"), 3.0, 50.0, "17.17", "17.18"), (("2.11", "2.12"), 5.0, 50.0, "17.23", "17.24")):
            _, res = thermal(nl, mk(i_l, ta), ["Q2"], ta)
            p, tj = res["Q2"]
            R.check(cp, C, f"{i_l:g} A UV light, 50 C air, rail 4.8 V: Q2 dissipation (self-heated, no heatsink)", p, "W", None, hp,
                    ("upper", 0.05, 0.5), guard=[f"{i_l:g} A: heat in Q2"],
                    note="hand uses the 4 V-row RDS(on) for a 4.7 V gate: an upper bound; the model meets the 4 V and 5 V rows")
            R.check(ct, C, f"{i_l:g} A UV light, 50 C air: Q2 junction temperature", tj, "C", LIM_TJ, ht, ("upper", 0.02, 0.3),
                    guard=[f"{i_l:g} A: Q2 junction temperature"])
        _, res = thermal(nl, mk(5.0, 40.0), ["Q2"], 40.0)
        R.check("2.13", C, "5 A UV light, inside the case at 40 C: Q2 junction temperature", res["Q2"][1], "C", LIM_TJ, "6.09",
                ("upper", 0.02, 0.3), guard=["junction temperature at 5 A, 100 % duty, inside the case"])
        _, res = thermal(nl, mk(5.0, 50.0, force=4.0), ["Q2"], 50.0)
        R.check("2.14", C, "hand method replayed: gate held at 4.0 V, 5 A, 50 C: Q2 dissipation", res["Q2"][0], "W", None, "17.23",
                ("two", 0.15, 0.0), guard=["5 A: heat in Q2"], note="same assumption as the hand calc (4 V row); the 4 V row is specified at 21 A")

    def q3():
        s = simulate(nl, "UV 12.6 V", world(vin=12.6, light_r=4.0), ".op")
        R.check("2.15", C, "12.6 V on the 12 V input: Q3 gate drive (source minus gate)", s.net("UV_LIGHT_P") - s.net("Q3_GATE"), "V",
                (">=", 4.0, "IRF4905 VGS(th) max 4 V: Q3 ON"), "5.01", ("bracket", 11.0, 12.6 * 1.001), guard=["+12 V in: gate-source"])
        s = simulate(nl, "UV 25.2 V", world(vin=25.2, light_r=8.0), ".op")
        R.check("2.15a", C, "25.2 V on the 12 V input (24 V +5 %): Q3 gate-source voltage, clamped by D2", s.net("UV_LIGHT_P") - s.net("Q3_GATE"), "V",
                ("<=", 20.0, "IRF4905 VGS abs max 20 V"), "5.07", ("bracket", 11.0, 12.7 * 1.001), guard=["+24 V in: gate-source voltage"])
        rr = parse_resistor(nl["parts"]["R24"]["value"])
        i_r = s.net("Q3_GATE") / rr
        vz = s.net("UV_LIGHT_P") - s.net("Q3_GATE")
        R.check("2.15b", C, "25.2 V input: D2 current (through R24)", i_r, "A", None, "5.10", ("upper", 0.02, 0.8),
                guard=["+24 V in", "D2 current"])
        R.check("2.15c", C, "25.2 V input: D2 power", i_r * vz, "W", ("<=", 0.5, "BZX55 Ptot 0.5 W"), "5.11", ("two", 0.10, 0.0),
                guard=["+24 V in", "D2 power"], note="hand: 11.4 V zener with the largest current")
        R.check("2.15d", C, "25.2 V input: R24 power", i_r ** 2 * rr, "W", ("<=", 0.25, "DEC s2: 0.25 W resistors"), "5.12",
                ("upper", 0.02, 0.55), guard=["+24 V in", "R24 power"],
                note="hand takes the zener at 9.1 V; at its 12.7 V maximum the power is 0.60x of that, hence the 0.55x floor")
        sim, res = thermal(nl, lambda ip: lit(simulate(nl, "UV 5 A Q3", world(vin=12.0, light_i=5.0), ".op", iparams=ip,
                                                       sense=[("Q3", "D"), ("Q2", "D")], nodeset=UV_ON), 5.0, "UV 5 A Q3"),
                           ["Q3", "Q2"], 25.0)
        R.check("2.16", C, "5 A UV light, 25 C air: drop across Q3 (self-heated)", sim.net("UV_PSU_P") - sim.net("UV_LIGHT_P"), "V", None, "5.13",
                ("upper", 0.05, 0.6), guard=["voltage drop across Q3 at 5 A"], note="hand uses the 10 V-gate row")
        s = simulate(nl, "12 V input reversed, light on UV OUT", world(vin=-12.6, light_r=4.0), ".op")
        R.check("2.17", C, "adapter reversed into 12V IN (-12.6 V), light on UV OUT, UV commanded on: current from the adapter",
                abs(s.i("VW_SUP")), "A",
                ("<=", 1e-3, "ASSUMED 'near zero'; without Q3 it would be a short through Q2's body diode and D4"), "5.23",
                ("upper", 0.02, 0.0), guard=["leakage through the blocking FET"])
        R.check("2.18", C, "12 V input reversed: Q3 gate drive toward ON", s.net("UV_LIGHT_P") - s.net("Q3_GATE"), "V",
                ("<=", 2.0, "IRF4905 VGS(th) min 2 V: Q3 OFF"), "5.17", ("two", 0.0, 0.1), guard=["-12 V in (reversed): gate drive"])
        R.check("2.19", C, "12 V input reversed: UV_LIGHT_P (the light on UV OUT does not see the reversal)", s.net("UV_LIGHT_P"), "V",
                (">=", -0.5, "ASSUMED: 0.5 V reversed at most"), hand_value=(0.0, "RESULTS.md section 5 note: the rail stays at 0 V"),
                cmp=("two", 0.0, 0.1))

    def hotplug():
        # extra: U4 out of its socket (or unpowered and high impedance), 24 V adapter plugged into 12V IN, rising in 1 ms
        # (B.5: the plug-in edge reaches the UV branch through F2 and Q3's body diode before anything else is up)
        w = world(gp17=None, u4=False, supply="PWL(0 0 10u 0 1.01m 24)", light_r=4.8)
        s = simulate(nl, "12 V input hot-plug, U4 absent", w, ".tran 1u 3m 0 2u", tstop=3e-3)
        R.check("2.20", C, "U4 out of its socket, 24 V rising in 1 ms on the 12 V input: highest Q2 gate voltage", max(s.net("UV_GATE")), "V",
                ("<=", 1.0, "IRLZ44N VGS(th) min 1.0 V"), "13.22", ("info",), guard=["24 V rising in 1 ms"],
                note="hand line is information and uses Crss at 25 V; at low drain voltage Cgd is far larger")

    def idle():
        # Pico not driving GP17 (an input with 1 uA leakage pushing the node up), board powered: UV must stay off
        w = world(gp17=None, light_r=4.0)
        pico_input(w, "U1.GP17", "uv", leak=1e-6)
        s = simulate(nl, "GP17 not driven", w, ".op", scale={"R17": 1 + R_TOL})
        R.check("2.21", C, "GP17 not driven (Pico input, 1 uA leakage), board powered: level-shifter input UV_3V3", s.net("UV_3V3"), "V",
                ("<=", 0.8, "AHCT125 VIL 0.8 V"), "12.33", DC_RD, guard=["level-shifter inputs (R14-R17"])
        R.check("2.22", C, "GP17 not driven: Q2 gate", s.net("UV_GATE"), "V", ("<=", 1.0, "IRLZ44N VGS(th) min 1.0 V"), "12.34",
                ("upper", 0.02, 0.0), guard=["Q2 gate"], note="hand = AHCT125 VOL bound 0.1 V")

    def outputs():
        # B.5: the UV light plugs into UV OUT, a DC jack: centre = UV_LIGHT_P (behind F2 and Q3), sleeve = UV_LIGHT_N (Q2's drain)
        s = lit(simulate(nl, "5 A light, F1 share", world(vset=5.0, light_i=5.0), ".op", sense=[("Q1", "D"), ("Q2", "D")], nodeset=UV_ON),
                5.0, "5 A light, F1 share")
        R.check("2.23", C, "5 A light on UV OUT, 12 V input: current through F1 and Q1 (B.5: the UV current branches off ahead of them)",
                abs(s.isense("Q1", "D")), "A", ("<=", 0.5, "DEC 12 (B.5): none of the light's 5 A through F1 / Q1; 0.5 A ASSUMED as the line"),
                note=f"the UV branch carries {fmt(abs(s.isense('Q2', 'D')), 'A')}; Q1 carries only the regulator's input here")
        s = simulate(nl, "UV commanded off", world(gp17="low", light_r=4.0), ".op")
        rl = 4.0
        R.check("2.24", C, "GP17 LOW (UV off), 12 V input, 4 ohm light on UV OUT: current through the light (off must mean dark)",
                abs(s.pin("J7.1") - s.pin("J7.2")) / rl, "A", ("<=", 1e-3, "ASSUMED: far too little to light a UV lamp"), "12.30",
                ("upper", 0.02, 0.0), guard=["current through the UV light"], note="hand = IRLZ44N IDSS 25 uA, an upper bound")
        s = simulate(nl, "UV commanded on, polarity", world(gp17="high", light_r=4.0), ".op")
        R.check("2.25", C, "GP17 HIGH (UV on), 12 V input, 4 ohm light: voltage at UV OUT, centre minus sleeve (centre positive)",
                s.pin("J7.1") - s.pin("J7.2"), "V", (">=", 11.0, "DEC 2.6 (B.5): UV OUT is centre positive like 12V IN; 11 V ASSUMED as "
                                                              "'the light gets the 12 V less the drops'"))

    def sw_energy(i_light, q2_temp, t_air=50.0):
        """E_on + E_off on the model for one PWM period: a resistive light set to draw i_light, rail 4.8 V, Q2 at q2_temp."""
        r = 3.0
        for _ in range(3):
            s = simulate(nl, f"UV {i_light} A on", world(vset=4.8, light_r=r), ".op", sense=[("Q2", "D")], temp=t_air,
                         iparams={"Q2": f"temp={q2_temp:.4f}"})
            r *= s.isense("Q2", "D") / i_light
        drv = "PWL(0 0 2u 0 2.002u 3.3 42u 3.3 42.002u 0)"
        s = simulate(nl, f"UV switching {i_light} A", world(vset=4.8, gp17=drv, light_r=r), ".tran 2n 80u 0 5n", tstop=80e-6,
                     sense=[("Q2", "D")], temp=t_air, iparams={"Q2": f"temp={q2_temp:.4f}"})
        t, vd, idr = s.t(), s.net("UV_LIGHT_N"), s.isense("Q2", "D")
        # edges from 2 % to 98 % of the swing between off and fully on (a hot Q2's on-voltage can pass 2 % of 12 V)
        voff, von = vd[0], vd[max(k for k, x in enumerate(t) if x <= 41.9e-6)]
        lo, hi = von + 0.02 * (voff - von), voff - 0.02 * (voff - von)
        edges = (cross(t, vd, hi, 2e-6, False), cross(t, vd, lo, 2e-6, False), cross(t, vd, lo, 42e-6, True), cross(t, vd, hi, 42e-6, True))
        if None in edges:
            raise SimError(f"UV switching {i_light} A, Q2 at {q2_temp:.0f} C: an edge never crossed ({edges})")
        pw = [x * y for x, y in zip(vd, idr)]
        return integrate(t, pw, edges[0], edges[1]), integrate(t, pw, edges[2], edges[3])

    def pwm25():
        # 2026-12-17: the code runs the UV PWM at 25 kHz (above hearing, UV_AUDIO_NOISE.md). Q2's heat = the operating point's
        # conduction (self-heated, PWM just under 100 %, the most conduction) + the switching energy measured on the model x 25 kHz,
        # with the switching measured again at the junction temperature found (one refinement).
        t_air = 50.0

        def mk(i_light):
            t = f"Q2 heat {i_light} A {t_air} C, 25 kHz"
            return lambda ip: lit(simulate(nl, t, world(vset=4.8, light_i=i_light), ".op", iparams=ip, sense=[("Q2", "D")], temp=t_air,
                                           nodeset=UV_ON), i_light, t)
        for (ce, ct), i_l, lim, hp, hguard in ((("2.26", "2.27"), I_UV_MAX, ("<=", TJ_DESIGN, "ASSUMED: 125 C junction design target (TN TJ_DESIGN)"),
                                                "19.06", "Q2 junction, 3.85 A, PWM at 25 kHz"),
                                               ((None, "2.28"), 5.0, LIM_TJ, "19.07", "Q2 junction, 5 A, PWM at 25 kHz")):
            e1 = sum(sw_energy(i_l, t_air))
            _, res = thermal(nl, mk(i_l), ["Q2"], t_air, extra={"Q2": e1 * UV_PWM_F})
            tj1 = res["Q2"][1]
            e_on, e_off = sw_energy(i_l, min(tj1, 175.0))
            e = e_on + e_off
            _, res = thermal(nl, mk(i_l), ["Q2"], t_air, extra={"Q2": e * UV_PWM_F})
            p, tj = res["Q2"]
            _, res1k = thermal(nl, mk(i_l), ["Q2"], t_air, extra={"Q2": e * 1e3})
            R.notes.setdefault("pwm25", {})[i_l] = dict(psw=e * UV_PWM_F, pcond=p, tj=tj, tj1k=res1k["Q2"][1])
            if ce:
                R.check(ce, C, f"switching loss at 25 kHz, {i_l:g} A, 12 V, resistive light (E_on {fmt(e_on, 'J')} + E_off {fmt(e_off, 'J')}, "
                        f"Q2 at {tj1:.0f} C) x 25 kHz", e * UV_PWM_F, "W", None, "19.03", ("upper", 0.05, 0.05),
                        guard=["switching loss at 25 kHz, 3.85 A, 12 V"],
                        note="hand = section 6's bound. Q2's budget at 3.85 A and 50 C air before 125 C is 318 mW of switching (hand 19.08)")
            R.check(ct, C, f"{i_l:g} A UV light, PWM 25 kHz just under 100 %, 50 C air, rail 4.8 V, no heatsink: Q2 junction temperature "
                    f"(conduction {fmt(p, 'W')} self-heated + switching {fmt(e * UV_PWM_F, 'W')})", tj, "C", lim, hp, ("info",), guard=[hguard],
                    note=f"{res1k['Q2'][1]:.1f} C at the old 1 kHz. Hand line = section 6's switching bound, information (TN section 19)"
                         + ("; over the 125 C target: a light over about 4.5 A wants a heatsink on Q2 (TN section 18)" if i_l >= 5 else ""))

    def ripple():
        # C1 and C5 ripple current at 25 kHz: the largest UV light (3.85 A, a set-current load: the worst for ripple), 50 % duty
        # (the most ripple), the amplifier on J2 idle (its own 1000 uF +20 %, 0.07 ohm, behind a 0.02 ohm jumper, all ASSUMED as
        # in circuit 1; 0.24 A idle), the adapter's 0.06 ohm and 3 uH. Measured over the last 10 periods of 2 ms (settled by then).
        per = 1 / UV_PWM_F
        w = world(vset=5.0, gp17=f"PULSE(0 3.3 {per / 2:.6g} 10n 10n {per / 2:.6g} {per:.6g})", light_i=I_UV_MAX)
        w.add("RW_AMPJ", ["J2.1", "~ampa"], "0.02")
        w.add("CW_AMP", ["~ampa", "~ampb"], "1.2m", dc=False)
        w.add("RW_AMPESR", ["~ampb", "J2.2"], "0.07")
        aa, jj = w.n("~ampa"), w.n("J2.2")
        w.add("BW_AMPI", ["~ampa", "J2.2"], f"I=0.24*tanh(V({aa},{jj})/0.5)", dc=False)
        tstop = 2e-3
        s = simulate(nl, "UV ripple 25 kHz", w, ".tran 50n 2m 0 50n", tstop=tstop, sense=[("C1", "-"), ("C5", "-")], nodeset=UV_ON)
        t = s.t()
        t0w = tstop - 10 * per

        def ac_rms(y):
            m = integrate(t, y, t0w, tstop) / (tstop - t0w)
            return math.sqrt(integrate(t, [(v - m) ** 2 for v in y], t0w, tstop) / (tstop - t0w))
        R.check("2.29", C, f"C1 ripple current, 25 kHz, {I_UV_MAX:g} A light at 50 % duty, amplifier plugged in and idle", ac_rms(s.isense("C1", "-")),
                "A", ("<=", C1_RIPPLE, "ASSUMED: Panasonic EEUFR1V471 listing 1.79 A, conditions not confirmed (TN C1_RIPPLE)"), "19.13",
                ("two", 0.10, 0.0), guard=["C1 ripple current, the simulation's case"],
                note="Panasonic FR only: the Nichicon UVR the order list allowed until 2026-12-17 (now removed) is listed at 650 mA (hand 19.27); with the amplifier "
                     "unplugged the hand gives 1.69 to 1.80 A (19.15, 19.16)")
        R.info("2.30", C, f"C5 ripple current, the same case (22 uF, 0.5 ohm ASSUMED; part not chosen, no rating)", ac_rms(s.isense("C5", "-")), "A",
               note="hand: 19.19")

    def steps():
        # What 25 kHz does to the fade: one duty step is 1/(255 x 25 kHz) = 157 ns, shorter than Q2's edges (2.04 to 2.06). Each step
        # is held for one 40 us period and the light's charge in that period is compared with the full-on current. A resistive
        # light drawing 3.85 A from a stiff 12 V, rail 4.8 V (the slowest gate). Duty N means GP17 high for N/255 of the period,
        # as the code sets it (wrap 254: N = 0 is always low, N = 255 always high).
        per, step_t = 1 / UV_PWM_F, 1 / (UV_PWM_STEPS * UV_PWM_F)
        r = 3.0
        for _ in range(3):
            s = simulate(nl, "UV steps on", world(vset=4.8, light_r=r, stiff=True), ".op", sense=[("Q2", "D")])
            r *= s.isense("Q2", "D") / I_UV_MAX
        s = simulate(nl, "UV steps on", world(vset=4.8, light_r=r, stiff=True), ".op")
        i_on = (s.pin("J7.1") - s.pin("J7.2")) / r
        got = {}
        for seq in (list(range(0, 13)) + [128], list(range(244, 256))):
            t0, pts = 2e-6, ["0 0"]
            for k, n in enumerate(seq):
                a = t0 + k * per
                if n:
                    hi = a + per if n >= UV_PWM_STEPS else a + n * step_t
                    pts += [f"{a:.12g} 0", f"{a + 2e-9:.12g} 3.3", f"{hi:.12g} 3.3", f"{hi + 2e-9:.12g} 0"]
            clean, last = [], -1.0
            for q in pts:
                x, y = q.split()
                x = max(float(x), last + 1e-12)
                clean.append(f"{x:.12g} {y}")
                last = x
            tstop = t0 + len(seq) * per + 2e-6
            s = simulate(nl, f"UV fade steps {seq[0]}-{seq[-1]}", world(vset=4.8, gp17="PWL(" + " ".join(clean) + ")", light_r=r, stiff=True),
                         f".tran 10n {tstop:.6g} 0 10n", tstop=tstop)
            t = s.t()
            il = [(a - b) / r for a, b in zip(s.pin("J7.1"), s.pin("J7.2"))]
            for k, n in enumerate(seq):
                got[n] = integrate(t, il, t0 + k * per, t0 + (k + 1) * per) / (i_on * per) * UV_PWM_STEPS
        ns = sorted(got)
        falls = sum(1 for a, b in zip(ns, ns[1:]) if got[b] < got[a] - 1e-3)
        jump = max(got[b] - got[a] for a, b in zip(ns, ns[1:]) if b == a + 1)
        off = got[128] - 128
        bad = lambda rng: [n for n in rng if abs(got[n] - n - off) > 0.5]
        low, top = bad(range(1, 13)), bad(range(244, 255))
        R.notes["steps"] = dict(low=low, top=top)
        R.check("2.31", C, "UV fade at 25 kHz, duty 0 to 12, 128 and 244 to 255: steps where the light FALLS as the duty rises", float(falls), "",
                ("<=", 0.0, "ASSUMED: a fade must never step backwards (limit chosen with the result known)"),
                note="light per step, in 1/255 of full: " + ", ".join(f"{n}: {got[n]:.2f}" for n in ns))
        R.check("2.32", C, "duty 0: light delivered (in 1/255 of full)", got[0], "", ("<=", 0.01, "ASSUMED: the fade starts from fully off"))
        R.info("2.33", C, "mid-range offset at duty 128 (light delivered minus duty, in 1/255 of full; turn-off is slower than turn-on)", off, "")
        R.info("2.34", C, "bottom of the fade, duty 1 to 12: steps more than half a step off the straight line through duty 128", float(len(low)), "",
               note=f"duty {', '.join(map(str, low)) or 'none'}; duty 1 gives {got[1]:.2f}, 2 gives {got[2]:.2f}, 3 gives {got[3]:.2f} "
                    f"(the light starts at duty 2 instead of 1); from duty 10 on it is within half a step")
        R.info("2.35", C, "top of the fade, duty 244 to 254: steps more than half a step off that line", float(len(top)), "",
               note=f"duty {', '.join(map(str, top)) or 'none'}; duty 252 already gives {got[252] / UV_PWM_STEPS * 100:.1f} % of full")
        R.info("2.36", C, "largest jump in light between neighbouring duty steps (in 1/255 of full)", jump, "",
               note=f"{jump / UV_PWM_STEPS * 100:.2f} % of full in one step of the 10 s fade (one step about every 39 ms)")

    def show():
        # TN section 20: Q2 over back-to-back shows at the shortest repeat with the code's UV profile (2026-12-17). ngspice
        # cannot run 184 s shows at 25 kHz, and thermal() is a steady-state loop, so the model supplies Q2's heat instead:
        # the full-on conduction (the operating point's own V_DS x I_D, as thermal() takes it) at six fixed Q2 temperatures, and
        # the switching energy per period (sw_energy, as 2.26) at 50 C and 150 C; the tab's heat is then stepped in Python with
        # the hand calculation's one-capacity model, read between those points along straight lines. (a) puts the hand's
        # switching bound (19.03, read at run time) in place of the model's switching, as TN 20.05 does.
        t_air = 50.0
        pins = nl["parts"]["Q2"]["pins"]
        pc = []
        for tq in (50.0, 75.0, 100.0, 125.0, 150.0, 175.0):
            title = f"Q2 conduction {I_UV_MAX} A, Q2 at {tq:g} C"
            s = lit(simulate(nl, title, world(vset=4.8, light_i=I_UV_MAX), ".op", iparams={"Q2": f"temp={tq:.4f}"},
                             sense=[("Q2", "D")], temp=t_air, nodeset=UV_ON), I_UV_MAX, title)
            pc.append((tq, (s.net(pins["D"]) - s.net(pins["S"])) * s.isense("Q2", "D")))
        esw = [(tq, sum(sw_energy(I_UV_MAX, tq, t_air)) * UV_PWM_F) for tq in (50.0, 150.0)]
        h = R.hand.get("19.03")
        if h is None or "switching loss at 25 khz, 3.85 a" not in h["quantity"].lower():
            raise SimError("hand line 19.03 (switching loss at 25 kHz, 3.85 A) not found in tests/numbers/RESULTS.md")
        psw_hand = h["value"]
        _, counts = show_counts(UV_STUCK)
        cond = lambda tj: lin(pc, tj)
        res = {}
        for key, sw in (("a", lambda tj: psw_hand), ("b", lambda tj: lin(esw, tj))):
            for c in (Q2_CTH, Q2_CTH / 2):
                res[key, c] = over_shows(counts, sw, cond, c, t_air)
        R.notes["show"] = dict(pc=pc, esw=esw, res=res)
        common = (f"model conduction at full on {fmt(lin(pc, 100.0), 'W')} at 100 C ({fmt(pc[0][1], 'W')} at 50 C, {fmt(pc[-1][1], 'W')} at 175 C); "
                  f"capacity {Q2_CTH:.3f} J/K (TN 20.03, deliberately low)")
        ra, rb = res["a", Q2_CTH], res["b", Q2_CTH]
        R.check("2.37", C, f"{I_UV_MAX:g} A UV light, back-to-back shows at the shortest repeat, 50 C air, no heatsink: Q2 peak junction, "
                f"(a) the hand's switching bound {fmt(psw_hand, 'W')} (19.03) + the model's conduction", ra["peak"], "C", LIM_TJ, "20.05",
                ("upper", 0.02, 0.8), guard=["(a) Q2 peak junction over back-to-back shows"],
                note=f"{common}; first show {fmt(ra['first'], 'C')}, settled after {ra['shows']} shows. Hand = the 4 V-row conduction: an upper bound")
        R.info("2.38", C, "(a) the same with half the thermal capacity", res["a", Q2_CTH / 2]["peak"], "C", LIM_TJ,
               note="hand: 20.06")
        R.check("2.39", C, f"{I_UV_MAX:g} A UV light, back-to-back shows: Q2 peak junction, (b) the model's switching "
                f"({fmt(esw[0][1], 'W')} at 50 C, {fmt(esw[1][1], 'W')} at 150 C) + the model's conduction", rb["peak"], "C",
                ("<=", TJ_DESIGN, "ASSUMED: 125 C junction design target (TN TJ_DESIGN)"), "20.07", ("upper", 0.02, 0.8),
                guard=["(b) Q2 peak junction over back-to-back shows"],
                note=f"{common}; first show {fmt(rb['first'], 'C')}, settled after {rb['shows']} shows. Hand = 4 V-row conduction + 2.26's switching")
        R.info("2.40", C, "(b) the same with half the thermal capacity", res["b", Q2_CTH / 2]["peak"], "C",
               ("<=", TJ_DESIGN, "ASSUMED: 125 C junction design target"), note="hand: 20.08")

    runs = []
    runs += guarded(R, "2.out", C, outputs)
    runs += guarded(R, "2.idle", C, idle)
    runs += guarded(R, "2.gate", C, gate)
    runs += guarded(R, "2.sw", C, switching)
    runs += guarded(R, "2.heat", C, heat)
    runs += guarded(R, "2.q3", C, q3)
    runs += guarded(R, "2.hot", C, hotplug)
    runs += guarded(R, "2.pwm", C, pwm25)
    runs += guarded(R, "2.rip", C, ripple)
    runs += guarded(R, "2.steps", C, steps)
    runs += guarded(R, "2.show", C, show)
    R.floating("2.99", C, runs)


# =============================================================================
# 8e. Circuit 6 (B.5): a plug in the wrong socket. One 12 V adapter; 12V IN (J1) and UV OUT (J7) are DC jacks with the same body
# (J7, Wurth 694108301002, has a 2.5 mm pin, so the adapter's 2.1 mm plug cannot enter it; cases a, b and e stay as what-ifs)
# =============================================================================
ADP_V = 12.0                  # TASK (B.5): the 12 V adapter
ADP_ILIM = (5.5, 7.5)         # ASSUMED: a "5 A" adapter's own current limit, 110 % to 150 % of its rating (no adapter datasheet read)
T_AIR = 50.0                  # TN T_HOT: air inside the case, the condition section 17 of the hand calculation uses
Q2_VSD_HI = 1.3               # ASSUMED (IRLZ44N VSD max 1.3 V at 25 A, from memory; the project files have no IRLZ44N VSD):
                              # a flat 1.3 V body-diode drop, the pessimistic end of the bracket (at 2 to 7 A the real drop is lower)
SB560_RTH, SB560_TJ, SB560_IF, SB560_IFSM = 25.0, 150.0, 5.0, 220.0   # TN SB560_RTH, SB560_TJ, SB560_IF, SB560_IFSM
JACK_I = 5.0                  # TN JACK_I: Wurth 694106301002, 5 A (J1); J7's 694108301002 (2.5 mm pin) has the same 5 A
F2_HOLD_50, F2_TRIP_50 = 3.85, 7.70   # TN F2_IHOLD[50], F2_ITRIP[50] (MF-R500 placeholder)
LIM_TJ_MOS = ("<=", 175.0, "IRF4905 / IRLZ44N TJ max 175 C")


def adapter(w, plus, minus, v=ADP_V, ilim=None, r_out=0.06):
    """A 12 V adapter with its + on pin `plus` and its - on pin `minus` (swap them for a centre-negative adapter).
    r_out: adapter, cable and jack, as main_supply (ASSUMED there). ilim: the adapter's own current limit, a soft limit that
    acts like r_out well below it (ASSUMED); None = no limit, standing for a much bigger adapter."""
    w.add("VW_ADP", ["~adp", minus], f"DC {v:.6g}")
    if ilim:
        a, b = w.n("~adp"), w.n(plus)
        w.add("BW_ADP", ["~adp", plus], f"I={ilim:.6g}*tanh(V({a},{b})/{ilim * r_out:.6g})")
    else:
        w.add("RW_ADP", ["~adp", plus], f"{r_out:.6g}")


def c6_misplug(R, nl):
    C = "6. A plug in the wrong socket (B.5: 12V IN and UV OUT are DC jacks with the same body; UV OUT has a 2.5 mm pin): cases a to e"
    V = R.notes.setdefault("misplug", {})
    BD = R.notes.setdefault("misplug_body_diode", {})      # case -> largest current Q2's body diode carried (UV off)
    seq = {}

    def nid(case):
        """Row ids numbered within each case (6.a01, 6.b01, ...), so a case that cannot run does not shift the others."""
        seq[case] = seq.get(case, 0) + 1
        return f"6.{case}{seq[case]:02d}"

    def hand_amps(hid, words):
        h = R.hand.get(hid)
        if h is None or not all(x.lower() in h["quantity"].lower() for x in words):
            raise SimError(f"hand line {hid} missing from tests/numbers/RESULTS.md or no longer reads '{' / '.join(words)}'")
        return h["value"]

    def info(q, v, unit, limit=None, note="", over=None):
        row = R.info(nid(q[1]), C, q, v, unit, limit, note)
        if over is not None and row["lim_ok"] is False:
            over.append(f"{q[4:]} {fmt(v, unit)} (limit {fmt(limit[1], unit)})")
        return row

    def verdict(case, title, over, ok_text, bad_text):
        harmless = not over
        txt = ("HARMLESS. " + ok_text) if harmless else ("NOT HARMLESS. " + bad_text + " Over the limit: " + "; ".join(over) + ".")
        V[case] = (harmless, txt)
        R.info(f"6.{case}", C, f"({case}) {title}: VERDICT {'HARMLESS' if harmless else 'NOT HARMLESS'}", None, "", note=txt)

    def board(w, load_a, gp17):
        """The board running: regulator, U4's UV channel, the Pico's 3.3 V and GP17 (only when the board has power), and
        board + amplifier as one current on J2 (the hand's total; the netlist's own +5V parts add a few mA: pessimistic)."""
        regulator(w)
        u4_uv_channel(w)
        if gp17 is not None:
            rail33(w)
            pico_drive(w, "U1.GP17", "uv", gp17)
        if load_a:
            a, b = w.n("J2.1"), w.n("J2.2")
            w.add("BW_LOAD", ["J2.1", "J2.2"], f"I={load_a:.6g}*tanh(V({a},{b})/0.5)", dc=False)

    def rails(s, w, minus, tag):
        """Sanity check on a mis-plug operating point: one adapter and passive parts (the regulator only takes from its input),
        so no node may sit outside the adapter's two terminals. ngspice has reported such a 'converged' point (a fault
        injection run: +12V at 60 V from a 12 V adapter); it is an ERROR, never a number."""
        hi, lo = s.w("adp"), s._get(w.n(minus))
        top, bot = max(hi, lo), min(hi, lo)
        bad = [k for k, v in s.vec.items() if k.startswith(("n_", "w_", "s_", "nc_", "c_")) and "#" not in k and "." not in k
               and not (bot - 0.05 <= v[0] <= top + 0.05)]
        if bad:
            raise SimError(f"{tag}: non-physical operating point, outside the adapter's terminals: {', '.join(bad[:6])}")
        return s

    def adp_i(s):
        return -s.i("VW_ADP")

    def run_back(tag, load_a, gp17, lamp_r=None, ilim=ADP_ILIM[1]):
        """Adapter in UV OUT (centre + on J7.1, sleeve - on J7.2), 12V IN empty or holding the UV light (lamp_r)."""
        guess = {"UV_LIGHT_N": -0.05 if gp17 else -0.7, "UV_LIGHT_P": 11.2, "UV_PSU_P": 11.2, "VIN_RAW": 11.1, "VIN_FUSED": 11.1,
                 "+12V": 11.0}

        def make(ip):
            w = World(nl)
            adapter(w, "J7.1", "J7.2", ilim=ilim)
            board(w, load_a, gp17)
            if lamp_r:
                w.add("RW_LAMP", ["J1.1", "J1.2"], f"{lamp_r:.6g}")
            s = simulate(nl, f"mis-plug {tag}", w, ".op", iparams=ip, sense=[("Q2", "D"), ("Q3", "D"), ("F2", "1")], temp=T_AIR,
                         nodeset=guess)
            ia = adp_i(s)
            for ref in ("Q2", "Q3"):
                if abs(s.isense(ref, "D")) > 1.02 * abs(ia) + 0.01:
                    raise SimError(f"{tag}: {ref} carries {s.isense(ref, 'D'):.4g} A of the adapter's {ia:.4g} A: a non-physical point")
            return rails(s, w, "J7.2", tag)
        return thermal(nl, make, ["Q2", "Q3"], T_AIR)

    def q3_vgs(s):
        return abs(s.net("UV_LIGHT_P") - s.net("Q3_GATE"))

    def case_a():
        idle = hand_amps("9.02", ["waiting for a visitor"])
        full = hand_amps("9.16", ["4 ohm speaker: sustained full power"])
        over, vgs = [], 0.0
        runs = (("board idle (amplifier idle, hand 9.02), UV off", idle, False), ("board idle, UV on (PWM 100 %)", idle, True),
                ("amplifier at sustained full power into 4 ohm (hand 9.16), UV off", full, False),
                ("amplifier at full power into 4 ohm, UV on (PWM 100 %)", full, True))
        figs = {}
        for k, (lab, load, gp) in enumerate(runs):
            s, res = run_back(f"a{k}", load, gp)
            vgs = max(vgs, q3_vgs(s))
            if k == 0:
                info("(a) adapter in UV OUT, 12V IN empty, board idle: +12V rail (the board powers up backwards through Q3, F2, F1 and Q1)",
                     s.net("+12V"), "V", note="the board and the amplifier run normally; the light cannot be plugged in, so the mistake may go unnoticed")
                info("(a) the same: 12V IN's centre pin (VIN_RAW) is live", s.net("VIN_RAW"), "V", note="J1 and J1B are an output now")
            i2 = abs(s.isense("Q2", "D"))
            info(f"(a) {lab}: current from the adapter, back through Q3, F2, F1, Q1 and out through Q2", adp_i(s), "A",
                 ("<=", JACK_I, "J7 jack 5 A (TN JACK_I)"), over=over)
            p2, tj2 = res["Q2"]
            info(f"(a) {lab}: Q2 heat ({'channel, reverse' if gp else 'body diode'}), self-heated model, 50 C air", p2, "W")
            info(f"(a) {lab}: Q2 junction temperature, model, 50 C air, no heatsink", tj2, "C", LIM_TJ_MOS, over=over)
            tj_hi = None
            if not gp:
                BD["a"] = max(BD.get("a", 0.0), i2)
                tj_hi = T_AIR + RTH_JA * i2 * Q2_VSD_HI
                info(f"(a) {lab}: Q2 junction temperature, body diode at a flat {Q2_VSD_HI} V (pessimistic end)", tj_hi, "C", LIM_TJ_MOS,
                     note=f"{fmt(i2, 'A')} x {Q2_VSD_HI} V = {fmt(i2 * Q2_VSD_HI, 'W')}; RthJA 62 C/W", over=over)
            info(f"(a) {lab}: Q3 heat (channel on, carrying it backwards), self-heated model, 50 C air", res["Q3"][0], "W")
            info(f"(a) {lab}: Q3 junction temperature, 50 C air", res["Q3"][1], "C", LIM_TJ_MOS, over=over)
            figs[k] = dict(ia=adp_i(s), tj=tj2, tj_hi=tj_hi, v12=s.net("+12V"))
        R.check(nid("a"), C, "(a) Q3 gate-source voltage, largest of the four runs (D2 must clamp it)", vgs, "V", ("<=", 20.0, "IRF4905 VGS abs max 20 V"))
        verdict("a", "12 V adapter in UV OUT, 12V IN empty, no light", over,
                f"The board powers up backwards (+12V rail {fmt(figs[0]['v12'], 'V')}) through Q3 (on: its gate sits at board ground) and "
                f"Q2's body diode, and works; at full power Q2 reaches {fmt(figs[2]['tj'], 'C')} (model) and {fmt(figs[2]['tj_hi'], 'C')} "
                f"(pessimistic), inside 175 C.",
                f"The board powers up backwards (+12V rail {fmt(figs[0]['v12'], 'V')}) through Q3 (on: its gate sits at board ground, 0.7 V "
                f"above the adapter's minus) and returns through Q2, and it works normally, so the mistake may go unnoticed. Idle "
                f"({fmt(figs[0]['ia'], 'A')}) and with the UV on (Q2's channel carries it) everything stays cool. With the UV off and the "
                f"amplifier at full power Q2's body diode carries {fmt(figs[2]['ia'], 'A')}: {fmt(figs[2]['tj'], 'C')} by the model, "
                f"{fmt(figs[2]['tj_hi'], 'C')} at the pessimistic end of the bracket (flat 1.3 V), against 175 C; it crosses 175 C if the body "
                f"diode drops more than {(175.0 - T_AIR) / RTH_JA / figs[2]['ia']:.2f} V at that current. So: not shown safe.")

    def case_b():
        idle = hand_amps("9.02", ["waiting for a visitor"])
        full = hand_amps("9.16", ["4 ohm speaker: sustained full power"])
        over = []
        runs = (("3 A light (4 ohm) in 12V IN, board idle, UV off", idle, False, 4.0),
                ("3 A light in 12V IN, amplifier at full power, UV off", full, False, 4.0),
                ("3 A light in 12V IN, amplifier at full power, UV on (PWM 100 %)", full, True, 4.0),
                ("5 A light (2.4 ohm) in 12V IN, amplifier at full power, UV off", full, False, 2.4))
        figs = {}
        for k, (lab, load, gp, rl) in enumerate(runs):
            s, res = run_back(f"b{k}", load, gp, lamp_r=rl)
            ia, i2 = adp_i(s), abs(s.isense("Q2", "D"))
            v_l = s.pin("J1.1") - s.pin("J1.2")
            info(f"(b) {lab}: the light is on whatever the code does, at", v_l, "V", note=f"{fmt(v_l / rl, 'A')} through it, backwards out of 12V IN")
            info(f"(b) {lab}: current from the adapter (through J7)", ia, "A", ("<=", JACK_I, "J7 jack 5 A (TN JACK_I)"), over=over)
            info(f"(b) {lab}: current through F2 (backwards) against its hold current at 50 C", abs(s.isense("F2", "1")), "A",
                 ("<=", F2_HOLD_50, "MF-R500 hold 3.85 A at 50 C (TN; between hold and 7.7 A trip it may or may not open)"))
            p2, tj2 = res["Q2"]
            info(f"(b) {lab}: Q2 heat ({'channel, reverse' if gp else 'body diode'}), self-heated model, 50 C air", p2, "W")
            info(f"(b) {lab}: Q2 junction temperature, model, 50 C air, no heatsink", tj2, "C", LIM_TJ_MOS, over=over)
            tj_hi = None
            if not gp:
                BD["b"] = max(BD.get("b", 0.0), i2)
                tj_hi = T_AIR + RTH_JA * i2 * Q2_VSD_HI
                info(f"(b) {lab}: Q2 junction temperature, body diode at a flat {Q2_VSD_HI} V (pessimistic end)", tj_hi, "C", LIM_TJ_MOS,
                     over=over)
            info(f"(b) {lab}: Q3 heat (channel on, carrying it backwards), self-heated model, 50 C air", res["Q3"][0], "W")
            info(f"(b) {lab}: Q3 junction temperature, 50 C air", res["Q3"][1], "C", LIM_TJ_MOS, over=over)
            figs[k] = dict(ia=ia, tj=tj2, tj_hi=tj_hi, vl=v_l, f2=abs(s.isense("F2", "1")))
        verdict("b", "12 V adapter in UV OUT and the UV light in 12V IN", over,
                "The light comes on at once and stays on; the board runs backwards as in (a); nothing passes its limit.",
                f"The light comes on at once ({fmt(figs[0]['vl'], 'V')}) and stays on whatever the code does; its current joins the board's, "
                f"backwards through Q3 and F2, and returns through Q2. With the UV off Q2's body diode reaches {fmt(figs[0]['tj'], 'C')} "
                f"(model; {fmt(figs[0]['tj_hi'], 'C')} pessimistic) with a 3 A light and the board idle, and {fmt(figs[1]['tj'], 'C')} "
                f"(model) with the amplifier at full power; F2 then carries {fmt(figs[1]['f2'], 'A')}, over its 3.85 A hold at 50 C, so it "
                f"may open and stop it, or may not (7.7 A trip).")

    def case_c():
        w = World(nl)
        w.add("RW_LAMP", ["J1.1", "J1.2"], "4")
        regulator(w)
        u4_uv_channel(w)
        w.add("VW_ZERO", ["~z", "0"], "DC 0")
        s = simulate(nl, "mis-plug c", w, ".op", temp=T_AIR)
        top = max(abs(v[0]) for k, v in s.vec.items() if k.startswith(("n_", "w_", "s_", "nc_", "c_")) and "." not in k and "#" not in k)
        R.check(nid("c"), C, "(c) UV light in 12V IN, nothing else plugged in: highest voltage anywhere on the board", top, "V",
                ("<=", 1e-3, "no source: nothing can be powered"))
        verdict("c", "UV light in 12V IN, nothing else", [] if top <= 1e-3 else ["a voltage appeared with no source"],
                "No source anywhere: nothing is powered and nothing lights.", "A voltage appeared with no source (a simulation fault).")

    def case_d():
        over = []
        for v in (12.6, 25.2):
            w = World(nl)
            adapter(w, "J1.2", "J1.1", v=v, ilim=ADP_ILIM[1])           # centre negative: the adapter's - on the centre pin
            board(w, 0.0, None)
            w.add("RW_LAMP", ["J7.1", "J7.2"], "4")
            s = rails(simulate(nl, f"mis-plug d {v}", w, ".op", temp=T_AIR), w, "J1.1", f"mis-plug d {v}")
            R.check(nid("d"), C, f"(d) adapter reversed into 12V IN (-{v:g} V), light on UV OUT: current from the adapter", abs(adp_i(s)), "A",
                    ("<=", 1e-3, "ASSUMED 'near zero': Q1 and Q3 must both block"))
            R.check(nid("d"), C, f"(d) -{v:g} V: voltage across the light on UV OUT", abs(s.pin("J7.1") - s.pin("J7.2")), "V",
                    ("<=", 0.5, "ASSUMED: the light sees nothing"))
            R.check(nid("d"), C, f"(d) -{v:g} V: voltage Q3 blocks", s.net("UV_LIGHT_P") - s.net("UV_PSU_P"), "V", ("<=", 55.0, "IRF4905 V(BR)DSS 55 V"))
            info(f"(d) -{v:g} V: voltage Q1 blocks", s.net("+12V") - s.net("VIN_FUSED"), "V", ("<=", 55.0, "IRF4905 V(BR)DSS 55 V"), over=over)
        verdict("d", "adapter reversed (centre negative) into 12V IN, light on UV OUT", over,
                "Q1 and Q3 both block (each gate sits at ground, level with its source, so the channel stays off, and each body diode "
                "points the other way); no current flows and the light sees nothing.",
                "A guard did not block.")

    def case_e():
        over, figs = [], {}
        for ilim in ADP_ILIM + (None,):
            w = World(nl)
            adapter(w, "J7.2", "J7.1", ilim=ilim)                       # centre negative into UV OUT: + on the sleeve (UV_LIGHT_N)
            board(w, 0.0, None)
            lab = f"adapter limiting at {ilim:g} A" if ilim else "an adapter with no current limit (or a much bigger one)"
            s = rails(simulate(nl, f"mis-plug e {ilim}", w, ".op", sense=[("D4", "A")], temp=T_AIR,
                               nodeset={"UV_LIGHT_P": 0.0, "UV_LIGHT_N": 0.7}), w, "J7.1", f"mis-plug e {ilim}")
            i4 = s.isense("D4", "A")
            if not (0 <= i4 <= 1.02 * adp_i(s) + 0.01):
                raise SimError(f"mis-plug e: D4 carries {i4:.4g} A of the adapter's {adp_i(s):.4g} A: a non-physical point")
            vf = s.net("UV_LIGHT_N") - s.net("UV_LIGHT_P")
            info(f"(e) adapter reversed into UV OUT, {lab}: current through D4, straight across the adapter (no fuse in this loop)", i4, "A",
                 ("<=", SB560_IF, "SB560 IF(AV) 5 A (TN)"), over=over,
                 note="" if ilim else f"its one-off surge rating is IFSM {SB560_IFSM:g} A for 8.3 ms (TN); this lasts until the adapter's own protection acts")
            info(f"(e) {lab}: the same current through the UV OUT jack", i4, "A", ("<=", JACK_I, "J7 jack 5 A (TN JACK_I)"), over=over)
            if ilim:
                info(f"(e) {lab}: D4 heat (forward drop {fmt(vf, 'V')} at 50 C)", i4 * vf, "W")
                tj = T_AIR + SB560_RTH * i4 * vf
                info(f"(e) {lab}: D4 junction temperature, 50 C air", tj, "C", ("<=", SB560_TJ, "SB560 TJ max 150 C; RthJA 25 C/W (TN)"),
                     note="an upper bound: the drop falls as D4 warms", over=over)
                figs[ilim] = (i4, tj)
            if not ilim:
                figs["none"] = i4
            if ilim == ADP_ILIM[0]:
                R.check(nid("e"), C, "(e) the rest of the board stays dead: +12V rail", abs(s.net("+12V")), "V",
                        ("<=", 0.5, "ASSUMED: nothing beyond D4 is powered"))
        lo, hi = figs[ADP_ILIM[0]], figs[ADP_ILIM[1]]
        verdict("e", "adapter reversed (centre negative) into UV OUT", over,
                "D4 carries the adapter's limit within its ratings.",
                f"D4 (the light's flyback diode) is forward-biased straight across the adapter with no fuse in the loop: it carries the "
                f"adapter's whole limit, {fmt(lo[0], 'A')} to {fmt(hi[0], 'A')} for a 5 A adapter (D4 {fmt(lo[1], 'C')} to {fmt(hi[1], 'C')}), "
                f"and {fmt(figs['none'], 'A')} from an adapter with no limit. Nothing else on the board is powered.")

    runs = []
    runs += guarded(R, "6.a", C, case_a)
    runs += guarded(R, "6.b", C, case_b)
    runs += guarded(R, "6.c", C, case_c)
    runs += guarded(R, "6.d", C, case_d)
    runs += guarded(R, "6.e", C, case_e)
    R.floating("6.99", C, runs)


# =============================================================================
# 8d. Model self-tests: each model reproduces the datasheet figure it was written from
# =============================================================================
def c0_models(R, nl):
    C = "0. Models against their own datasheet figures (models.lib)"
    ng = NgSpice.get()

    def op(lines, temp=25):
        return ng.run([f"* model test"] + MODELS_TEXT.splitlines() + lines + [f".temp {temp}", ".op"])

    def rds(model, vgs, idd, temp=25, p=False):
        if p:
            v = op([f"VG g 0 {-vgs}", f"ID d 0 {idd}", f"M1 d g 0 {model} temp={temp}"], temp)
        else:
            v = op([f"VG g 0 {vgs}", f"ID 0 d {idd}", f"M1 d g 0 {model} temp={temp}"], temp)
        return abs(v["d"][0]) / idd

    def vf(lines_fn, i):
        v = op([f"IF 0 a {i}"] + lines_fn)
        return v["a"][0]

    def tests():
        R.check("M.01", C, "IRLZ44N RDS(on) at VGS 5 V, ID 25 A", rds("IRLZ44N", 5, 25), "ohm", None,
                hand_value=(0.025, "IRLZ44N datasheet max (TN NF_RDS_5V)"), cmp=("two", 0.02, 0))
        R.check("M.02", C, "IRLZ44N RDS(on) at VGS 4 V, ID 21 A", rds("IRLZ44N", 4, 21), "ohm", None,
                hand_value=(0.035, "IRLZ44N datasheet max (TN NF_RDS_4V)"), cmp=("two", 0.02, 0))
        R.check("M.03", C, "IRLZ44N RDS(on) at VGS 10 V, ID 25 A", rds("IRLZ44N", 10, 25), "ohm", ("<=", 0.022, "IRLZ44N datasheet max at 10 V"))
        r175 = rds("IRLZ44N", 10, 25, 175) / rds("IRLZ44N", 10, 25, 25)
        R.check("M.04", C, "IRLZ44N RDS(on) at 175 C / at 25 C", r175, "x", None, hand_value=(2.20, "IRLZ44N Fig. 4 (TN NF_K)"), cmp=("two", 0.05, 0))
        v = op(["ID 0 d 250u", "RDG d g 1", "M1 d g 0 IRLZ44N"])
        R.check("M.05", C, "IRLZ44N VGS at ID 250 uA (gate tied to drain)", v["g"][0], "V", None,
                hand_value=(2.0, "IRLZ44N VGS(th) max 2.0 V (model set at the maximum)"), cmp=("two", 0.03, 0))
        # gate charge as the datasheet test: 44 V, 25 A, gate charged by a constant 1 mA. The datasheet's
        # current-source load with a clamp diode does not converge here; a 1.76 ohm resistor (44 V / 25 A) is used
        tr = ng.run(["* gate charge"] + MODELS_TEXT.splitlines() +
                    ["VDD vdd 0 44", "RL vdd d 1.76",
                     "IG 0 g PWL(0 0 1u 0 1.001u 1m)", "RGL g 0 1G", "M1 d g 0 IRLZ44N", ".temp 25", ".tran 10n 40u 0 20n"], 40e-6)
        t, vd, vg = tr["time"], tr["d"], tr["g"]
        t1 = cross(t, vd, vd[0] - 0.5, 1e-6, False)
        t2 = cross(t, vd, 2.0, 1e-6, False)
        t5 = cross(t, vg, 5.0, 1e-6, True)
        qgd = None if None in (t1, t2) else (t2 - t1) * 1e-3 * 1e9          # nC
        qg = None if t5 is None else (t5 - 1.001e-6) * 1e-3 * 1e9
        R.check("M.06", C, "IRLZ44N gate charge Qgd (44 V -> 2 V, 25 A, resistive load)", qgd, "nC", ("<=", 25.0, "IRLZ44N Qgd max 25 nC"))
        R.check("M.07", C, "IRLZ44N total gate charge to 5 V", qg, "nC", ("<=", 48.0, "IRLZ44N Qg max 48 nC"))
        R.check("M.08", C, "IRF4905 RDS(on) at VGS -10 V, ID -38 A", rds("IRF4905", 10, 38, p=True), "ohm", None,
                hand_value=(0.020, "IRF4905 datasheet max (TN PF_RDS)"), cmp=("two", 0.02, 0))
        r175 = rds("IRF4905", 10, 38, 175, p=True) / rds("IRF4905", 10, 38, 25, p=True)
        R.check("M.09", C, "IRF4905 RDS(on) at 175 C / at 25 C", r175, "x", None, hand_value=(1.82, "IRF4905 Fig. 4 (TN PF_K)"), cmp=("two", 0.05, 0))
        v = op(["ID d 0 250u", "RDG d g 1", "M1 d g 0 IRF4905"])
        R.check("M.10", C, "IRF4905 VGS at ID -250 uA (gate tied to drain)", v["g"][0], "V", None,
                hand_value=(-4.0, "IRF4905 VGS(th) max magnitude -4.0 V (model set at the maximum)"), cmp=("two", 0.03, 0))
        v = op(["IS s 0 38", "VG g s 0", "M1 0 g s IRF4905"])      # 38 A from drain (0) to source: body diode forward
        R.check("M.11", C, "IRF4905 body diode forward voltage at 38 A", -v["s"][0], "V", None,
                hand_value=(1.6, "IRF4905 VSD max (TN PF_VSD)"), cmp=("two", 0.02, 0))
        for cid, i, vmax in (("M.12", 1e-4, 0.24), ("M.13", 1e-3, 0.32), ("M.14", 10e-3, 0.40), ("M.15", 0.1, 0.80)):
            R.check(cid, C, f"BAT85 forward voltage at {fmt(i, 'A')}", vf(["X1 a 0 BAT85"], i), "V", None,
                    hand_value=(vmax, "BAT85S table maximum (PM 6m)"), cmp=("two", 0.05, 0))
        R.check("M.16", C, "1N5819 forward voltage at 0.1 A", vf(["X1 a 0 D1N5819"], 0.1), "V", None,
                hand_value=(0.34, "1N5819 table maximum (TN D3_VF_0A1)"), cmp=("two", 0.02, 0))
        v = op(["VR k 0 4.6", "X1 0 k D1N5819 ileak=40u"])
        R.check("M.17", C, "1N5819 reverse current at 4.6 V (leakage element set to 40 uA)", -v["vr#branch"][0], "A", None,
                hand_value=(40e-6, "TN D3_IR_TYP_25 (ASSUMED Fig. 9 reading)"), cmp=("two", 0.03, 0))
        R.check("M.18", C, "SB560 forward voltage at 5 A", vf(["D1 a 0 DSB560"], 5.0), "V", None,
                hand_value=(0.65, "SB560 VF max (TN SB560_VF)"), cmp=("two", 0.02, 0))
        R.check("M.19", C, "12 V zener at 5 mA", vf(["D1 0 a DZ12"], 5e-3), "V", None, hand_value=(12.0, "BZX55C12 nominal (11.4 to 12.7 V)"),
                cmp=("two", 0.01, 0))
        R.check("M.20", C, "12 V zener at 0.1 uA (must still block at 9.1 V)", vf(["D1 0 a DZ12"], 1e-7), "V",
                (">=", 9.1, "BZX55C12: under 0.1 uA at 9.1 V"))
        v = op(["VCC vcc 0 4.5", "VA a 0 3.3", "IL y 0 8m", "X1 a y vcc 0 AHCT125_CH"])
        R.check("M.21", C, "74AHCT125 output HIGH at -8 mA, VCC 4.5 V", v["y"][0], "V", None, hand_value=(3.8, "SN74AHCT125 VOH min (TN)"),
                cmp=("two", 0.01, 0))
        v = op(["VCC vcc 0 4.5", "VA a 0 0", "IL vcc y 8m", "X1 a y vcc 0 AHCT125_CH"])
        R.check("M.22", C, "74AHCT125 output LOW at +8 mA", v["y"][0], "V", None, hand_value=(0.44, "SN74AHCT125 VOL max (TN)"), cmp=("two", 0.01, 0))
        v = op(["VIN vin 0 12", "RL vout 0 10", "X1 vin 0 vout OKI78SR5"])
        R.check("M.23", C, "OKI-78SR-5 model output at 12 V in, 10 ohm load (0.5 A)", v["vout"][0], "V", None, hand_value=(5.0, "OKI-78SR-5 nominal (PM 4)"),
                cmp=("two", 0.01, 0))

    guarded(R, "M", C, tests)


# =============================================================================
# 9. Main
# =============================================================================
CIRCUITS = []


def run_all(nl, hand=None, only=None):
    """Run every check on the netlist dict nl (never written to disk). Returns the Report."""
    hand = hand if hand is not None else load_hand()
    R = Report(hand)
    FLOATING_LOG.clear()
    for name, fn in CIRCUITS:
        if only and name not in only:
            continue
        fn(R, nl)
    return R


def print_report(R, stream=sys.stdout):
    for r in R.rows:
        lim = f"{r['limit'][0]} {fmt(r['limit'][1], r['unit'])}" if r["limit"] else ""
        hand = r["hand_txt"]
        cmp = r["cmp"][0] if r["cmp"] else ""
        print(f"{r['status']:5} {r['id']:6} {fmt(r['sim'], r['unit']):>12}  hand[{hand}] {cmp}  lim[{lim}]  {r['quantity'][:90]}"
              + (f"  <-- {r['why']}" if r["why"] else ""), file=stream)


def summary(R):
    n = len(R.rows)
    st = {s: sum(1 for r in R.rows if r["status"] == s) for s in ("PASS", "INFO", "FAIL", "ERROR")}
    return n, st


def main(argv):
    nl = load_netlist()
    t0 = time.time()
    R = run_all(nl)
    secs = time.time() - t0
    if "--quiet" not in argv:
        print_report(R)
    n, st = summary(R)
    print(f"\n{NgSpice.get().version}; {NgSpice.get().runs} simulations in {secs:.1f} s")
    print(f"SUMMARY: {n} checks: {st['PASS']} PASS, {st['INFO']} INFO (shown, not gated), {st['FAIL']} FAIL, {st['ERROR']} ERROR")
    if "--write-results" in argv:
        write_results(R, secs)
        print(f"wrote {RESULTS_PATH}")
    return 0 if st["FAIL"] == 0 and st["ERROR"] == 0 else 1


# =============================================================================
# 10. tests/sim/RESULTS.md (written only from the unmodified netlist: main() never runs mutants)
# =============================================================================
MUT_BEGIN, MUT_END = "<!-- mutants:begin -->", "<!-- mutants:end -->"


def _cmp_text(r):
    c = r["cmp"]
    if not c or r["hand_val"] is None:
        return ""
    if c[0] == "two":
        return f"within {c[1] * 100:g} %" + (f" or {fmt(c[2], r['unit'])}" if c[2] else "")
    if c[0] == "upper":
        return f"hand is an upper bound: {c[2]:g}x to {1 + c[1]:g}x of it"
    if c[0] == "bracket":
        return f"between {fmt(c[1], r['unit'])} and {fmt(c[2], r['unit'])}"
    return "information only"


def _md(t):
    return str(t).replace("|", "/").replace("\n", " ")


def write_results(R, secs):
    n, st = summary(R)
    ng = NgSpice.get()
    old_mut = ""
    if os.path.exists(RESULTS_PATH):
        txt = open(RESULTS_PATH, encoding="utf-8").read()
        if MUT_BEGIN in txt and MUT_END in txt:
            old_mut = txt[txt.index(MUT_BEGIN):txt.index(MUT_END) + len(MUT_END)]
    if not old_mut:
        old_mut = f"{MUT_BEGIN}\n_Not run yet: `python3 -I tests/sim/mutants.py --write-results` fills this section._\n{MUT_END}"
    by = {r["id"]: r for r in R.rows}

    def v(cid):
        r = by.get(cid)
        return fmt(r["sim"], r["unit"]) if r else "?"

    def ratio(cid):
        r = by.get(cid)
        return f"{r['sim'] / r['hand_val']:.2f}x" if r and r["sim"] and r["hand_val"] else "?"

    def h(cid):
        r = by.get(cid)
        return fmt(r["hand_val"], r["unit"]) if r and r["hand_val"] is not None else "?"

    r204 = by.get("2.04")
    margin_204 = (f"{(r204['sim'] / r204['hand_val'] / 0.2 - 1) * 100:.1f} %" if r204 and r204["sim"] and r204["hand_val"] else "?")
    out = []
    w = out.append
    w("# MagicMillipod carrier rev B.5: circuit simulation results")
    w("")
    w(f"Written by `python3 -I tests/sim/run_sim.py --write-results` on {time.strftime('%Y-%m-%d %H:%M')}, "
      f"from the unmodified `design/netlist.json`. Simulator: {ng.version} (the library bundled with KiCad 10.0.9), "
      f"{ng.runs} simulations in {secs:.1f} s.")
    w("")
    w(f"**{n} checks: {st['PASS']} PASS, {st['INFO']} INFO (shown, not gated), {st['FAIL']} FAIL, {st['ERROR']} ERROR.** "
      f"`run_sim.py` exits 0 only when there is no FAIL and no ERROR.")
    w("")
    w("## How to read this")
    w("")
    w("* Every circuit is built from `design/netlist.json` by net name and part value. Only the device models "
      "(`tests/sim/models.lib`) and the outside world (supplies, Pico pins, U4's output stage, the regulator, the UV light, "
      "the button contact, a mis-wired voltage) are written by hand, and they attach to netlist pins such as `U1.GP14`.")
    w("* **Hand calc** is the matching line of `tests/numbers/RESULTS.md`, read at run time by its number. A check FAILS when it "
      "breaks its **limit** or when it falls outside the **agreement** band around the hand figure. The bands were fixed "
      "before each check's first run: 1 % for resistor networks with ideal sources, 2 % where a diode or U4's output model is involved, "
      "15 % for RC edges, 30 % for the inrush pulse. Where the hand line is a worst-case corner or a simplification that can "
      "only over-estimate, the band is one-sided (\"hand is an upper bound\").")
    w("* Changed after the first full run, said plainly: 2.21 and 2.22 (GP17 not driven) were added after the first circuit "
      "run, and 1.06a-c and 2.15a-d after the first fault-injection run, which missed two faults (D2 removed, R24 fitted as "
      "1k). Their bands were set before they first ran, except the R23 / R24 power floor (1.06c, 2.15d): first 0.7x on a misreading of the hand method (it takes the zener at "
      "9.1 V, not 11.4 V), now 0.55x worked out from that method. After review, 1.04 and 2.03 were moved onto the hand "
      "calculation's own corner (13.05 has no cable resistance; 6.03 takes U4's output resistance as 0); with the 0.06 ohm "
      "cable, 1.04 would read 0.17 V lower.")
    w("* **Revision B.5 (one 12 V adapter for everything; UV OUT J7 is a DC jack with 12V IN's body and a 2.5 mm pin).** What changed here, said plainly: "
      "circuit 2's UV light is now fed from the 12 V input on J1 (0.06 ohm and 3 uH outside the board, as circuit 1) through F2 and Q3, "
      "and plugs into J7 pins 1 (centre, UV_LIGHT_P) and 2 (sleeve, UV_LIGHT_N); 2.15 to 2.20 put their voltages on that input; "
      "2.17 to 2.19 are now an adapter reversed into 12V IN with the light on UV OUT (mis-plug case d at 12.6 V). "
      "**Retired:** 3.08 (current through the UV light from a separate UV supply while 12 V is off): B.5 has no separate UV supply, so with "
      "12 V off nothing can feed UV OUT. Circuit 3's other checks still apply (R29 keeps the dead +5V rail low and LED1 dark) and are kept. "
      "**New:** 2.23 (the UV current does not pass F1 and Q1), 2.24 (UV off means the light is dark), 2.25 (UV OUT is centre positive), "
      "and circuit 6, an adapter or the light in the wrong socket (cases a to e). The limits of 2.23 to 2.25 and the verdict rule of "
      "circuit 6 were fixed before their first run.")
    w("* **UV PWM at 25 kHz (2026-12-17; the code's `analogWriteFreq` in UVLightController.hpp, was 1 kHz; reason: UV_AUDIO_NOISE.md).** "
      "What changed here, said plainly: 2.07 is now the switching loss at 25 kHz, compared with the hand's new line 19.04 (the same "
      "half V x I x t bound as 6.15, at 25 kHz); 2.05's limit was re-based from 10 us (1 % of 1 kHz) to 2 us (5 % of 25 kHz, ASSUMED) with "
      "its figure already known. **New:** 2.26 to 2.28, Q2's junction at 25 kHz (conduction from the self-heated operating point plus the "
      "switching energy measured on the model, measured again at the junction temperature found), gated at the 125 C design target for "
      "the largest light the board allows (3.85 A) and at 175 C for a 5 A light; 2.29 and 2.30, the ripple current in C1 and C5; "
      "2.31 to 2.36, what Q2's edges do to the bottom and top of the fade. The 2.27 / 2.28 limits are the ones the hand calculation "
      "uses; the 2.31 and 2.32 limits were chosen with the figures known. The hand calculation's own Q2 temperature at 25 kHz "
      "(19.06, 19.07) is information: its switching bound is far over both limits (see below).")
    w("* **Q2 over a real show (2026-12-17, 2.37 to 2.40; hand section 20).** 2.26 to 2.28 hold a duty just under 100 % for ever; the "
      "code switches Q2 only in the presentation's two 10 s fades, holds it full on (no switching) for 70 s between them and keeps it "
      "dark for the rest of each 184 s show (introduction, the presentation's tail, exit, Idle's 1.01 s reset; the shortest repeat, a "
      "visitor pressing at once). ngspice cannot run 184 s at 25 kHz and the self-heating loop is a steady state, so the model gives "
      "Q2's heat (full-on conduction at six Q2 temperatures, switching energy at two) and the tab's heat is stepped in Python with "
      "the hand's one-capacity model (TN 20.03: 0.49 J/K, the copper tab alone, deliberately low; RthJA - RthJC to the air, RthJC "
      "above it). (a) uses the hand's switching bound (19.03) and is gated at 175 C; (b) the model's own switching, gated at 125 C. "
      "Limits and the 0.8x to 1.02x agreement bands were fixed before the first run. Half the capacity is information (2.38, 2.40). "
      "mutants.py plants a fault in the code for it: the UV held at 50 % for the whole show.")
    w("* Corners are the hand calculation's own: resistors 1 %, the 3.3 V rail 3 %, C4 +20 %, supplies +5 %.")
    w("* Each circuit ends with a floating-node check: a node with no DC path to ground (a lost pull-down, an open gate) is a FAIL, "
      "even though the simulator is given a 1 Tohm keeper to finish the run.")
    w("")
    circuits = []
    for r in R.rows:
        if r["circuit"] not in circuits:
            circuits.append(r["circuit"])
    for c in circuits:
        w(f"## {c}")
        w("")
        w("| id | quantity | simulated | hand calc | agreement | limit | result |")
        w("|---|---|---|---|---|---|---|")
        for r in (x for x in R.rows if x["circuit"] == c):
            lim = f"{r['limit'][0]} {fmt(r['limit'][1], r['unit'])} ({r['limit'][2]})" if r["limit"] else ""
            hand = f"{fmt(r['hand_val'], r['unit'])} ({r['hand_txt'].split(':')[0] if r['hand'] else r['hand_txt']})" \
                if r["hand_val"] is not None else ""
            res = r["status"] + (f": {r['why']}" if r["why"] else "")
            q = r["quantity"] + (f". _{r['note']}_" if r["note"] else "")
            w(f"| {r['id']} | {_md(q)} | {fmt(r['sim'], r['unit'])} | {_md(hand)} | {_md(_cmp_text(r))} | {_md(lim)} | {_md(res)} |")
        w("")
    w("## Where the simulation and the hand calculation differ, and which to believe")
    w("")
    w(f"* **Q2 heat (2.09, 2.11).** Simulated {v('2.09')} at 3 A and {v('2.11')} at 5 A against the hand's {h('2.09')} and {h('2.11')}. "
      f"The hand calculation used the datasheet's 4 V RDS(on) row for a gate that actually sits at 4.7 V; the model meets both the 4 V "
      f"and the 5 V rows, so at 4.7 V it is between them. Replaying the hand's assumption (gate held at 4.0 V, check 2.14) gives "
      f"{v('2.14')}, within 15 % of the hand figure. Believe the simulation for the expected value and keep the hand figure as the "
      f"safe bound; both are under the 175 C limit ({v('2.12')} vs hand {h('2.12')} at 5 A, 50 C air).")
    w(f"* **Q2 switching (2.04, 2.06, 2.07).** Simulated turn-on {v('2.04')} and turn-off {v('2.06')} against the hand's "
      f"{h('2.04')} and {h('2.06')}. The hand used the datasheet MAXIMUM gate-drain charge (25 nC, measured with a 44 V swing); "
      f"the model has the typical capacitances and the swing here is 12 V. 2.04 is {ratio('2.04')} of the hand figure: it passes "
      f"its agreed band (0.2x to 1.3x) by only {margin_204}, so a different ngspice build could turn it into a FAIL on a healthy board "
      f"(B.4: 0.20x, by about 1 %; B.5 feeds the light through the input cable's 3 uH, which moves it a little). The band was not widened. "
      f"The hand figures are the safe bound; Q2 is fully on {v('2.05')} after the GP17 edge (2.05, under the 2 us line for 25 kHz).")
    pq = R.notes.get("pwm25", {})

    def psw(i):
        return fmt(pq[i]["psw"], "W") if i in pq else "?"
    w(f"* **Q2 at 25 kHz (2.26 to 2.28).** The simulated switching loss is {v('2.26')} at 3.85 A and {v('2.07')} at 5 A with Q2 at "
      f"25 C ({psw(5.0)} at 5 A with Q2 at the hot junction 2.28 uses), {ratio('2.26')} and {ratio('2.07')} of the hand bound "
      f"({h('2.26')}, {h('2.07')}). That bound was harmless at 1 kHz; at 25 kHz it "
      f"puts Q2 at {h('2.27')} at 3.85 A (hand 19.06), far over 175 C, so the hand calculation cannot clear 25 kHz on its own: Q2 can take "
      f"about 318 mW of switching at 3.85 A and 50 C air before 125 C (hand 19.08), against {psw(I_UV_MAX)} on the model. The model gives {v('2.27')} at 3.85 A "
      f"(PASS against 125 C) and {v('2.28')} at 5 A (under 175 C, over the 125 C target: a 5 A light wants a heatsink). Only this "
      f"model clears Q2 at 25 kHz: it has typical, not maximum, capacitances. NOT CONFIRMED on hardware; measure Q2 on the first unit. "
      f"Said plainly: the switching energy of 2.26 to 2.28 is integrated between 2 % and 98 % of the swing from off to fully on; "
      f"in the first run it was 2 % and 98 % of 12 V, as in 2.07, and with a hot Q2 at 5 A the on-voltage is above 2 % of 12 V, so "
      f"the window ran on through the whole on-time and 2.28 read 373 C (FAIL). The window was corrected, not the limit.")
    shw = R.notes.get("show", {})
    w(f"* **Q2 over a real show (2.37 to 2.40).** With the hand's switching bound in every fade period the model's conduction puts Q2 at "
      f"{v('2.37')} over back-to-back shows ({h('2.37')} by hand, which takes the 4 V-row RDS(on) for a 4.7 V gate, as 2.09 to 2.12), under "
      f"175 C; {v('2.38')} at half the capacity. With the model's own switching ({fmt(shw['esw'][0][1], 'W') if shw else '?'} at 50 C, "
      f"{fmt(shw['esw'][1][1], 'W') if shw else '?'} at 150 C) it is {v('2.39')} (hand {h('2.39')}), under 125 C; {v('2.40')} at half the "
      f"capacity. The steady states of 19.06 (319 C) and 2.27 ({v('2.27')}) assume a duty held for ever; a show never does that. The "
      f"thermal capacity is the weak point: no project file gives one, so it is deliberately low; a thermometer on Q2's tab through a "
      f"show settles it.")
    w(f"* **C1 ripple at 25 kHz (2.29).** {v('2.29')} against the hand's {h('2.29')} in the same case, under 1.79 A (the Panasonic FR's listing "
      f"figure, conditions not confirmed). The hand's worst case with the amplifier plugged in is 1.50 A (19.12, gated); with it unplugged "
      f"it reaches 1.69 to 1.80 A (19.15, 19.16), and with a 5 A light 1.95 A (19.17), both information. The Nichicon UVR that the "
      f"order list allowed until 2026-12-17 is listed at 650 mA (19.27): C1 must be the Panasonic FR, and the order list now names only it. "
      f"C5 carries {v('2.30')} (part not chosen, no rating).")
    sp = R.notes.get("steps", {})

    def span(ns):
        return "none" if not ns else (f"duty {ns[0]}" if len(ns) == 1 else f"duty {ns[0]} to {ns[-1]}")
    w(f"* **The fade at 25 kHz (2.31 to 2.36).** One duty step is 157 ns, shorter than Q2's edges. The light never steps backwards "
      f"(2.31) and duty 0 is fully off (2.32). Through the middle of the fade the light is a constant {v('2.33')} steps brighter than "
      f"asked (turn-off is slower than turn-on; 0.4 % of full, the same at every duty, so each step is still one step). {v('2.34')} steps at the bottom ({span(sp.get('low'))}) and {v('2.35')} at the top ({span(sp.get('top'))}) "
      f"are more than half a step off a straight line: duty 1 stays dark and the light begins at duty 2, so the 10 s fade-in starts "
      f"one or two steps (about 40 to 80 ms) late, and the last few steps arrive early; the largest jump between neighbouring steps is "
      f"{v('2.36')} of a step. The fade still starts from dark and ends at full, smoothly.")
    w(f"* **Inrush (1.12 to 1.16).** Peak {v('1.12')} against the hand's {h('1.12')} (the hand ignores the loop's 3 uH and Q1's body-diode "
      f"drop, so it over-estimates); time constant {v('1.13')} against {h('1.13')}. The energy left in Q1 is {v('1.14')} against the hand's "
      f"{h('1.14')}, which assumed the body diode carries all of it; in the simulation the body diode carries the pulse "
      f"for the first {v('1.16')}. Believe the simulation for the shape, the hand for the bound.")
    w(f"  (1.16 and the hand's 16.18 are not the same quantity: the hand line is the gate time constant R23 x Ciss; the "
      f"simulation reports when Q1's channel current first exceeds its body-diode current. Shown for information only.)")
    w(f"* **U4 out of its socket, 24 V adapter plugged into 12V IN (2.20, information).** Gate peak {v('2.20')} against the hand's "
      f"{h('2.20')}: the hand used Crss at 25 V, but at low drain voltage the gate-drain capacitance is several times larger. "
      f"The simulation is the better-founded figure, but it rests on the model's ASSUMED largest gate-drain capacitance "
      f"(cgdmax 1500 pF); it is still under the 1.0 V minimum threshold, so Q2 stays off.")
    w(f"* **Q1 and Q3 drops (1.02, 2.16).** {v('1.02')} and {v('2.16')} against the hand's {h('1.02')} and {h('2.16')}: the hand "
      f"used the 10 V-gate RDS(on) maximum with its temperature factor; the gate here gets about 11.6 V. Hand = safe bound.")
    rs = [by[c]["sim"] / by[c]["hand_val"] for c in ("4.10", "4.11", "4.12", "4.13", "4.14", "4.23", "4.24", "4.25", "4.26")
          if c in by and by[c]["sim"] and by[c]["hand_val"]]
    lo, hi = (100 * (1 - max(rs)), 100 * (1 - min(rs))) if rs else (0, 0)
    w(f"* **Mis-wired J4 / J8 (4.10 to 4.14, 4.23 to 4.26).** The simulation is {lo:.0f} to {hi:.0f} % under the hand figures because the hand "
      f"took the BAT85's drop from the next table row up and ignored that drop when working out the current. Both are bounds "
      f"the simulation stays inside.")
    w(f"* **D4's clamp (2.08).** {v('2.08')} against the 13 V line (B.4, with a separate stiff UV supply: 12.63 V). In B.5 the light's "
      f"current also flows through the input cable's 3 uH, so the 12 V input itself rises a little when Q2 turns off; still inside the line.")
    w("* Everything else agrees within its 1 % or 2 % band.")
    w("")
    mp = R.notes.get("misplug", {})
    w("## A plug in the wrong socket (circuit 6): verdicts and the smallest fixes (the first applied in B.5, the others suggested)")
    w("")
    w("The rule, fixed before the first run: a case is HARMLESS only if, at 50 C air with no heatsink, every MOSFET stays under 175 C, "
      "D4 under 150 C and its 5 A average rating, every jack within its 5 A, and no gate beyond its rating, at BOTH ends of every "
      "bracket: the adapter's own current limit (ASSUMED 5.5 A to 7.5 A for a 5 A adapter; case e also without a limit) and Q2's body "
      "diode (the model, and a flat 1.3 V as the pessimistic end). A fuse that may open counts as protection, not as harm. The figures "
      "are in the circuit 6 table above (INFO rows: shown, not gated, because the finding is the point; the gated rows there are "
      "the parts that must hold: Q3's gate clamp, the reversed-input guards, the dead board in case e). Every mis-plug operating point "
      "is also checked for sense: no node outside the adapter's two terminals, and no MOSFET or D4 carrying more than the adapter gives; "
      "a point that fails is an ERROR (one fault-injection run hit one: +12V at 60 V from a 12 V adapter).")
    w("")
    w("| case | verdict and what happens |")
    w("|---|---|")
    names = {"a": "(a) 12 V adapter in UV OUT, 12V IN empty, no light", "b": "(b) adapter in UV OUT, UV light in 12V IN",
             "c": "(c) UV light in 12V IN, nothing else", "d": "(d) adapter reversed (centre negative) into 12V IN, light on UV OUT",
             "e": "(e) adapter reversed into UV OUT"}
    for k in "abcde":
        w(f"| {names[k]} | {_md(mp[k][1]) if k in mp else 'did not run'} |")
    w("")
    w("Smallest fixes (none of them is simulated here; the first is applied in B.5, the others are suggested and NOT applied):")
    w("")
    w("* **(a), (b) and (e) have one cause: the adapter's plug fits UV OUT.** The smallest fix for all three is a UV OUT socket the "
      "adapter's 2.1 mm plug cannot enter, with no circuit change. **Now applied in B.5:** J7 is a 5.5 x 2.5 mm jack, Wurth "
      "694108301002 (J1's body and holes with a 2.5 mm pin), and the light's lead has a 2.5 mm plug (a 2.1 mm plug does not go over "
      "a 2.5 mm pin); the circuit is unchanged, so the figures above still stand for an adapter that does get in. It does not help "
      "if the adapter itself has a 2.5 mm plug.")
    w("* **(e) alone, keeping the same jack:** a small resettable fuse (around 0.5 A hold) in series with D4. In normal use D4 "
      "carries only the light's short turn-off pulses, so the fuse stays cold; a reversed adapter trips it and "
      "Q2 then blocks the 12 V. The fuse's resistance adds to the clamp voltage in 2.08 (Q2 has 55 V), to be checked. Since the PWM "
      "moved to 25 kHz (2026-12-17) those pulses come 25 times as often: with 5 uH of light wiring D4's average can reach 1.4 A at "
      "3.85 A and 2.4 A at 5 A (hand 19.21, 19.23, upper bounds), so such a fuse would need sizing for that, not 0.5 A.")
    bd = R.notes.get("misplug_body_diode", {})

    def sink(k):
        i = bd.get(k)
        return ("?", "?") if not i else (f"{i * Q2_VSD_HI:.1f} W", f"{(175.0 - T_AIR) / (i * Q2_VSD_HI):.0f} C/W")
    w(f"* **(a) alone:** a heatsink on Q2 (numbers section 18 already wants one for a light over about 4.5 A). At the pessimistic end "
      f"Q2's body diode makes {sink('a')[0]} at the amplifier's full power, so junction to air must be under {sink('a')[1]} in total "
      f"(hand arithmetic: 125 C of rise allowed at 50 C air). **(b):** the worst run here ({fmt(bd.get('b'), 'A')}, the 5 A light and "
      f"full power) makes {sink('b')[0]}, needing under {sink('b')[1]}; F2 (over its 50 C hold in that run) may open first. Stopping "
      f"the board from running backwards at all would take an ideal-diode controller in place of Q3 (Q3 conducts both ways once its "
      f"gate is below its source), which is more than a small fix.")
    w("")
    w("## Models (`tests/sim/models.lib`; the figure each parameter came from is in a comment beside it)")
    w("")
    w("* **IRF4905 (Q1, Q3)** and **IRLZ44N (Q2)**: ngspice VDMOS. Threshold at the datasheet MAXIMUM (|4.0| V and 2.0 V) so the "
      "on-state is never better than the worst part; off-state checks are judged on the gate voltage against the MINIMUM threshold. "
      "kp and rd fitted to the RDS(on) rows (IRLZ44N: 0.025 ohm at 5 V AND 0.035 ohm at 4 V; IRF4905: 0.020 ohm at -10 V), "
      "temperature exponent to Fig. 4, Cgs from Ciss - Crss, Cgd fitted to Crss at 25 V, body diode to VSD 1.6 V at 38 A. "
      "Self-tests M.01 to M.11 re-measure each figure.")
    w("* **1N5819 (D3)**, **SB560 (D4)**, **BAT85 (D5, D6)**: diode models fitted to the datasheet VF table (M.12 to M.18); the "
      "reverse leakage of D3, D5, D6 is a separate element set per check (D3: 40 uA, 0.6 mA, 1 mA; BAT85: 2 uA or the 20 uA budget).")
    w("* **D1, D2 (12 V zener)**: 12.0 V at 5 mA, blocking at 9.1 V (M.19, M.20). **F1, F2 (MF-R300/MF-R500)**: resistors, 0.035 and "
      "0.030 ohm typical; the inrush uses F1's 0.020 ohm minimum and the low-input check its 0.08 ohm one-hour maximum, as the hand calc.")
    w("* **U4 74AHCT125 channel**: a 5 V output with 87.5 ohm high / 55 ohm low output resistance (meets VOH 3.8 V and VOL 0.44 V "
      "at 8 mA, M.21, M.22). **U3 OKI-78SR-5**: a 5 V source with 0.05 ohm output resistance and a 2.5 A limit that can only "
      "source current, on above 7 V input and open below it, with a 100k input bias path (M.23: 4.975 V at 0.5 A).")
    w("* **Pico pins**: a driven pin is 3.3 V or 0 V behind 170 ohm / 125 ohm; an input is a 1 uA leakage plus the chosen pull "
      "(RP2350 worst-case pull-up 32k, pull-downs 36k to 80k) and, for the Pico 2, the RP2350-E9 erratum either as a constant "
      "120 uA (pessimistic) or as the datasheet Fig. 153 curve.")
    w("")
    w("**Figures that had to be ASSUMED** (no datasheet number in the project files): the split of IRF4905 RDS(on) between channel and "
      "rd; Cgd minimum/maximum and Coss of both MOSFETs; diode emission coefficients and the 1N5819's 0.60 V at 1 A; Schottky "
      "temperature exponents; VDMOS subthreshold smoothing (0.04 V IRF4905, 0.02 V IRLZ44N); the regulator's 0.05 ohm output "
      "resistance, its 100k input bias path, and that it can only source current; the 0.06 ohm and 3 uH outside the board and the amplifier's 1000 uF on J2 in the inrush case (the hand "
      "calculation's own figures); the UV light as 3 A or 5 A (or 2.4 / 4 ohm) with 5 uH of wiring; the sound board's 100k pull-up "
      "to 3.3 V or 5 V; RthJA 62 C/W with no heatsink. Circuit 6 (B.5): the adapter's own current limit, 5.5 A to 7.5 A for a 5 A "
      "adapter, as a soft limit behind the same 0.06 ohm; Q2's body diode at a flat 1.3 V as the pessimistic end (the IRLZ44N "
      "VSD maximum at 25 A, from memory: the project files have no IRLZ44N VSD, and the model's body diode is the IRF4905 shape); "
      "board + amplifier as one current on J2, the hand's totals 9.02 (idle) and 9.16 (4 ohm full power); 50 C air.")
    w("")
    w("## What ran and what did not")
    w("")
    w("* Ran: every check above, in ngspice, on circuits generated from the netlist (operating points, transients, and a "
      "self-heating loop that re-runs each MOSFET at its own junction temperature until it settles).")
    w("* Not simulated: the Pico, the sound board, the amplifier and U4 as whole chips (only their pins); the regulator's "
      "switching and its own start-up; the polyfuses' tripping (they are fixed resistors); PCB trace resistance and inductance; "
      "ESD and fast transients; anything thermal beyond RthJA, except one assumed thermal capacity on Q2's tab in 2.37 to 2.40.")
    w("* INFO rows (1.15, 1.16) are shown, not gated, because their hand lines are information only; circuit 6's INFO rows are "
      "mis-plug findings, judged by the verdict rule above.")
    w("* Simulator trust: an ngspice problem (singular matrix, time step too small, every operating-point method failing, a "
      "transient cut short) is an ERROR, never a pass. ngspice once returned a non-physical operating point that it reported as "
      "converged (UV light at 3 A: UV_LIGHT_P at 42 V, -418 A through Q2, 421 A forward through a reverse-biased D4). The UV-light "
      "and 12 V-load runs now start from a guess near the expected point and reject any point where the MOSFET carries more "
      "than the load or carries it backwards; a repeat would show as an ERROR. The self-heating loop that did not settle "
      "is an ERROR too, not a number.")
    w("* The fault-injection run (`mutants.py`) is reported below. It changes an in-memory copy of the netlist only and never "
      "writes the tables above.")
    w("")
    w("## Fault injection (`tests/sim/mutants.py`)")
    w("")
    w(old_mut)
    w("")
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


CIRCUITS += [("0", c0_models), ("1", c1_input), ("2", c2_uv), ("3", c3_usb_only), ("4", c4_button), ("5", c5_trigger),
             ("6", c6_misplug)]

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
