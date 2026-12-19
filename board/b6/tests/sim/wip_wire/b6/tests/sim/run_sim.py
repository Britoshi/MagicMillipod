#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MagicMillipod carrier board rev B.6: circuit simulation with ngspice (after B.5's tests/sim/run_sim.py).

Every circuit is built from b6/design/netlist.json by net name and part value; only the device models (models.lib, each
checked against its own datasheet in circuit 0) and the outside world (supplies, LED strips and leads, the Mega, a plug
in the wrong socket) are written by hand. ngspice is the shared library inside KiCad, loaded through ctypes. Each check
has a limit from b6/design/decisions.md (rev 3.4: sections 6, 11, 12, 13, 17) and/or an agreement band around the hand
calculation's line in b6/tests/numbers/RESULTS.md (read by its number at run time), fixed before its first run; what
changed after a first run is listed in CHANGED_AFTER_FIRST_RUN and in RESULTS.md.

    python3 -I b6/tests/sim/run_sim.py                  all circuits (0-9); exit 0 only with no FAIL and no ERROR
    python3 -I b6/tests/sim/run_sim.py --only=4,9       some circuits
    python3 -I b6/tests/sim/run_sim.py --notes          print each check's note as well
    python3 -I b6/tests/sim/run_sim.py --write-results  also write b6/tests/sim/RESULTS.md (its fault-injection section is kept)

Nothing is written anywhere else; the netlist is only read.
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
ROOT_B6 = os.path.dirname(os.path.dirname(HERE))
NETLIST_PATH = os.path.join(ROOT_B6, "design", "netlist.json")
HAND_PATH = os.path.join(ROOT_B6, "tests", "numbers", "RESULTS.md")
MODELS_PATH = os.path.join(HERE, "models.lib")
RESULTS_PATH = os.path.join(HERE, "RESULTS.md")
LIBNGSPICE = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"

# THE LONG GATE WIRE OF THE FRIDGE SWITCH Q8: its length in mm, one way. PUT THE REAL ROUTED LENGTH HERE once the board is routed.
# FR_DRV_OUT (U7 OUTB to R14, which stands at Q8) and its return, the PGND_FR link from Q8's source to NT2 at U7's GND pin.
# Source: b6/design/AREA_BUDGET.md section 6 draws it about 155 mm long; 1.5 times that stands here until it is routed.
# 0 takes the wire out (the simulation as it was before 2026-12-18). It is in every circuit that holds U7's OUTB or NT2 (build()).
FR_WIRE_MM = 1.5 * 155.0
FR_WIRE_GO_W, FR_WIRE_RET_W, FR_WIRE_GAP, CU_T = 0.4, 1.0, 2.2, 0.035   # mm: the two widths, centre to centre, 1 oz copper (same source)
CU_RHO = 1.724e-5               # ohm mm, copper at 20 C (the least damping; +16 % at 60 C)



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
# B.6: when gmin and source stepping fail, ngspice falls back to a pseudo-transient operating point. If that one reports
# success, the operating point is a real solution (the behavioural controllers here make the plain methods struggle)
_TOPOK = re.compile(r"transient op finished successfully", re.I)
_TOPSTART = re.compile(r"transient op started", re.I)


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
        # ngspice rewrites every node called "gnd" to the global ground, a subcircuit's own gnd pin included, so a model whose
        # GND stands on PGND_UV or PGND_FR (U9, U10) was read against node 0 instead. This keeps the pin (self-check M.72).
        self._cmd("set no_auto_gnd")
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
        if any(_TOPOK.search(l) for l in self.out):
            bad = [l for l in bad if not (_STEPFAIL.search(l) or _TOPSTART.search(l))]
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
_BASE = {"V", "A", "W", "J", "s", "C", "ohm", "x", "dB", "A2s", "F", "%", "C/W", "V/s", "Hz", "counts", "m"}


def parse_quantity(text):
    m = re.fullmatch(r"\s*([-+]?[0-9.]+(?:e[-+]?\d+)?)\s*([A-Za-z0-9/%]*)\s*", text)
    if not m:
        raise SimError(f"cannot read the value '{text}'")
    num, unit = float(m.group(1)), m.group(2)
    if unit in _BASE or unit == "":
        return num, unit
    if unit[0] in _PREFIX and unit[1:] in _BASE:
        return num * _PREFIX[unit[0]], unit[1:]
    raise SimError(f"unknown unit in '{text}'")


def spice_num(x):
    """A SPICE number such as '0.5n' or '2e-9'."""
    m = re.fullmatch(r"([-+]?[0-9.]+(?:e[-+]?\d+)?)(meg|[tgkmunpf])?", x.strip().lower())
    if not m:
        raise SimError(f"cannot read the SPICE number '{x}'")
    return float(m.group(1)) * {None: 1, "t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9,
                                "p": 1e-12, "f": 1e-15}[m.group(2)]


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
    m = re.search(r"([0-9.]+)\s*(pF|nF|uF|mF)\b", v)
    if not m:
        raise SimError(f"cannot read capacitor value '{v}'")
    c = float(m.group(1)) * {"pF": 1e-12, "nF": 1e-9, "uF": 1e-6, "mF": 1e-3}[m.group(2)]
    if "electrolytic" in v:
        vm = re.search(r"(\d+)\s*V\b", v[m.end():])
        key = f"ESR_ELEC_{m.group(1).replace('.', 'P')}{m.group(2)[0].upper()}_{vm.group(1) if vm else '?'}V"
    else:
        key = "ESR_CER"                 # one ESR for every ceramic (models.lib)
    if key not in MODEL_PARAMS:
        raise SimError(f"no ESR in models.lib for capacitor '{v}' (looked for {key})")
    return c, key


ELECTRICAL = {"resistor", "capacitor", "capacitor_polarised", "fuse", "tvs_bidirectional", "net_tie", "jumper2", "diode",
              "led", "nmos", "tactile_switch", "dip_switch", "ic", "regulator"}
FUSE_R = (("MF-R300", 0.08), ("MF-R185", 0.11), ("ATOF", 10.91e-3))     # models.lib FUSE: R1max / cold resistance
AHCT_OE = {"1": "OE_1", "2": "OE_4", "3": "OE_10", "4": "OE_13"}          # SN74AHCT125 DIP-14: channel -> its OE pin


def part_elements(ref, part, pinnode, scale, iparams, closed, cards):
    """SPICE lines for one fitted part, and its DC-conducting node pairs (for the no-DC-path check).
    cards: {ref: MOSFET model name} for corner runs (default NTMFS5C628NL)."""
    kind, val = part["kind"], part["value"]
    k = scale.get(ref, 1.0)
    ip = (" " + iparams[ref]) if ref in iparams else ""
    p = pinnode
    if kind == "resistor":
        m = re.match(r"\s*[0-9.]+\s*[kKM]?(?:\s*ohm)?", val)
        if not m:
            raise SimError(f"{ref}: cannot read resistor value '{val}'")
        r = parse_resistor(m.group(0)) * k
        return [f"R{ref} {p('1')} {p('2')} {r:.6g}"], [(p("1"), p("2"))]
    if kind in ("capacitor", "capacitor_polarised"):
        c, esr = parse_capacitor(val)
        mid = f"c_{ref.lower()}_esr"
        return [f"C{ref} {p('1')} {mid} {c * k:.6g}", f"RESR{ref} {mid} {p('2')} {{{esr}}}"], [(mid, p("2"))]
    if kind == "fuse":
        r = next((rv for key, rv in FUSE_R if key in val), None)
        if r is None:
            raise SimError(f"{ref}: no fuse model for '{val}'")
        return [f"X{ref} {p('1')} {p('2')} FUSE r={r * k:.6g}{ip}"], [(p("1"), p("2"))]
    if kind == "tvs_bidirectional":
        if "SMBJ28CA" not in val:
            raise SimError(f"{ref}: no TVS model for '{val}'")
        return [f"X{ref} {p('1')} {p('2')} SMBJ28CA{ip}"], []
    if kind == "net_tie":
        return [f"X{ref} {p('1')} {p('2')} NETTIE{ip}"], [(p("1"), p("2"))]
    if kind == "nmos":
        if "NTMFS5C628NL" not in val:
            raise SimError(f"{ref}: no MOSFET model for '{val}'")
        return [f"M{ref} {p('D')} {p('G')} {p('S')} {cards.get(ref, 'NTMFS5C628NL')}{ip}"], [(p("D"), p("S"))]
    if kind == "diode":
        if "SB560" in val:
            line = f"D{ref} {p('A')} {p('K')} DSB560{ip}"
        elif "1N5819" in val:
            line = f"X{ref} {p('A')} {p('K')} D1N5819{ip}"
        elif "1N4148" in val:
            line = f"X{ref} {p('A')} {p('K')} D1N4148{ip}"
        elif "BAT85" in val:
            line = f"X{ref} {p('A')} {p('K')} BAT85{ip}"
        else:
            raise SimError(f"{ref}: no diode model for '{val}'")
        return [line], [(p("A"), p("K"))]
    if kind == "led":
        v = val.lower()
        model = "DLED_GREEN" if "green" in v else "DLED_BLUE" if ("violet" in v or "blue" in v) else \
            "DLED_WHITE" if ("white" in v or "yellow" in v) else None
        if model is None:
            raise SimError(f"{ref}: no LED model for '{val}'")
        return [f"D{ref} {p('A')} {p('K')} {model}"], [(p("A"), p("K"))]
    if kind == "jumper2":
        if part.get("default") == "closed" or ref in closed:
            return [f"RJ{ref} {p('1')} {p('2')} 1m"], [(p("1"), p("2"))]
        return [], []
    if kind in ("tactile_switch", "dip_switch"):
        if ref in closed:
            return [f"RSW{ref} {p('1')} {p('2')} 0.1"], [(p("1"), p("2"))]
        return [], []                    # open unless a check closes them
    if kind == "regulator":
        if "OKI-78SR-5" not in val:
            raise SimError(f"{ref}: no regulator model for '{val}'")
        # the converter's input bias and output feedback paths (ASSUMED 100k each: a few uA, far below anything checked)
        return [f"X{ref} {p('VIN')} {p('GND')} {p('VOUT')} OKI78SR5{ip}", f"R{ref}_BIAS {p('VIN')} {p('GND')} 100k",
                f"R{ref}_FB {p('VOUT')} {p('GND')} 100k"], [(p("VIN"), p("GND")), (p("VOUT"), p("GND"))]
    if kind == "ic":
        if "LM74502" in val:
            return ([f"X{ref} {p('VS')} {p('GND')} {p('EN/UVLO')} {p('VCAP')} {p('GATE')} {p('SRC')} {p('OV')} LM74502{ip}"],
                    [(p("VS"), p("GND")), (p("EN/UVLO"), p("GND")), (p("VCAP"), p("VS")), (p("GATE"), p("SRC"))])
        if "UCC27524A" in val:
            return ([f"X{ref} {p('ENA')} {p('INA')} {p('GND')} {p('INB')} {p('OUTB')} {p('VDD')} {p('OUTA')} {p('ENB')} UCC27524A{ip}"],
                    [(p("INA"), p("GND")), (p("INB"), p("GND")), (p("ENA"), p("VDD")), (p("ENB"), p("VDD")), (p("VDD"), p("GND")),
                     (p("OUTA"), p("GND")), (p("OUTB"), p("GND"))])
        if "LM2937" in val:
            return ([f"X{ref} {p('IN')} {p('GND_2')} {p('OUT')} LM2937{ip}", f"R{ref}_TAB {p('GND_TAB')} {p('GND_2')} 1m"],
                    [(p("IN"), p("GND_2")), (p("OUT"), p("GND_2")), (p("GND_TAB"), p("GND_2"))])
        if "AHCT125" in val:
            lines, edges = [], []
            for ch, oe in AHCT_OE.items():
                if part["pins"].get(f"{ch}Y") is None:
                    continue
                if part["pins"].get(oe) != "GND":
                    raise SimError(f"{ref}: channel {ch} output enable is not tied to GND (not modelled)")
                lines.append(f"X{ref}_{ch} {p(ch + 'A')} {p(ch + 'Y')} {p('VCC')} {p('GND')} AHCT125_CH{ip}")
                edges += [(p(ch + "Y"), p("VCC")), (p(ch + "Y"), p("GND"))]
            return lines, edges
        raise SimError(f"{ref}: no IC model for '{val}'")
    raise SimError(f"{ref}: kind '{kind}' is not electrical")



class World:
    """The outside world, attached to netlist pins ('U1.GP14'), internal nodes ('~name') or ground ('0')."""

    def __init__(self, nl, stop=()):
        """stop: nets where the walk over the board stops (the world stands in for what lies beyond, e.g. an ideal
        V8_REG for U11). Parts on a stop net are kept only if every other pin is on GND or another stop net."""
        self.nl = nl
        self.lines, self.edges, self.seed_nets = [], [], set()
        self.stop = set(stop)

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


def fr_wire(mm=None):
    """The fridge gate wire as {(part, pin): (henries, ohms)} in series with that pin; mm None = FR_WIRE_MM.
    Two parallel flat tracks, current out on one and back on the other, d between centres:
        L = mu0 / (2 pi) x length x [ln(d / g_go) + ln(d / g_ret)],  g = 0.2235 (width + thickness)
    (g: the geometric mean radius of a flat strip with an even current; mu0 / (2 pi) = 0.2 nH/mm). Each track gets its own
    ln term, so the sum is the go-and-return loop, and a current in the return link alone puts that link's share into Q8's
    gate loop. R = rho x length / (width x thickness). The copper fills beside the route, which lower L, are left out."""
    mm = FR_WIRE_MM if mm is None else mm
    if mm <= 0:
        return {}
    leg = lambda w: (0.2e-9 * mm * math.log(FR_WIRE_GAP / (0.2235 * (w + CU_T))), CU_RHO * mm / (w * CU_T))
    return {("U7", "OUTB"): leg(FR_WIRE_GO_W), ("NT2", "1"): leg(FR_WIRE_RET_W)}


def build(nl, world, scale=None, iparams=None, sense=(), closed=(), cards=None, para=None):
    """Collect every fitted electrical part reachable from the outside world's nets (walking through
    parts, stopping at GND) and return (element lines, DC edges, list of part refs)."""
    wire = fr_wire()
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
    stop = getattr(world, "stop", set())
    todo, seen_nets, used = list(world.seed_nets), set(), []
    while todo:
        net = todo.pop()
        if net in seen_nets or net == "GND":
            continue
        seen_nets.add(net)
        for ref in on_net.get(net, []):
            if ref in used:
                continue
            others = [n for n in parts[ref]["pins"].values() if n is not None and n != net]
            if net in stop and any(n != "GND" and n not in stop for n in others):
                continue                    # this part leads beyond a stop net: the world stands in for it
            used.append(ref)
            todo += [n for n in others if n not in stop]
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
            if (_ref, pin) in wire and net is not None and net not in stop:     # the net's name stays at its Q8 end
                s = f"fw_{_ref.lower()}_{pin.lower()}"
                lines.append(f"LF_{_ref}_{pin} {base} {s}_m {wire[(_ref, pin)][0]:.6g}")
                lines.append(f"RF_{_ref}_{pin} {s}_m {s} {wire[(_ref, pin)][1]:.6g}")
                edges.extend([(base, f"{s}_m"), (f"{s}_m", s)])
                base = s
            if para and (_ref, pin) in para:
                s = f"l_{_ref.lower()}_{pin.lower()}"
                lines.append(f"LP_{_ref}_{pin} {base} {s} {para[(_ref, pin)]:.6g}")
                edges.append((base, s))
                base = s
            if (_ref, pin) in sense:
                s = f"s_{_ref.lower()}_{pin.lower()}"
                lines.append(f"VS_{_ref}_{pin} {base} {s} 0")
                edges.append((base, s))
                base = s
            _memo[pin] = base
            return base
        el, ed = part_elements(ref, part, pinnode, scale, iparams, closed, cards or {})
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
        return self._get(("w_" + name).lower())

    def i(self, src):
        """Current INTO the + terminal of a voltage source (SPICE convention)."""
        return self._get(src.lower() + "#branch")

    def isense(self, ref, pin):
        """Current from the net into that part's pin."""
        return self._get(f"vs_{ref.lower()}_{pin.lower()}#branch")

    def t(self):
        return self.vec["time"]


FLOATING_LOG = []          # (circuit tag, run title, floating nodes) of every run


# Solver options. SIGNAL keeps SPICE's tight current tolerance (abstol 1 pA) for the logic and leakage runs. POWER raises
# abstol to 10 uA and vntol to 10 uV for runs with the multi-mF bulk capacitors: there a branch current in series with
# 3 mF cannot be resolved to 1 pA at nanosecond steps (C/h x the double-precision step of a 12 V node is about 1 uA),
# so the first time step of such a run never converges with the default. Found 2026-12-17 (stated in RESULTS.md).
# reltol stays at SPICE's 1e-3 in both. A run with opts=None tries SIGNAL, then POWER if SIGNAL cannot start (logged).
OPTS_SIGNAL = "method=gear itl4=100"
OPTS_POWER = "method=gear itl4=100 abstol=1e-5 vntol=1e-5"
# If a POWER run still cannot take its first steps (it happens at isolated parameter values: the operating point's
# residual across the mF capacitors meets picosecond first steps), it is retried down this ladder: looser absolute
# tolerances, or a 4x larger first step (.tran's tstep; the largest step and so the time resolution are unchanged).
# reltol stays 1e-3 in all but the last rung. Every retry is logged and listed in RESULTS.md.
OPTS_LADDER = {OPTS_POWER: [("method=gear itl4=100 abstol=1e-4 vntol=1e-5", 1), (OPTS_POWER, 4),
                            ("method=gear itl4=100 abstol=1e-4 vntol=1e-4", 1), ("method=gear itl4=100 abstol=1e-4 vntol=1e-5", 4),
                            ("method=gear itl4=100 abstol=1e-3 vntol=1e-5", 1), ("method=gear itl4=100 abstol=1e-3 vntol=1e-5", 4),
                            ("method=gear itl4=100 abstol=1e-5 vntol=1e-5 reltol=5e-4", 1)]}
# 2026-12-18, with the long gate wire in: some runs take no first step on any of those rungs. 0.1 pF (then 1 pF) from every node to
# ground, less than any real pad has, gets them through; the last two rungs, and the standing choice for circuit 5's wire runs.
OPTS_WIRE = OPTS_POWER + " cshunt=1e-13"
OPTS_LADDER[OPTS_POWER] += [(OPTS_WIRE, 1), (OPTS_POWER + " cshunt=1e-12", 1)]
OPTS_LADDER[OPTS_WIRE] = [(OPTS_WIRE, 4), (OPTS_POWER + " cshunt=1e-12", 1), (OPTS_POWER + " cshunt=1e-12", 4)]
RETRY_LOG = []


def simulate(nl, title, world, analysis, tstop=None, scale=None, iparams=None, sense=(), closed=(), temp=25.0, save=None,
             nodeset=None, cards=None, ic=None, opts=None, para=None):
    """nodeset {net name: volts}: a starting guess for the operating point (it does not force anything)"""
    if opts is None:
        try:
            return simulate(nl, title, world, analysis, tstop, scale, iparams, sense, closed, temp, save, nodeset, cards, ic,
                            OPTS_SIGNAL, para)
        except SimError as e:
            if not re.search(r"timestep too small|stepping failed|singular", str(e), re.I):
                raise
            FLOATING_LOG.pop()
            RETRY_LOG.append((title, "signal -> power options"))
            opts = OPTS_POWER
    if opts in OPTS_LADDER:
        rungs = [(opts, 1)] + OPTS_LADDER[opts]
        for k, (o, mult) in enumerate(rungs):
            an = analysis
            if mult != 1:
                m = re.match(r"(\s*\.tran\s+)(\S+)(.*)", analysis, re.I | re.S)
                an = f"{m.group(1)}{spice_num(m.group(2)) * mult:.6g}{m.group(3)}" if m else analysis
            try:
                return simulate(nl, title, world, an, tstop, scale, iparams, sense, closed, temp, save, nodeset, cards, ic,
                                o + " ", para)
            except SimError as e:
                if k == len(rungs) - 1 or not re.search(r"timestep too small", str(e), re.I):
                    raise
                FLOATING_LOG.pop()
                RETRY_LOG.append((title, f"retried with: {rungs[k + 1][0]}" + (f", first step x{rungs[k + 1][1]}" if rungs[k + 1][1] != 1 else "")))
    lines, edges, used = build(nl, world, scale, iparams, sense, closed, cards, para)
    alle = edges + world.edges
    allines = lines + world.lines
    flo = floating_nodes(allines, alle)
    FLOATING_LOG.append((title, flo))
    keep = [f"RKEEP_{n} {n} 0 1e12" for n in flo]     # lets the run finish; the gated check still FAILS
    if nodeset or ic:                   # a starting value only for a node the deck has (a planted fault can merge a net away)
        present = {tok for ln in allines for tok in ln.split()}
        nodeset = {k: v for k, v in (nodeset or {}).items() if node(k) in present}
        ic = {k: v for k, v in (ic or {}).items() if node(k) in present}
    net = ([f"* {title}"] + MODELS_TEXT.splitlines() + ["* ---- board (from design/netlist.json) ----"] + lines +
           ["* ---- outside world ----"] + world.lines + keep +
           [f".temp {temp}", ".options noacct" + (" " + opts if opts else "")] + ([save] if save else []) +
           ([".ic " + " ".join(f"v({node(k)})={v:.6g}" for k, v in ic.items())] if ic else []) +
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
#     ("rise", rel, base)       a temperature: the rise above base (the air) agrees within rel x the hand's rise
#     ("rise_upper", over, base, floor)  a temperature whose hand line is an upper bound (picked switching times, a
#                               square current): floor x hand rise <= sim rise <= (1 + over) x hand rise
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
            elif cmp[0] == "rise":
                row["agree"] = abs((sim - cmp[2]) - (hv - cmp[2])) <= cmp[1] * abs(hv - cmp[2])
            elif cmp[0] == "rise_upper":
                row["agree"] = cmp[3] * (hv - cmp[2]) <= sim - cmp[2] <= (1 + cmp[1]) * (hv - cmp[2])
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
                row["why"] = "over its limit (shown as a finding, not gated)"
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

# =============================================================================
# 5. Figures used by several circuits, and pieces of the outside world
#    Every figure is from b6/design/decisions.md (DEC section) or a datasheet, or ASSUMED (said so).
# =============================================================================
COUNT = 62.5e-9                 # DEC 6: TOP 639 at 16 MHz, one count 62.5 ns
F_PWM = 25e3                    # DEC 6: 25.0 kHz
DUTY_MIN = 2                    # DEC 6.1 / 13: the code writes 0 or >= 2 counts; mutants.py plants 1
RTH_JA = 50.0                   # DEC 4.5: NTMFS on 645 mm2 of drain copper, 50 C/W (Q3, Q4, Q5)
RTH_SMALL = 125.0               # DEC 4.4 / 13: Q1, Q2, Q6, Q7, Q8 at 125 C/W
RTH_D4 = 25.0                   # DEC 4.7: SB560 with 9.5 mm leads, 25 C/W
RTH_U11 = 50.0                  # DEC 2.3: LM2937 TO-263 on 600 mm2, 50 C/W
TJ_LIM = ("<=", 125.0, "DEC 13: Tj <= 125 C at 60 C air")
V_UV, V_FR = 12.24, 26.4        # DEC 4.2 / 5.1: UV supply 12 V +2 %; fridge 24 V +10 %
V_FR_NOM = 24.0
R_CABLE_UV, L_CABLE_UV = 0.042, 1e-6    # DEC 4.7: UV cable 1 uH and 42 mohm (not stated there either)
R_CABLE_FR, L_CABLE_FR = 0.1, 1e-6      # ASSUMED fridge supply cable
R_CABLE_SET, L_CABLE_SET = 0.04 + 0.03, 1e-6   # DEC 2.3: adapter cable 0.04 ohm + J1 contact 30 mohm; 1 uH ASSUMED
L_LEAD_UV = 5e-6                # DEC 4.7 / 6.1: UV lead taken as 5 uH (not stated)
L_LEAD_FR = 2e-6                # DEC 5.1 / 6.1: fridge lead taken as 2 uH (not stated)
L_LOOP = 20e-9                  # DEC 4.7: 20 nH of switching loop (not stated); split over Q5/Q8 source, D4/D8, C18/C23
V_UV_KNEE, N_UV_LED = 9.6, 3    # ASSUMED UV strip: 3 UV LEDs (3.2 V) per segment plus a resistor, segments in parallel
V_FR_KNEE, N_FR_LED = 19.2, 6   # ASSUMED fridge strip: 6 LEDs (3.2 V) per segment plus a resistor, no constant-current chips
C_MEGA_VIN = 47e-6              # DEC 2.1 (pick): the Mega's own capacitance on VIN
R_MEGA_PIN = 25.0               # ASSUMED ATmega2560 output resistance (VOL 0.9 V at 20 mA [DEC 7.3] is 45 ohm max)
VGS_TH_MIN_60 = 1.2 - 5e-3 * 35 # DS 1.2 V min at 25 C, -5 mV/C: 1.025 V at 60 C (hand 17.07)


def supply(w, tag, plus, minus, v, r=0.0, l=0.0):
    """A supply (DC volts or a SPICE waveform) with its cable resistance and inductance, plus on `plus`."""
    val = v if isinstance(v, str) else f"DC {v:.6g}"
    w.add(f"VW_{tag}", [f"~{tag}_s", minus], val)
    w.add(f"RW_{tag}", [f"~{tag}_s", f"~{tag}_r"], f"{max(r, 1e-6):.6g}")
    if l:
        w.add(f"LW_{tag}", [f"~{tag}_r", plus], f"{l:.6g}")
    else:
        w.add(f"RW_{tag}b", [f"~{tag}_r", plus], "1e-6")


def mega(w, vin_load=0.2, v5=5.0, cap=True):
    """The Mega: its 5 V rail as an ideal source (it absorbs the few mA our clamps put in, ASSUMED), its VIN pin
    load (A) and its 47 uF (DEC 2.1 pick)."""
    w.add("VW_M5", ["J16.5V", "0"], f"DC {v5:.6g}")
    if vin_load:
        w.add("BW_MVIN", ["J16.VIN", "0"], f"I={vin_load:.6g}*tanh(V({w.n('J16.VIN')})/0.5)", dc=False)
    if cap:
        w.add("CW_MVIN", ["J16.VIN", "~mvin_c"], f"{C_MEGA_VIN:.6g}", dc=False)
        w.add("RW_MVIN", ["~mvin_c", "0"], "0.05")


def mega_pin(w, spec, tag, state, v5=5.0):
    """A Mega pin: 'high' / 'low' (driven through R_MEGA_PIN), 'in' (input, 1 uA leakage into the node), or a waveform."""
    if state == "high":
        w.add(f"VW_P{tag}", [f"~p{tag}", "0"], f"DC {v5:.6g}")
        w.add(f"RW_P{tag}", [f"~p{tag}", spec], f"{R_MEGA_PIN}")
    elif state == "low":
        w.add(f"RW_P{tag}", [spec, "0"], f"{R_MEGA_PIN}")
    elif state == "in":
        w.add(f"IW_P{tag}", ["0", spec], "DC 1u", dc=False)
    else:
        w.add(f"VW_P{tag}", [f"~p{tag}", "0"], state)
        w.add(f"RW_P{tag}", [f"~p{tag}", spec], f"{R_MEGA_PIN}")


def pwm(counts, v=5.0, t0=2e-6, per=1 / F_PWM):
    on = counts * COUNT
    return f"PULSE(0 {v:.6g} {t0:.6g} 2n 2n {max(on - 2e-9, 1e-9):.6g} {per:.6g})"


def strip(w, tag, plus, minus, i_full, v_full, knee, n_led, lead_l, lead_r=0.0):
    """An LED strip as LED chains plus resistance (ASSUMED shape), drawing i_full at v_full across its plug, behind its
    lead (inductance lead_l). Lumped: one diode (n = 2 per LED) with the chains' knee, and one resistor."""
    nv = 2 * n_led * 0.025693
    i_s = i_full / math.exp(knee / nv)
    r = max((v_full - knee) / i_full - lead_r, 1e-3)
    w.lines.append(f".model DSTRIP_{tag} D(is={i_s:.6g} n={2 * n_led} rs=0 tnom=25)")
    w.add(f"LW_{tag}", [plus, f"~{tag}_l"], f"{lead_l:.6g}")
    w.add(f"RW_{tag}", [f"~{tag}_l", f"~{tag}_d"], f"{r + lead_r:.6g}")
    w.add(f"DW_{tag}", [f"~{tag}_d", minus], f"DSTRIP_{tag} temp=25")
    w.__dict__.setdefault("strip_r", {})[tag] = r + lead_r   # the strip is off the board: its curve does not follow .temp
    w.add(f"RW_{tag}_par", [f"~{tag}_l", minus], "100k")   # the strip's own leakage paths (ASSUMED), keeps nodes defined


def sfx_board(w, powered=True, tx="high", act="idle", ileak=None):
    """The Adafruit 2217 sound board (U2) as DEC 7.3 / 7.4 describe it: 3.3 V logic, 100k pull-ups on its inputs, TX push-pull
    (VOH 2.31 V at -1 mA [DEC 7.4], ASSUMED as 3.3 V behind 990 ohm), ACT with a 100k pull-up (DEC 7.4), and its supply
    load (ASSUMED 50 mA idle). powered=False: its 3.3 V rail at 0 V (still with the pull-ups to it)."""
    if powered:
        w.add("RW_SFXLOAD", ["U2.VIN", "U2.GND_1"], "100")
        w.add("BW_SFX33", ["~sfx33", "0"], f"V=min(3.3,max(V({w.n('U2.VIN')})-0.3,0))")
    else:
        w.add("VW_SFX33", ["~sfx33", "0"], "DC 0")
    for pin in ("RST", "UG", "VOL+", "VOL-", "T0", "T1", "T2"):
        w.add(f"RW_SFXPU_{pin.replace('+', 'P').replace('-', 'M')}", [f"U2.{pin}", "~sfx33"], "100k")
    if tx == "high":
        w.add("RW_SFXTX", ["U2.TX", "~sfx33"], "990")
    elif tx == "low":
        w.add("RW_SFXTX", ["U2.TX", "0"], "50")
    if act == "idle":
        w.add("RW_SFXACT", ["U2.ACT", "~sfx33"], "100k")
    elif act == "low":
        w.add("RW_SFXACT", ["U2.ACT", "0"], "50")


def para_uv(l=L_LOOP):
    """Switching-loop inductance (DEC 4.7: 20 nH, not stated), split over Q5's source, D4's cathode and C18."""
    return {("Q5", "S"): l / 2, ("D4", "K"): l / 4, ("C18", "1"): l / 4}


def para_fr(l=L_LOOP):
    return {("Q8", "S"): l / 2, ("D8", "K"): l / 4, ("C23", "1"): l / 4}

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


# =============================================================================
# 6. Circuits
# =============================================================================
def c0_models(R, nl):
    C = "0. Models against their own datasheet figures (models.lib)"
    ng = NgSpice.get()

    def op(lines, temp=25):
        return ng.run(["* model test"] + MODELS_TEXT.splitlines() + lines + [f".temp {temp}", ".op"])

    def tran(lines, tstop, step, temp=25):
        return ng.run(["* model test"] + MODELS_TEXT.splitlines() + lines + [f".temp {temp}", f".tran {step} {tstop} 0 {step}"], tstop)

    def rds(model, vgs, idd, temp=25):
        v = op([f"VG g 0 {vgs}", f"ID 0 d {idd}", f"M1 d g 0 {model} temp={temp}"], temp)
        return v["d"][0] / idd

    def vth(model, temp=25):
        return op(["ID 0 d 135u", "RDG d g 1", f"M1 d g 0 {model} temp={temp}"], temp)["g"][0]

    def vf(el, i, temp=25):
        return op([f"IF 0 a {i}", el], temp)["a"][0]

    def mosfet():
        N = "NTMFS5C628NL"
        R.check("M.01", C, "NTMFS5C628NL RDS(on) at VGS 10 V, ID 50 A, 25 C", rds(N, 10, 50), "ohm", None,
                hand_value=(2.4e-3, "DS max 2.4 mohm"), cmp=("two", 0.02, 0))
        R.check("M.02", C, "NTMFS5C628NL RDS(on) at VGS 4.5 V, ID 50 A, 25 C", rds(N, 4.5, 50), "ohm", None,
                hand_value=(3.3e-3, "DS max 3.3 mohm"), cmp=("two", 0.02, 0))
        for cid, t, k in (("M.03", 75, 1.23), ("M.04", 100, 1.38), ("M.05", 150, 1.78)):
            R.check(cid, C, f"RDS(on) at {t} C / at 25 C (VGS 10 V, 50 A)", rds(N, 10, 50, t) / rds(N, 10, 50), "x", None,
                    hand_value=(k, "DS Fig. 5"), cmp=("two", 0.05, 0))
        for cid, vg, i in (("M.06", 2.5, 25.0), ("M.07", 2.75, 50.0), ("M.08", 3.0, 100.0)):
            v = op([f"VG g 0 {vg}", "VD d 0 5", f"M1 d g 0 {N}"])
            R.check(cid, C, f"drain current at VGS {vg} V, VDS 5 V (transfer curve)", -v["vd#branch"][0], "A", None,
                    hand_value=(i, "DS Fig. 2 (typical, read off the graph)"), cmp=("two", 0.15, 0))
        R.check("M.09", C, "VGS(th) at 135 uA, VGS = VDS (typical card)", vth(N), "V", None,
                hand_value=(1.6, "DS 1.2 to 2.0 V"), cmp=("bracket", 1.2, 2.0))
        R.check("M.10", C, "VGS(th) at 135 uA, high-threshold card (the slow corner)", vth(N + "_HVT"), "V", None,
                hand_value=(2.0, "DS max 2.0 V"), cmp=("two", 0.03, 0))
        R.check("M.10L", C, "VGS(th) at 135 uA, low-threshold card (the fast corner)", vth(N + "_LVT"), "V", None,
                hand_value=(1.2, "DS min 1.2 V"), cmp=("two", 0.03, 0))
        R.check("M.11", C, "VGS(th) change from 25 C to 100 C", vth(N, 100) - vth(N), "V", None,
                hand_value=(-0.375, "DS -5.0 mV/C x 75 C"), cmp=("two", 0.20, 0))
        for cid, i, vv in (("M.12", 1.0, 0.67), ("M.13", 40.0, 0.79)):
            v = op([f"IS 0 s {i}", "VG g s 0", f"M1 0 g s {N}"])
            R.check(cid, C, f"body diode forward voltage at {i:g} A", v["s"][0], "V", None,
                    hand_value=(vv, "DS Fig. 10 (typical)"), cmp=("two", 0.03, 0))
        # gate charge as the datasheet's test: VDD 48 V, ID 50 A from a current source with a clamp diode, gate charged by 1 mA
        tr = tran([".model DCLAMP D(is=1e-12 n=1 rs=1m)", "VDD vdd 0 48", "IL vdd d 50", "DCL d vdd DCLAMP",
                   "IG 0 g PWL(0 0 1u 0 1.001u 1m)", "RGL g 0 1G", f"M1 d g 0 {N}"], 70e-6, "20n")
        t, vd, vg = tr["time"], tr["d"], tr["g"]
        t1 = cross(t, vd, vd[0] - 1.0, 1e-6, False)
        vp = None if t1 is None else vg[next(i for i in range(len(t)) if t[i] >= t1)]
        t2 = None if t1 is None else cross(t, vg, vp + 0.2, t1)       # the plateau ends when the gate moves on
        q = lambda tt: None if tt is None else (tt - 1.001e-6) * 1e-3
        R.check("M.14", C, "gate charge to the plateau, Qgs (48 V, 50 A)", q(t1), "C", None, hand_value=(12e-9, "DS Qgs 12 nC typ"),
                cmp=("two", 0.30, 0))
        R.check("M.15", C, "plateau charge, Qgd (drain leaves the clamp to the gate 0.2 V above its plateau)", None if None in (t1, t2) else (t2 - t1) * 1e-3, "C", None,
                hand_value=(4.5e-9, "DS Qgd 4.5 nC typ"), cmp=("two", 0.30, 0))
        R.check("M.16", C, "total gate charge to 4.5 V", q(cross(t, vg, 4.5, 1e-6)), "C", None, hand_value=(24e-9, "DS Qg 24 nC typ"),
                cmp=("two", 0.20, 0))
        R.check("M.17", C, "total gate charge to 10 V", q(cross(t, vg, 10.0, 1e-6)), "C", None, hand_value=(52e-9, "DS Qg 52 nC typ"),
                cmp=("two", 0.15, 0))
        k = next(i for i in range(len(t)) if t[i] > (t1 + t2) / 2) if None not in (t1, t2) else 0
        R.check("M.18", C, "gate plateau voltage at 50 A", vg[k] if k else None, "V", None, hand_value=(3.0, "DS Vgp 3.0 V typ"),
                cmp=("two", 0.15, 0))
        # output capacitance: drain ramped, gate tied to source
        tr = tran(["VD d 0 PWL(0 24.9 1u 25.1)", f"M1 d 0 0 {N}"], 1e-6, "10n")
        i = tr["vd#branch"]
        R.check("M.19", C, "Coss at VDS 25 V (gate to source)", -i[len(i) // 2] / 0.2e6, "F", None,
                hand_value=(1.7e-9, "DS Coss 1700 pF typ"), cmp=("two", 0.10, 0))
        tr = tran(["VG g 0 0", "VD d 0 PWL(0 0 26.4u 26.4)", f"M1 d g 0 {N}"], 26.4e-6, "20n")
        R.check("M.20", C, "charge through Crss as the drain rises 0 -> 26.4 V", abs(integrate(tr["time"], tr["vg#branch"])), "C",
                None, hand_value=(2.9e-9, "hand line 17.06: 2.9 nC through Crss to 26.4 V (its Fig. 7 fit)"), cmp=("two", 0.15, 0))

    def controller():
        base = ["VS vs 0 12", "CCAP vcap vs 0.47u", "CG gate src 4.7n", "RS src vs 1m"]
        # OV trip and release: OV pin ramped up then down slowly, controller already running (VCAP charged)
        tr = tran(base + ["VOV ov 0 PWL(0 1.0 1m 1.0 21m 1.4 41m 1.0)", "X1 vs 0 vs vcap gate src ov LM74502"], 41e-3, "2u")
        t, vg, vo = tr["time"], tr["gate"], tr["ov"]
        on = max(vg) * 0.5
        a, b = cross(t, vg, on, 1e-3, False), cross(t, vg, on, 21e-3, True)
        lv = lambda tt: None if tt is None else 1.0 + (0.4 * (tt - 1e-3) / 20e-3 if tt < 21e-3 else 0.4 - 0.4 * (tt - 21e-3) / 20e-3)
        R.check("M.30", C, "LM74502 OV rising threshold (typical card)", lv(a), "V", None, hand_value=(1.25, "DS VOVR 1.25 V typ"),
                cmp=("two", 0.01, 0))
        R.check("M.31", C, "LM74502 OV falling threshold (typical card)", lv(b), "V", None, hand_value=(1.143, "DS VOVF 1.143 V typ"),
                cmp=("two", 0.01, 0))
        R.check("M.32", C, "LM74502 GATE-SRC with the pump at rest", max(vg[:len(vg) // 40]) - 12.0, "V",
                ("<=", 15.0, "DS GATE-SRC abs max 15 V"), hand_value=(12.4, "DS pump turns off at VCAP-VS 12.4 V typ"),
                cmp=("two", 0.05, 0))
        # start-up: VCAP from 0, gate driver enabled after VCAP UVLO; then I_GATE into 4.7 nF
        tr = tran(["VS vs 0 PWL(0 0 1u 12)", "CCAP vcap vs 0.47u", "CG gate 0 4.7n", "VOV ov 0 0", "X1 vs 0 vs vcap gate 0 ov LM74502"],
                  20e-3, "2u")
        t, vg = tr["time"], tr["gate"]
        t0 = cross(t, vg, 0.1, 0.0)
        R.check("M.33", C, "LM74502 gate driver enable delay with 0.47 uF on VCAP", t0, "s", None,
                hand_value=(75e-6 + 0.47e-6 * 6.5 / 300e-6, "DS Eq. 1: 75 us + C x 6.5 V / 300 uA (the model leaves out the 75 us)"),
                cmp=("two", 0.05, 0))
        t5 = cross(t, vg, 5.0, 0.0)
        R.check("M.34", C, "LM74502 I_GATE: 4.7 nF charged 0.1 -> 5 V", None if None in (t0, t5) else 4.7e-9 * 4.9 / (t5 - t0), "A",
                None, hand_value=(60e-6, "DS I_GATE 60 uA typ"), cmp=("two", 0.03, 0))
        # OV turn-off: OV stepped above the trip with 4.7 nF on GATE-SRC at about 12 V
        tr = tran(base + ["VOV ov 0 PWL(0 1.0 2m 1.0 2.00001m 1.4)", "X1 vs 0 vs vcap gate src ov LM74502"], 2.01e-3, "5n")
        t, vg = tr["time"], tr["gate"]
        tf = cross(t, vg, 13.0, 2e-3, False)
        R.check("M.35", C, "LM74502 OV turn-off: OV step to gate below 1 V (4.7 nF)", None if tf is None else tf - 2e-3, "s",
                ("<=", 1e-6, "DS tOVP_OFF max 1 us"), hand_value=(0.6e-6, "DS tOVP_OFF 0.6 us typ"), cmp=("two", 0.5, 0))

    def others():
        v = op(["VDD vdd 0 12", "VA a 0 0", "IL vdd o 10m", "X1 vdd a 0 0 nc vdd o vdd UCC27524A"])
        R.check("M.40", C, "UCC27524A output pull-down at 10 mA (ROL)", v["o"][0] / 10e-3, "ohm", None, hand_value=(0.5, "DS ROL 0.5 ohm typ (D)"),
                cmp=("two", 0.03, 0))
        v = op(["VDD vdd 0 12", "VA a 0 5", "IL o 0 10m", "X1 vdd a 0 0 nc vdd o vdd UCC27524A"])
        R.check("M.41", C, "UCC27524A output pull-up at -10 mA (ROH)", (12 - v["o"][0]) / 10e-3, "ohm", None,
                hand_value=(5.0, "DS ROH 5 ohm typ (D, DC, PMOS only)"), cmp=("two", 0.03, 0))
        v = op(["VDD vdd 0 3.4", "VA a 0 0", "X1 vdd a 0 0 nc vdd o vdd UCC27524A"])
        R.check("M.44", C, "UCC27524A start-up current in UVLO (VDD 3.4 V, inputs low)", -v["vdd#branch"][0], "A", None,
                hand_value=(75e-6, "DS IDD(off) 75 uA typ (25-145), D package"), cmp=("two", 0.05, 0.0),
                note="added 2026-12-18 after circuit 9's first run (the model drew 0.7 mA in UVLO)")
        tr = tran(["VDD vdd 0 PWL(0 0 10m 6)", "VA a 0 5", "RL o 0 1k", "X1 vdd a 0 0 nc vdd o vdd UCC27524A"], 10e-3, "2u")
        t0 = cross(tr["time"], tr["o"], 1.0, 0.0)
        R.check("M.42", C, "UCC27524A UVLO start (VDD rising, input high)", None if t0 is None else 6 * t0 / 10e-3, "V", None,
                hand_value=(4.2, "DS VON 4.2 V typ (3.7 to 4.65)"), cmp=("two", 0.02, 0))
        tr = tran(["VDD vdd 0 12", "VA a 0 PULSE(0 5 100n 1n 1n 1u 2u)", "CL o 0 1.8n", "X1 vdd a 0 0 nc vdd o vdd UCC27524A"], 1.5e-6, "0.5n")
        t, vo = tr["time"], tr["o"]
        a, b = cross(t, vo, 2.4, 0), cross(t, vo, 9.6, 0)
        R.info("M.43", C, "UCC27524A rise 20-80 % into 1.8 nF with the DC ROH (DS tR 7 ns typ, 18 max: the model is SLOWER, "
               "since ROH is the PMOS alone; timing results are on the slow side)", None if None in (a, b) else b - a, "s")
        for cid, vin, rl, vexp, txt in (("M.50", 12.0, 40.0, 8.0, "LM2937-8 output at 12 V in, 0.2 A (vset 8.0)"),
                                        ("M.51", 8.0, 37.5, 7.5, "LM2937 in dropout: 8.0 V in, 0.2 A (DEC 2.3: 0.50 V)"),
                                        ("M.52", 8.0, 155.0, 7.75, "LM2937 in dropout: 8.0 V in, 50 mA (DS max 0.25 V)")):
            v = op([f"VIN vin 0 {vin}", f"RL o 0 {rl}", "X1 vin 0 o LM2937"])
            R.check(cid, C, txt, v["o"][0], "V", None, hand_value=(vexp, "DS / DEC 2.3"), cmp=("two", 0.005, 0))
        v = op(["VIN vin 0 12", "RL o 0 40", "X1 vin 0 o LM2937"])
        R.check("M.53", C, "LM2937 ground current at 0.2 A", -v["vin#branch"][0] - v["o"][0] / 40, "A", None,
                hand_value=(20e-3, "DS max 20 mA at full load (DEC 2.3 takes it)"), cmp=("two", 0.02, 0))
        v = op(["VIN vin 0 12", "RL o 0 10", "X1 vin 0 o OKI78SR5"])
        R.check("M.54", C, "OKI-78SR-5 output at 12 V in, 0.5 A", v["o"][0], "V", None, hand_value=(5.0, "DS nominal"), cmp=("two", 0.01, 0))
        a7, a36 = (op([f"VIN vin 0 {x}", "RL o 0 10", "X1 vin 0 o OKI78SR5"])["o"][0] for x in (7.5, 36))
        R.check("M.54L", C, "OKI-78SR-5 output change from 7.5 V to 36 V in (line regulation)", abs(a36 - a7) / 5.0, "x", None,
                hand_value=(0.0025 * 28.5 / 29, "DS line regulation 0.25 % over 7-36 V"), cmp=("two", 0.05, 0))
        R.check("M.60", C, "SB560 VF at 5 A", vf("D1 a 0 DSB560", 5.0), "V", None, hand_value=(0.65, "DS max 0.65 V"), cmp=("two", 0.02, 0))
        R.check("M.61", C, "SB560 VF at 13.5 A", vf("D1 a 0 DSB560", 13.5), "V", None,
                hand_value=(0.99, "DEC 4.7 line 0.45 + 0.04 I (not stated above 5 A)"), cmp=("two", 0.05, 0))
        R.check("M.62", C, "1N5819 VF at 0.1 A", vf("X1 a 0 D1N5819", 0.1), "V", None, hand_value=(0.34, "DS max (DEC 2.3)"),
                cmp=("two", 0.02, 0))
        R.check("M.63", C, "1N5819 VF at 1 A", vf("X1 a 0 D1N5819", 1.0), "V", None, hand_value=(0.60, "DS max (DEC 2.3)"),
                cmp=("two", 0.02, 0))
        R.check("M.64", C, "1N4148 VF at 10 mA", vf("X1 a 0 D1N4148", 10e-3), "V", ("<=", 1.0, "DS max 1.0 V"))
        R.check("M.65", C, "1N4148 VF at 28 uA", vf("X1 a 0 D1N4148", 28e-6), "V", None,
                hand_value=(0.43, "DS Fig. 2 typical, as DEC 7.3 reads it"), cmp=("two", 0.05, 0))
        for cid, i, vv in (("M.66", 1e-3, 0.32), ("M.67", 10e-3, 0.40)):
            R.check(cid, C, f"BAT85 VF at {fmt(i, 'A')}", vf("X1 a 0 BAT85", i), "V", None, hand_value=(vv, "DS max table"),
                    cmp=("two", 0.05, 0))
        R.check("M.68", C, "SMBJ28CA voltage at 1 mA (VBR)", vf("X1 a 0 SMBJ28CA", 1e-3), "V", None,
                hand_value=(34.4, "DEC: VBR 31.1 to 34.4 V (model at the maximum)"), cmp=("bracket", 31.1, 34.4 * 1.002))
        R.check("M.69", C, "SMBJ28CA clamp at 13.3 A (VC)", vf("X1 a 0 SMBJ28CA", 13.3), "V", None, hand_value=(45.4, "DEC: VC 45.4 V"),
                cmp=("two", 0.02, 0))
        R.check("M.70", C, "SMBJ28CA leakage at 28 V (VRWM)", -op(["VR a 0 28", "X1 a 0 SMBJ28CA"])["vr#branch"][0], "A",
                ("<=", 1e-6, "ASSUMED 1 uA at VRWM (typical SMBJ figure; no datasheet text read)"))
        v = op(["VCC vcc 0 4.5", "VA a 0 3.3", "IL y 0 8m", "X1 a y vcc 0 AHCT125_CH"])
        R.check("M.71", C, "74AHCT125 output HIGH at -8 mA, VCC 4.5 V", v["y"][0], "V", None, hand_value=(3.8, "DS VOH min"),
                cmp=("two", 0.01, 0))
        v = op(["VDD vdd 0 12", "VG g 0 1", "VA a 0 1", "IL vdd o 10m", "X1 vdd a g a nc vdd o vdd UCC27524A"])
        R.check("M.72", C, "a model's own gnd pin is connected: UCC27524A with its GND at 1 V, output LOW at 10 mA", v["o"][0], "V", None,
                hand_value=(1.005, "1 V + 10 mA x ROL 0.5 ohm"), cmp=("two", 0.01, 0),
                note="it read 5 mV until 2026-12-18: ngspice joined every pin named gnd to node 0")

    guarded(R, "M.a", C, mosfet)
    guarded(R, "M.b", C, controller)
    guarded(R, "M.c", C, others)


# ---- circuits 1-3: the three inputs (LM74502 + two NTMFS back to back), built the same way --------------------------
INPUTS = {
    # tag: jack, controller, input FET, output FET, divider top/bottom, dv/dt cap, gate/src/input/output nets, ground net
    "SETUP": dict(jack="J1", u="U8", qin="Q1", qout="Q2", rt="R1", rb="R2", cdv="C32", gate="GATE_S", src="SRC_S",
                  vin="VIN_SETUP_F", vout="VIN_PROT", dvdt="DVDT_S", gnd="GND", fuse="F1"),
    "UV": dict(jack="J2", u="U9", qin="Q3", qout="Q4", rt="R6", rb="R7", cdv="C14", gate="GATE_UV", src="SRC_UV",
               vin="UV_IN_F", vout="UV_12V", dvdt="DVDT_UV", gnd="PGND_UV", fuse="F2"),
    "FRIDGE": dict(jack="J3", u="U10", qin="Q6", qout="Q7", rt="R12", rb="R13", cdv="C33", gate="GATE_FR", src="SRC_FR",
                   vin="FR_IN_F", vout="FR_24V", dvdt="DVDT_FR", gnd="PGND_FR", fuse="F3"),
}
SPREAD = 0.0135                 # hand 1.01: 1 % tolerance + 100 ppm/K x 35 K
OV_CORNERS = {"min": dict(ovr=1.165, ovf=1.063, iov=12e-9, kt=1 - SPREAD, kb=1 + SPREAD),
              "typ": dict(ovr=1.25, ovf=1.143, iov=50e-9, kt=1.0, kb=1.0),
              "max": dict(ovr=1.333, ovf=1.222, iov=110e-9, kt=1 + SPREAD, kb=1 - SPREAD)}
SOA = ((0.5e-3, 858.0), (10e-3, 117.0))   # hand 4.25 / 4.35: Fig. 11 at 13 V, 500 us and 10 ms lines (readings)


def soa_power(t):
    """Fig. 11 single-pulse power allowed for a pulse of length t (log-log between the two readings; flat below 500 us)."""
    (t0, p0), (t1, p1) = SOA
    if t <= t0:
        return p0
    return math.exp(math.log(p0) + (math.log(p1) - math.log(p0)) * (math.log(t) - math.log(t0)) / (math.log(t1) - math.log(t0)))


def input_world(nl, tag, v, r=None, l=None, mega_load=0.0, loads=None, extra=None):
    d = INPUTS[tag]
    w = World(nl)
    rr = {"SETUP": R_CABLE_SET, "UV": R_CABLE_UV, "FRIDGE": R_CABLE_FR}[tag] if r is None else r
    ll = {"SETUP": L_CABLE_SET, "UV": L_CABLE_UV, "FRIDGE": L_CABLE_FR}[tag] if l is None else l
    supply(w, "IN", f"{d['jack']}.centre", f"{d['jack']}.sleeve", v, rr, ll)
    if tag == "SETUP":
        mega(w, vin_load=mega_load)
    for name, (a, b, amps) in (loads or {}).items():
        w.add(f"BW_{name}", [a, b], f"I={amps:.6g}*tanh(V({w.n(a)},{w.n(b)})/0.5)", dc=False)
    if extra:
        extra(w)
    return w


def corner_params(tag, corner, ig=None):
    d, c = INPUTS[tag], OV_CORNERS[corner]
    ip = {d["u"]: f"ovr={c['ovr']} ovf={c['ovf']} iov={c['iov']:.4g}" + (f" ig={ig:.4g}" if ig else "")}
    return ip, {d["rt"]: c["kt"], d["rb"]: c["kb"]}


def c_input(R, nl, tag, cnum, hid):
    d = INPUTS[tag]
    C = f"{cnum}. {tag} input: {d['jack']} -> {d['fuse']} -> {d['u']} (LM74502) driving {d['qin']} + {d['qout']} -> {d['vout']}"
    pre = f"{cnum}."
    vnom = {"SETUP": 12.24, "UV": V_UV, "FRIDGE": V_FR}[tag]

    def window():
        hi = {"SETUP": 18.5, "UV": 18.5, "FRIDGE": 38.0}[tag]
        lo = {"SETUP": 12.0, "UV": 12.0, "FRIDGE": 26.0}[tag]
        for k, corner in enumerate(("min", "typ", "max")):
            ip, sc = corner_params(tag, corner)
            wave = f"PWL(0 {lo} 15m {lo} 75m {hi} 135m {lo})"
            s = simulate(nl, f"{tag} OV window {corner}", input_world(nl, tag, wave), ".tran 20u 135m 0 20u", tstop=135e-3,
                         iparams=ip, scale=sc)
            t, vi = s.t(), s.net(d["vin"])
            o = s._get(f"x{d['u'].lower()}.o")            # the controller's own OV comparator state (models.lib LM74502)
            a, b = cross(t, o, 0.5, 16e-3, True), None
            if a is not None:
                b = cross(t, o, 0.5, a + 1e-3, False)
            at = lambda tt: None if tt is None else vi[next(i for i in range(len(t)) if t[i] >= tt)]
            R.check(f"{pre}{1 + k:02d}", C, f"over-voltage trip, input rising ({corner} corner: LM74502 {corner}, divider {corner})",
                    at(a), "V", (">=", 12.6, "DEC 13: must pass the 9 V adapter's 12.6 V clamp") if tag != "FRIDGE" else
                    (">=", 26.4, "DEC 13: must pass 26.4 V"), f"{hid[0]}.{4 + k + (1 if tag != 'FRIDGE' else 0):02d}"
                    if tag == "SETUP" else f"{hid[0]}.{(1 if tag == 'UV' else 4) + k:02d}", DC_RD, guard=["trip"])
            R.check(f"{pre}{4 + k:02d}", C, f"over-voltage release, input falling ({corner} corner)", at(b), "V",
                    (">=", 12.75, "DEC 13: release >= 12.75 V (above 12.24 V)") if tag != "FRIDGE" else (">=", 27.45, "DEC 13: release >= 27.45 V"),
                    f"{hid[0]}.{8 + k:02d}" if tag == "SETUP" else f"{hid[0]}.{(4 if tag == 'UV' else 7) + k:02d}", DC_RD, guard=["release"],
                    note="read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor")
            if corner == "max":
                R.check(f"{pre}07", C, "highest input during the window run (the ramp's top): the cut-off has acted below it",
                        at(a), "V", ("<=", 21.6 if tag != "FRIDGE" else hi, "DEC 13: must block >= 21.6 V" if tag != "FRIDGE"
                                     else "the run's top (DEC 5.2: D3 may clamp first, hand 3.15)"))

    def inrush():
        for k, (ig, v, hid_i, hid_r) in enumerate(((60e-6, vnom, hid[1], hid[2]), (77e-6, vnom, hid[3], None))):
            ip, sc = corner_params(tag, "typ", ig)
            if tag == "SETUP":
                ip.update({"U3": "vmin=99", "U5": "vmin=99"})     # held off: their own start-up is not stated (see 1.13)
            wave = f"PWL(0 0 10u {v})"
            stop = {"SETUP": 20e-3, "UV": 75e-3, "FRIDGE": 40e-3}[tag]
            s = simulate(nl, f"{tag} first plug-in, I_GATE {ig * 1e6:.0f} uA", input_world(nl, tag, wave), f".tran 5u {stop} 0 5u",
                         tstop=stop, iparams=ip, scale=sc, sense=[(d["qout"], "D")])
            t, i, vo = s.t(), s.isense(d["qout"], "D"), s.net(d["vout"])
            ipk = max(-x for tt, x in zip(t, i) if tt > 0.2e-3)        # out of Q_out's drain into the output (after the input-cap spike)
            lim = {"SETUP": 1.0, "UV": 1.5, "FRIDGE": 1.0}[tag]
            R.check(f"{pre}{10 + 2 * k:02d}", C, f"first plug-in at {v:g} V, I_GATE {ig * 1e6:.0f} uA: highest current into the output",
                    ipk, "A", ("<=", lim, f"DEC 13: inrush <= {lim:g} A on the first plug-in"), hid_i, TRAN_RC, guard=["inrush"])
            if hid_r:
                vf = vo[-1]
                a, b = cross(t, vo, 0.05 * vf, 0), cross(t, vo, 0.95 * vf, 0)
                R.check(f"{pre}{11 + 2 * k:02d}", C, f"first plug-in at {v:g} V: output ramp time (5-95 % / 0.9)",
                        None if None in (a, b) else (b - a) / 0.9, "s", None, hid_r, TRAN_RC, guard=["ramp"])

        if tag == "SETUP":
            # U3 and U5 charge C6 (470 uF) and C8 (220 uF) at their current-limit inception (DS 2.50 / 3.50 / 5.00 A); the DS
            # states no soft start or start-up time. The source here is ideal (input_world: no supply limit), so nothing clips it.
            for cid, ilim in ((f"{pre}13", 2.5), (f"{pre}13b", 5.0)):
                ip, sc = corner_params(tag, "typ")
                ip.update({"U3": f"ilim={ilim:g}", "U5": f"ilim={ilim:g}"})
                s = simulate(nl, f"SETUP first plug-in, OKIs starting at once, limit {ilim:g} A", input_world(nl, tag, f"PWL(0 0 10u {vnom})"),
                             ".tran 5u 20m 0 5u", tstop=20e-3, iparams=ip, scale=sc, sense=[(d["qout"], "D")])
                t, i = s.t(), [-x for x in s.isense(d["qout"], "D")]
                vp = s.net("VIN_PROT")
                k7 = next((k for k in range(len(t)) if vp[k] >= 7.0), None)
                above = [tt for tt, x in zip(t, i) if x > 1.0 and tt > 0.2e-3]
                R.info(cid, C, f"first plug-in with U3 and U5 starting at once into C6 / C8 at their {ilim:g} A current-limit inception "
                       f"(DS {'typical' if ilim < 3 else 'maximum'}; no soft start is stated): highest current into VIN_PROT",
                       max(x for tt, x in zip(t, i) if tt > 0.2e-3), "A", ("<=", 1.0, "DEC 13 inrush limit (written for C_OUT alone)"),
                       note=f"over 1 A for {fmt(above[-1] - above[0] if above else 0.0, 's')}; ideal {vnom:g} V source (no supply limit); "
                            f"VIN_PROT lowest once past 7 V: {fmt(min(vp[k7:]) if k7 is not None else 0.0, 'V')} (the modules' 7 V "
                            "minimum: the model's turn-on edge holds it there). Bench check: S9 on its lowest mains, scope VIN_PROT, +5V and +5V_SFX "
                            "at plug-in; 9.01d/e run it from S9 held at 2.2 A with no adapter capacitor")

    def replug():
        v = vnom
        ip, sc = corner_params(tag, "typ")
        cout = {"SETUP": 214e-6, "UV": 3.0047e-3, "FRIDGE": 221e-6}[tag]
        s = simulate(nl, f"{tag} re-plug, dv/dt capacitor still charged", input_world(nl, tag, f"PWL(0 0 10u {v})"),
                     ".tran 2u 30m 0 2u", tstop=30e-3, iparams=ip, scale=sc, sense=[(d["qin"], "D"), (d["fuse"], "1")],
                     ic={d["dvdt"]: v - 0.3})
        t, i, vd, vs_ = s.t(), s.isense(d["qin"], "D"), s.net(d["vin"]), s.net(d["src"])
        p = [(a - b) * c for a, b, c in zip(vd, vs_, i)]
        e = integrate(t, p)
        pk = max(p)
        above = [tt for tt, pp in zip(t, p) if pp > 0.1 * pk]
        dur = (above[-1] - above[0]) if above else 0.0
        R.check(f"{pre}14", C, f"re-plug at {v:g} V with the output empty and the dv/dt capacitor charged: energy in {d['qin']}",
                e, "J", ("<=", 0.5 * cout * v * v, f"DEC 13: <= 1/2 C V^2 = {fmt(0.5 * cout * v * v, 'J')}"),
                note=f"peak {fmt(pk, 'W')}, {fmt(dur, 's')} above 10 % of the peak")
        R.check(f"{pre}15", C, f"re-plug: {d['qin']} average power over that pulse, against Fig. 11's line for its length",
                e / dur if dur else None, "W", ("<=", soa_power(dur) if dur else 0.0,
                                                 f"DS Fig. 11 (hand 4.25 / 4.35 readings) at {fmt(dur, 's')}"))
        if tag == "UV":
            i2t = integrate(t, [x * x for x in s.isense(d["fuse"], "1")])
            R.check(f"{pre}16", C, "re-plug: F2 I2t", i2t, "A2s", ("<=", 60.0, "DS ATOF 7.5 A melting I2t 60 A2s (DEC 4.3)"),
                    "4.26", ("upper", 0.25, 0.0), guard=["I2t"],
                    note="hand: V^2 C / (2 R) with 2 x 42 mohm; the simulation adds F2, the FETs and the 1 uH")

    for fn in (window, inrush, replug):
        R.floating(f"{pre}F{fn.__name__[0]}", C, guarded(R, f"{pre}E{fn.__name__[0]}", C, fn))


def c1_setup(R, nl):
    c_input(R, nl, "SETUP", 1, ("1", "4.03", "4.07", "4.04"))


def c2_uv_in(R, nl):
    c_input(R, nl, "UV", 2, ("2", "4.13", "4.15", "4.14"))


def c3_fr_in(R, nl):
    c_input(R, nl, "FRIDGE", 3, ("3", "4.29", "4.31", "4.30"))


# ---- circuits 4 and 5: the UV and fridge switches under 25 kHz PWM ----------------------------------------------------
# The switching runs stop the walk over the board at V8_REG (U7's supply stands in for U11: an ideal VDD source with
# U11's 20 mohm, at the VDD corner asked) and at the other channel's driver output. Circuit 1 checks U11 itself.
C_RATING = 2.548                # hand 12.37: Panasonic FR 1000 uF 35 V, 2.6 A x 0.98 at 25 kHz (quoted)
C22_RATING = 0.41               # DEC 13: C22 0.41 A rms at 1 A (its stated limit)
R_PATH_UV = 0.062               # ASSUMED for the strip's calibration only: cable 42 + F2 10.9 + Q3, Q4, Q5 about 9 mohm
R_PATH_FR = 0.36                # ASSUMED for the fridge strip's calibration: cable 0.1 + F3 0.11 + F4 0.11 + FETs
I_FR = 1.5                      # DEC 4.4 / 13: Q8 at 1.5 A (the fridge strip; DEC 5: about 1 A)
L_LEAD_SHORT = 0.5e-6           # ASSUMED short UV lead: the strip current is then nearly the square wave the hand lines take
DUTIES = (0.1, 0.3, 0.5, 0.7, 0.9, 0.97)
DUTY_TXT = "0.1, 0.3, 0.5, 0.7, 0.9, 0.97"
V_FR_SW_FULL = V_FR - R_PATH_FR * I_FR


def switch_world(nl, ch, i_full, wave, vdd=7.6, lead_l=None, v_in=None, cable=True, plug=None):
    """One channel's path with its supply on J2 (UV) or J3 (fridge), the strip on J7 or J12 behind its lead, U7 on an ideal
    VDD, and the Mega pin driving the channel (wave: 'low', 'high' or a SPICE waveform). The other channel's pin is low.
    plug: a SPICE waveform for the fridge supply instead of its DC voltage."""
    if ch == "UV":
        w = World(nl, stop={"V8_REG", "FR_DRV_OUT"})
        v = V_UV if v_in is None else v_in
        supply(w, "UV", "J2.centre", "J2.sleeve", v, R_CABLE_UV if cable else 0, L_CABLE_UV if cable else 0)
        if i_full:
            strip(w, "UVS", "J7.centre", "J7.sleeve", i_full, v - R_PATH_UV * i_full, V_UV_KNEE, N_UV_LED,
                  L_LEAD_UV if lead_l is None else lead_l)
        mega_pin(w, "J14.D6", "UV", wave)
        mega_pin(w, "J14.D7", "FR", "low")
    else:
        w = World(nl, stop={"V8_REG", "UV_DRV_OUT"})
        v = V_FR if v_in is None else v_in
        supply(w, "FR", "J3.centre", "J3.sleeve", plug or v, R_CABLE_FR if cable else 0, L_CABLE_FR if cable else 0)
        if i_full:
            strip(w, "FRS", "J12.centre", "J12.sleeve", i_full, v - R_PATH_FR * i_full, V_FR_KNEE, N_FR_LED,
                  L_LEAD_FR if lead_l is None else lead_l)
        mega_pin(w, "J14.D7", "FR", wave)
        mega_pin(w, "J14.D6", "UV", "low")
    w.add("VW_V8", ["~v8", "0"], f"DC {vdd:.6g}")
    w.add("RW_V8", ["~v8", "U7.VDD"], "0.02")
    return w


def periods_avg(t, y, t0, t1):
    return integrate(t, y, t0, t1) / (t1 - t0)


def rms_ac(t, y, t0, t1):
    m = periods_avg(t, y, t0, t1)
    return math.sqrt(max(periods_avg(t, [(v - m) ** 2 for v in y], t0, t1), 0.0))


def at_time(t, y, tt):
    return y[min(range(len(t)), key=lambda k: abs(t[k] - tt))]


SW = {"UV": dict(q="Q5", d="D4", qin="Q3", qout="Q4", caps=("C15", "C16", "C17"), sw="UV_SW", rail="UV_12V", pg="PGND_UV",
                 inn="UV_IN_F", src="SRC_UV", ov="OV_UV", gate="UV_GATE", u="xu9", lead="LW_UVS", cab="LW_UV", rth_d=RTH_D4,
                 rth_q=RTH_JA, para=para_uv),
      "FR": dict(q="Q8", d="D8", qin="Q6", qout="Q7", caps=("C22",), sw="FR_SW", rail="FR_24V", pg="PGND_FR",
                 inn="FR_IN_F", src="SRC_FR", ov="OV_FR", gate="FR_GATE", u="xu10", lead="LW_FRS", cab="LW_FR",
                 rth_d=RTH_D4, rth_q=RTH_SMALL, para=para_fr)}


def pwm_run(nl, ch, i_full, duty, t_air, tj, vdd=7.6, n_per=12, n_avg=4, lead_l=None, fine=False, para=True, counts=None):
    """One PWM run, every junction at its given temperature; averages over the last n_avg periods."""
    c = SW[ch]
    per = 1 / F_PWM
    stop = n_per * per
    n = counts if counts is not None else round(duty * 640)
    wave = "high" if n >= 640 else ("low" if n <= 0 else pwm(n))
    ip = {c["q"]: f"temp={tj['q']:.2f}", c["qin"]: f"temp={tj['qin']:.2f}", c["qout"]: f"temp={tj['qin']:.2f}",
          c["d"]: f"temp={tj['d']:.2f}"}
    dfit = nl["parts"][c["d"]].get("fitted", True) is not False      # a planted fault may remove the freewheel diode
    sense = [(c["q"], "D")] + ([(c["d"], "A")] if dfit else []) + [(x, "1") for x in c["caps"]]
    pre = "UV" if ch == "UV" else "FR"
    # a starting guess for the operating point: the input controller on (its charge pump up). Without it the operating
    # point can land on a second, non-physical solution with the pump down and Q_in half on (seen once at 50 C air).
    guess = op_guess(ch)
    w = switch_world(nl, ch, i_full, wave, vdd, lead_l)
    s = simulate(nl, f"{ch} PWM {i_full:g} A, {n} counts, Tj {tj['q']:.0f} C", w,
                 f".tran 1n {stop:.6g} 0 {'5n' if fine else '100n'}", tstop=stop, iparams=ip, sense=sense, temp=t_air,
                 para=c["para"]() if para else None, opts=OPTS_POWER, nodeset=guess)
    g_on = min(a - b for a, b in zip(s.net(f"GATE_{pre}"), s.net(f"SRC_{pre}")))
    if g_on < 5.0:
        raise SimError(f"{ch} input controller not fully on during the PWM run (lowest GATE-SRC {g_on:.2f} V): a wrong operating point")
    t = s.t()
    t0, t1 = stop - n_avg * per, stop
    v = {k: s.net(c[k]) for k in ("sw", "rail", "pg", "inn", "src", "ov", "gate")}
    iq, idd = s.isense(c["q"], "D"), (s.isense(c["d"], "A") if dfit else [0.0] * len(t))
    icab = s.i(c["cab"])
    il = s.i(c["lead"]) if i_full else [0.0] * len(t)
    tag = "UVS" if ch == "UV" else "FRS"
    led = periods_avg(t, [(a - b) / w.strip_r[tag] for a, b in zip(s.w(f"{tag}_l"), s.w(f"{tag}_d"))], t0, t1) if i_full else 0.0
    win = [k for k in range(len(t)) if t[k] >= t0]
    pq = periods_avg(t, [(a - b) * i for a, b, i in zip(v["sw"], v["pg"], iq)], t0, t1)
    pd = periods_avg(t, [(a - b) * i for a, b, i in zip(v["sw"], v["rail"], idd)], t0, t1)
    # Q_in / Q_out carry the cable current (their small input capacitors aside): I^2 x Rds from their own VDS
    pin = periods_avg(t, [(a - b) * i for a, b, i in zip(v["inn"], v["src"], icab)], t0, t1)
    pout = periods_avg(t, [(a - b) * i for a, b, i in zip(v["rail"], v["src"], icab)], t0, t1)
    icaps = [s.isense(x, "1") for x in c["caps"]]
    return dict(s=s, t=t, t0=t0, t1=t1, pq=pq, pd=pd, pin=abs(pin), pout=abs(pout),
                id_avg=periods_avg(t, idd, t0, t1), ic_each=rms_ac(t, icaps[0], t0, t1),
                ic_all=rms_ac(t, [sum(x) for x in zip(*icaps)], t0, t1), icab=rms_ac(t, icab, t0, t1),
                light=periods_avg(t, il, t0, t1), il=il, led=led,
                vsw_pk=max(v["sw"][k] - v["pg"][k] for k in win), ov_pk=max(v["ov"][k] - v["pg"][k] for k in win),
                ov_state=max(s._get(c["u"] + ".o")), vgs_pk=max(v["gate"][k] - v["pg"][k] for k in win),
                rail=[v["rail"][k] - v["pg"][k] for k in win])


def pwm_heat(nl, ch, i_full, duty, t_air, passes=2, **kw):
    """Losses stepped in Python: run at a guessed Tj, set each junction from Tj = Tair + RthJA x P, run again."""
    c = SW[ch]
    tj = {"q": t_air + 15, "qin": t_air + 10, "d": t_air + 10}
    for _ in range(passes):
        r = pwm_run(nl, ch, i_full, duty, t_air, tj, **kw)
        tj = {"q": t_air + c["rth_q"] * r["pq"], "qin": t_air + c["rth_q"] * max(r["pin"], r["pout"]),
              "d": t_air + c["rth_d"] * r["pd"]}
    r["tj"] = tj
    return r


def input_fets_dc(R, nl, ch, C, cid0, cases):
    """Q_in / Q_out continuous (a DC operating point with the strip fully on), self-heated by iteration in 60 C air."""
    c = SW[ch]
    for k, (i_full, hid, guard) in enumerate(cases):
        mk = lambda ip, i_full=i_full: simulate(nl, f"{ch} {i_full:g} A continuous", switch_world(nl, ch, i_full, "high"), ".op",
                                                 iparams=ip, sense=[(c["qin"], "D"), (c["qout"], "D"), (c["q"], "D")], temp=60.0,
                                                 opts=OPTS_POWER)
        s, th = thermal(nl, mk, [c["qin"], c["qout"]], 60.0, rth=c["rth_q"])
        R.info(f"{cid0}.{1 + 2 * k:02d}", C, f"{i_full:g} A setting, continuous: strip current (the strip model's calibration)",
               abs(s.isense(c["q"], "D")), "A")
        R.check(f"{cid0}.{2 + 2 * k:02d}", C, f"{i_full:g} A continuous, 60 C air: {c['qin']} junction ({c['qout']} the same)",
                max(th[c["qin"]][1], th[c["qout"]][1]), "C", TJ_LIM, hid, ("rise", 0.30, 60.0), guard=guard)


def c4_uv_switch(R, nl):
    C = "4. UV switch: D6 -> R17 -> U7 A -> R9 -> Q5; D4 freewheel; C15-C18; UV strip + lead on J7; UV supply on J2"
    res = {}
    worst = {}

    def dc():
        for k, (i_full, h60, h50) in enumerate(((8.0, "10.39", "10.38"), (10.1, "10.47", "10.46"), (13.5, "10.53", "10.52"))):
            for t_air, hid in ((60.0, h60), (50.0, h50)):
                mk = lambda ip, i_full=i_full, t_air=t_air: simulate(
                    nl, f"UV {i_full:g} A continuous, {t_air:g} C air", switch_world(nl, "UV", i_full, "high"), ".op", iparams=ip,
                    sense=[("Q3", "D"), ("Q4", "D"), ("Q5", "D")], temp=t_air, opts=OPTS_POWER)
                s, th = thermal(nl, mk, ["Q3", "Q4"], t_air, rth=RTH_JA)
                if t_air == 60.0:
                    R.info(f"4.{1 + 3 * k:02d}", C, f"{i_full:g} A setting, continuous: strip current (the strip model's calibration)",
                           abs(s.isense("Q5", "D")), "A")
                R.check(f"4.{(2 if t_air == 60 else 3) + 3 * k:02d}", C,
                        f"{i_full:g} A continuous, {t_air:g} C air: Q3 junction (Q4 the same)", max(th["Q3"][1], th["Q4"][1]), "C",
                        TJ_LIM, hid, ("rise", 0.30, t_air), guard=[f"{i_full:g} A", f"{t_air:g} C"],
                        note="conduction only, Rds at its own Tj (self-heated)")

    def sweep():
        for lead in (L_LEAD_SHORT, L_LEAD_UV):
            for duty in DUTIES:
                r = pwm_heat(nl, "UV", 8.0, duty, 60.0, lead_l=lead)
                for key, val in (("pq", r["pq"]), ("tq", r["tj"]["q"]), ("pd", r["pd"]), ("td", r["tj"]["d"]), ("id", r["id_avg"])):
                    if val > worst.get((lead, key), (-1e9, 0))[0]:
                        worst[(lead, key)] = (val, duty)
        S, L5 = L_LEAD_SHORT, L_LEAD_UV
        dn = lambda lead, key: f"worst at duty {worst[(lead, key)][1]} of {DUTY_TXT} (each self-heated, 2 passes)"
        R.check("4.10", C, f"8 A strip, {S * 1e6:g} uH lead (square current), 25 kHz, any duty, 60 C air: highest Q5 junction",
                worst[(S, "tq")][0], "C", TJ_LIM, "10.44", ("rise_upper", 0.30, 60.0, 0.3), guard=["Q5 at 8 A", "60 C"],
                note=dn(S, "tq") + "; the hand line takes full conduction plus both edges at picked times")
        R.info("4.11", C, f"8 A, {S * 1e6:g} uH lead, any duty: highest Q5 loss (conduction + switching)", worst[(S, "pq")][0], "W",
               note=dn(S, "pq") + "; hand 10.40: 348.7 mW at 50 C air")
        R.check("4.12", C, f"8 A strip, {L5 * 1e6:g} uH lead, any duty, 60 C air: highest Q5 junction", worst[(L5, "tq")][0], "C",
                TJ_LIM, note=dn(L5, "tq"))
        lead_d = max((S, L5), key=lambda l: worst[(l, "td")][0])
        R.check("4.13", C, "8 A strip, either lead, any duty, 60 C air: highest D4 junction", worst[(lead_d, "td")][0], "C", TJ_LIM,
                "12.11", ("rise_upper", 0.30, 60.0, 0.2), guard=["D4 at 8 A", "60 C"],
                note=dn(lead_d, "td") + f", lead {lead_d * 1e6:g} uH; the hand line decays the full 8 A through 5 uH (an upper bound)")
        R.check("4.14", C, "8 A, either lead, any duty: highest D4 loss", max(worst[(S, "pd")][0], worst[(L5, "pd")][0]), "W", None,
                "12.09", ("upper", 0.30, 0.2), guard=["D4 at 8 A", "loss"])
        R.check("4.15", C, "8 A, either lead, any duty: highest D4 average current", max(worst[(S, "id")][0], worst[(L5, "id")][0]), "A",
                ("<=", 5.0, "DS SB560 5 A average"), "12.08", ("upper", 0.30, 0.2), guard=["D4 at 8 A", "average current"])
        # 50 C air: the worst duty found at 60 C, run again
        rq = pwm_heat(nl, "UV", 8.0, worst[(S, "tq")][1], 50.0, lead_l=S)
        R.check("4.16", C, f"8 A, {S * 1e6:g} uH lead, 50 C air, at that worst duty: Q5 junction", rq["tj"]["q"], "C", TJ_LIM, "10.43",
                ("rise_upper", 0.30, 50.0, 0.3), guard=["Q5 at 8 A", "50 C"])
        rd = pwm_heat(nl, "UV", 8.0, worst[(lead_d, "td")][1], 50.0, lead_l=lead_d)
        R.check("4.17", C, "8 A, 50 C air, at D4's worst duty and lead: D4 junction", rd["tj"]["d"], "C", TJ_LIM, "12.10",
                ("rise_upper", 0.30, 50.0, 0.2), guard=["D4 at 8 A", "50 C"])

    def heavy():
        S, L5 = L_LEAD_SHORT, L_LEAD_UV
        dd = worst[(L5, "td")][1] if (L5, "td") in worst else 0.97
        for k, (i_full, hq60, hq50, hd60) in enumerate(((10.1, "10.50", "10.49", "12.16"), (13.5, "10.56", "10.55", "12.21"))):
            b = 20 + 5 * k
            for j, (t_air, hq) in enumerate(((60.0, hq60), (50.0, hq50))):
                r = pwm_heat(nl, "UV", i_full, 0.97, t_air, lead_l=S)
                R.check(f"4.{b + j}", C, f"{i_full:g} A strip, {S * 1e6:g} uH lead, duty 0.97 (25 kHz), {t_air:g} C air: Q5 junction",
                        r["tj"]["q"], "C", TJ_LIM, hq, ("rise_upper", 0.30, t_air, 0.3), guard=[f"{i_full:g} A", f"{t_air:g} C"])
            r5 = pwm_heat(nl, "UV", i_full, 0.97, 60.0, lead_l=L5)
            R.check(f"4.{b + 2}", C, f"{i_full:g} A strip, {L5 * 1e6:g} uH lead, duty 0.97, 60 C air: Q5 junction", r5["tj"]["q"], "C",
                    TJ_LIM)
            rd = max((pwm_heat(nl, "UV", i_full, d, 60.0, lead_l=L5) for d in sorted({0.5, dd})), key=lambda x: x["tj"]["d"])
            R.check(f"4.{b + 3}", C, f"{i_full:g} A strip, {L5 * 1e6:g} uH lead, duty 0.5 and {dd}, 60 C air: highest D4 junction",
                    rd["tj"]["d"], "C", TJ_LIM, hd60, ("rise_upper", 0.30, 60.0, 0.2), guard=[f"D4 at {i_full:g} A", "60 C"])
            R.check(f"4.{b + 4}", C, f"{i_full:g} A, {L5 * 1e6:g} uH lead, those duties: D4 average current", rd["id_avg"], "A",
                    ("<=", 5.0, "DS SB560 5 A average"))

    def ripple():
        S = L_LEAD_SHORT
        for k, (i_full, hid, lim) in enumerate(((8.0, "12.42", 0.8), (10.1, "12.45", 1.0), (13.5, "12.48", 1.0))):
            r = pwm_heat(nl, "UV", i_full, 0.5, 60.0, lead_l=S, passes=1)
            res[i_full] = r
            R.check(f"4.{30 + k}", C, f"{i_full:g} A strip, {S * 1e6:g} uH lead, duty 0.5, 25 kHz: ripple current in C15 (each of "
                    f"C15-C17)", r["ic_each"], "A", ("<=", lim * C_RATING, f"DEC 13: <= {lim * 100:.0f} % of {C_RATING} A (hand 12.37)"),
                    hid, ("two", 0.20, 0.0), guard=["per capacitor"])
        r = res[8.0]
        R.check("4.33", C, "8 A, duty 0.5: ripple current in C15-C17 together", r["ic_all"], "A", None, "12.34", ("two", 0.20, 0.0),
                guard=["bulk capacitors", "25kHz"])
        R.check("4.34", C, "8 A, duty 0.5: ripple current in the UV supply cable", r["icab"], "A", None, "12.35", ("two", 0.50, 0.0),
                guard=["supply cable", "25kHz"], note="sensitive to the cable's assumed 1 uH / 42 mohm and the capacitors' ESR")
        R.info("4.35", C, "8 A, duty 0.5: UV_12V ripple peak to peak (hand: 26.67 mV capacitive + 48 mV ESR, 12.50 / 12.51)",
               max(r["rail"]) - min(r["rail"]), "V")

    def edges():
        for k, (i_full, hid) in enumerate(((8.0, "12.56"), (10.1, "12.57"), (13.5, "12.58"))):
            rr = [pwm_run(nl, "UV", i_full, 0.5, 60.0, {"q": 80.0, "qin": 70.0, "d": 70.0}, n_per=4, n_avg=2, fine=True, lead_l=ll)
                  for ll in (L_LEAD_SHORT, L_LEAD_UV)]
            r = max(rr, key=lambda x: x["vsw_pk"])
            R.check(f"4.{36 + k}", C, f"{i_full:g} A, lead {L_LEAD_SHORT * 1e6:g} or {L_LEAD_UV * 1e6:g} uH, 20 nH loop: highest Q5 "
                    f"drain voltage", r["vsw_pk"], "V", ("<=", 40.0, "DEC 13: Q5 VDS <= 40 V while switching"), hid, ("upper", 0.30, 0.6),
                    guard=["drain peak"], note="hand: 12.24 V + VF + 20 nH x I over its 28 ns current fall, an upper bound")
            if i_full == 13.5:
                R.check("4.39", C, "13.5 A at 25 kHz, either lead: highest OV_UV (ringing) against U9's lowest trip",
                        max(x["ov_pk"] for x in rr), "V", ("<=", 1.165, "DS VOVR min 1.165 V: no nuisance trip"))
                R.check("4.40", C, "13.5 A at 25 kHz, either lead: U9's OV comparator (0 = never tripped)", max(x["ov_state"] for x in rr),
                        "", ("<=", 0.5, "no nuisance trip"))
                R.check("4.41", C, "13.5 A at 25 kHz, either lead: highest Q5 gate-source voltage", max(x["vgs_pk"] for x in rr), "V",
                        ("<=", 15.0, "DEC 13: VGS <= 15 V"))

    for fn in (dc, sweep, heavy, ripple, edges):
        R.floating(f"4.F{fn.__name__[:2]}", C, guarded(R, f"4.E{fn.__name__[:2]}", C, fn))


# The fridge gate wire (FR_WIRE_MM): two drivers. "Stiffest": VDD at U11's 8.4 V; DS UCC27524A ROL 0.15 ohm min and, for the
# turn-on edge, a pull-up of 1.5 x ROL (DS 8.2.2: the N-channel half helps); Q8's internal gate resistance, which no
# datasheet states, taken as 0 (R14 read as 8 ohm in front of the model's 2 ohm).
GATE_DRIVERS = (("typical driver, VDD 7.6 V", 7.6, None, None),
                ("stiffest driver, VDD 8.4 V", 8.4, {"U7": "roh=0.225 rol=0.15"}, {"R14": 0.8}))
GATE_COUNTS = (2, 3, 4, 6, 320)         # short pulses end while the wire still rings; 320 is D = 0.5
L_U7_GND = 5e-9                         # ASSUMED: U7's GND pin, bond wire and the copper NT1 and NT2 share at it (checks 5.22, 5.23 only)
VGS_OFF = ("<=", 1.0, "DEC 13: VGS(th) min about 1.0 V at 60 C")


def fr_gate(s):
    """(time, VGS at Q8's pins, at the die, between the board nets FR_GATE and PGND_FR, U7's OUTB pin against GND). The source pin is
    inside the part of the switching loop that para_fr puts between it and PGND_FR; the gate wire lies between OUTB and Q8."""
    src = s.vec.get("l_q8_s") or s.pin("Q8.S")
    pins = [a - b for a, b in zip(s.pin("Q8.G"), src)]
    nets = [a - b for a, b in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
    return s.t(), pins, gate_int(s, "Q8", "PGND_FR"), nets, s.vec.get("fw_u7_outb") or s.pin("U7.OUTB")


def both_world(nl, wave_uv, vdd=7.6):
    """Both lights' paths with both supplies on: the UV strip drawing 13.5 A (short lead: square current), the fridge pin LOW."""
    w = World(nl, stop={"V8_REG"})
    supply(w, "UV", "J2.centre", "J2.sleeve", V_UV, R_CABLE_UV, L_CABLE_UV)
    supply(w, "FR", "J3.centre", "J3.sleeve", V_FR, R_CABLE_FR, L_CABLE_FR)
    strip(w, "UVS", "J7.centre", "J7.sleeve", 13.5, V_UV - R_PATH_UV * 13.5, V_UV_KNEE, N_UV_LED, L_LEAD_SHORT)
    strip(w, "FRS", "J12.centre", "J12.sleeve", I_FR, V_FR - R_PATH_FR * I_FR, V_FR_KNEE, N_FR_LED, L_LEAD_FR)
    mega_pin(w, "J14.D6", "UV", wave_uv)
    mega_pin(w, "J14.D7", "FR", "low")
    w.add("VW_V8", ["~v8", "0"], f"DC {vdd:.6g}")
    w.add("RW_V8", ["~v8", "U7.VDD"], "0.02")
    return w


def c5_fr_switch(R, nl):
    C = "5. Fridge switch: D7 -> R19 -> U7 B -> R14 -> Q8; D8 freewheel; C22, C23; fridge strip + 2 uH lead on J12; S24 on J3"

    def dc():
        for t_air, hid in ((60.0, "11.04"),):
            mk = lambda ip: simulate(nl, f"FR {I_FR:g} A continuous", switch_world(nl, "FR", I_FR, "high"), ".op", iparams=ip,
                                     sense=[("Q6", "D"), ("Q7", "D"), ("Q8", "D")], temp=t_air, opts=OPTS_POWER)
            s, th = thermal(nl, mk, ["Q6", "Q7"], t_air, rth=RTH_SMALL)
            R.info("5.01", C, f"{I_FR:g} A setting, continuous: strip current (the strip model's calibration)", abs(s.isense("Q8", "D")), "A")
            R.check("5.02", C, f"{I_FR:g} A continuous, 60 C air: Q6 junction (Q7 the same)", max(th["Q6"][1], th["Q7"][1]), "C", TJ_LIM,
                    hid, ("rise", 0.30, t_air), guard=["Q6/Q7 at 1.5 A"])

    def sweep():
        worst = {}
        for duty in (0.1, 0.5, 0.9, 0.97):
            r = pwm_heat(nl, "FR", I_FR, duty, 60.0)
            for key, val in (("tq", r["tj"]["q"]), ("pq", r["pq"]), ("td", r["tj"]["d"])):
                if val > worst.get(key, (-1e9, 0))[0]:
                    worst[key] = (val, duty)
        note = f"duties 0.1, 0.5, 0.9, 0.97, each self-heated (2 passes); worst at {worst['tq'][1]}"
        R.check("5.03", C, f"fridge strip {I_FR:g} A, 25 kHz, any duty, 60 C air: highest Q8 junction", worst["tq"][0], "C", TJ_LIM,
                "11.13", ("rise_upper", 0.30, 60.0, 0.15), guard=["Q8 at 1.5 A", "Tj"],
                note=note + "; hand: switching by picks (48.6 mW) + the document's 18 mW Coss term, an upper bound")
        R.info("5.04", C, "fridge strip 1.5 A, any duty: highest Q8 loss", worst["pq"][0], "W", note=note + "; hand 11.12: 73.69 mW")
        R.check("5.05", C, "fridge strip 1.5 A, any duty, 60 C air: highest D8 junction", worst["td"][0], "C", TJ_LIM)
        r = pwm_heat(nl, "FR", 1.0, 0.5, 60.0)
        R.check("5.06", C, "fridge strip 1 A, duty 0.5, 25 kHz: ripple current in C22", r["ic_each"], "A",
                ("<=", C22_RATING, "DEC 13: C22 0.41 A rms at 1 A"))
        R.check("5.07", C, "fridge strip 1 A, duty 0.5, 60 C air: Q8 junction", r["tj"]["q"], "C", TJ_LIM, "11.26",
                ("rise_upper", 0.30, 60.0, 0.15), guard=["Q8 at 1 A", "60 C"])
        R.check("5.08", C, "fridge strip 1 A, duty 0.5: D8 loss", r["pd"], "W", ("<=", 0.05, "DEC 5.1: under 50 mW (hand 11.27)"))

    def edges():
        rr = []
        for k, ll in enumerate((L_LEAD_FR, L_LEAD_UV)):
            r = pwm_run(nl, "FR", I_FR, 0.5, 60.0, {"q": 70.0, "qin": 62.0, "d": 62.0}, n_per=4, n_avg=2, fine=True, lead_l=ll)
            rr.append(r)
            R.check(f"5.{9 + k:02d}", C, f"{I_FR:g} A, {ll * 1e6:g} uH lead, 20 nH loop: highest Q8 drain voltage", r["vsw_pk"], "V",
                    ("<=", 40.0, "DEC 13: Q8 VDS <= 40 V while switching"))
        R.check("5.11", C, "25 kHz, 2 or 5 uH lead: highest OV_FR (ringing) against U10's lowest trip", max(x["ov_pk"] for x in rr), "V",
                ("<=", 1.165, "DS VOVR min 1.165 V: no nuisance trip"))
        R.check("5.12", C, "25 kHz, 2 or 5 uH lead: U10's OV comparator (0 = never tripped)", max(x["ov_state"] for x in rr), "",
                ("<=", 0.5, "no nuisance trip"))
        R.check("5.13", C, "25 kHz, 2 or 5 uH lead: highest Q8 gate-source voltage", max(x["vgs_pk"] for x in rr), "V",
                ("<=", 15.0, "DEC 13: VGS <= 15 V"))

    wire = fr_wire()
    l_w, r_w = sum(x[0] for x in wire.values()), sum(x[1] for x in wire.values())
    wt = f"gate wire {FR_WIRE_MM:g} mm"

    def wire_pulses():
        t0 = 2e-6
        pk, dip, hi, lo, ring, net = [], [], [], [], [], []
        times = {}
        for name, vdd, ip, sc in GATE_DRIVERS:
            for n, step in [(n, 0.5) for n in GATE_COUNTS] + [(4, 0.1)]:     # the 0.1 ns run resolves the power loop's ring (5.14n)
                t_end = t0 + n * COUNT
                stop = t_end + 3e-6
                s = simulate(nl, f"FR {n}-count pulse, {name}, {wt}", switch_world(nl, "FR", I_FR, pwm(n, per=1.0), vdd, L_LEAD_FR),
                             f".tran 0.1n {stop:.6g} 0 {step:g}n", tstop=stop, temp=60.0, para=para_fr(), opts=OPTS_WIRE, iparams=ip, scale=sc,
                             nodeset=op_guess("FR"))
                t, pins, die, nets, outb = fr_gate(s)
                tag = f"{n} counts, {name}"
                pk.append((max(max(pins), max(die)), tag))
                dip.append((min(min(pins), min(die)), tag))
                net.append((max(nets), min(nets), tag))
                hi.append((max(outb) - vdd, tag))
                lo.append((min(outb), tag))
                kb = next((k for k in range(len(t)) if t[k] >= t_end and die[k] <= 0.05), None)
                ring.append((max(die[kb:]) if kb is not None else None, max(pins[kb:]) if kb is not None else None, tag))
                if n == 320:
                    vds = [a - b for a, b in zip(s.pin("Q8.D"), s.pin("Q8.S"))]
                    rail = s.pin("C22.1")[0] - s.pin("C22.2")[0]
                    a, b = cross(t, vds, 0.9 * rail, t0, False), cross(t, vds, 0.1 * rail, t0, False)
                    c, d = cross(t, vds, 0.1 * rail, t_end, True), cross(t, vds, 0.9 * rail, t_end, True)
                    times[name] = (None if b is None else b - t0, None if None in (a, b) else b - a,
                                   None if d is None else d - t_end, None if None in (c, d) else d - c)
        where = lambda x: f"worst of {', '.join(str(n) for n in GATE_COUNTS)} counts with either driver (typical 7.6 V; stiffest 8.4 V): {x[-1]}"
        x = max(pk)
        R.check("5.14", C, f"{wt}: Q8's gate-source voltage, the highest (at its pins or at the die)", x[0], "V",
                ("<=", 15.0, "DEC 13: VGS <= 15 V (NTMFS5C628NL rating 20 V)"), note=where(x))
        x = min(dip)
        R.check("5.15", C, f"{wt}: Q8's gate-source voltage, the lowest (at its pins or at the die)", x[0], "V",
                (">=", -20.0, "DS NTMFS5C628NL VGS +/-20 V (DEC 13)"), note=where(x))
        x = max(net)
        R.info("5.14n", C, f"{wt}: the same between the board nets FR_GATE and PGND_FR (through the 10 nH of switching loop ASSUMED in Q8's "
               "source), the highest", x[0], "V", ("<=", 15.0, "DEC 13: VGS <= 15 V, at the part"),
               note=f"lowest {fmt(min(n_[1] for n_ in net), 'V')}; {x[-1]}. The power loop's ring (about 134 MHz, 20 nH with D8's capacitance) across "
                    "that inductance, not seen at Q8's pins. It is why the return link must land on Q8's source pins")
        x = min(lo)
        R.check("5.16", C, f"{wt}: U7's OUTB pin, the lowest", x[0], "V", (">=", -2.0, "DS UCC27524A 5.1: -2 V for pulses under 200 ns"),
                note=where(x))
        x = max(hi)
        R.check("5.17", C, f"{wt}: U7's OUTB pin above VDD, the highest", x[0], "V", ("<=", 0.3, "DS UCC27524A 5.1: VDD + 0.3 V"),
                note=where(x))
        x = max(ring, key=lambda r: math.inf if r[0] is None else r[0])
        R.check("5.18", C, f"{wt}, output LOW after Q8's own turn-off: highest VGS at the die once it has fallen to 50 mV (ring-back)", x[0],
                "V", VGS_OFF, note=where(x) + (f"; at the pins {fmt(x[1], 'V')}" if x[1] is not None else ""))
        ton, tf, toff, tr = times["typical driver, VDD 7.6 V"]
        R.info("5.24", C, f"{wt}: turn-on at 1.5 A, 7.6 V: from the Mega's edge to the drain at 10 %", ton, "s",
               note=f"the drain's own 90-10 % fall {fmt(tf, 's')}; U7's delay (up to 27 ns) not in it; DEC 4.4's hand figure for the edge: 39 ns")
        R.info("5.25", C, f"{wt}: turn-off at 1.5 A, 7.6 V: from the Mega's edge to the drain at 90 %", toff, "s",
               note=f"the drain's own 10-90 % rise {fmt(tr, 's')}; U7's delay not in it; DEC 4.4's hand figure for the edge: 57 ns")
        R.info("5.26", C, f"{wt} (go {FR_WIRE_GO_W:g} mm, return {FR_WIRE_RET_W:g} mm, {FR_WIRE_GAP:g} mm between centres): go-and-return inductance used",
               l_w, "H", note="; ".join(f"{p}.{q}: {fmt(v[0], 'H')}, {fmt(v[1], 'ohm')}" for (p, q), v in wire.items()))
        R.info("5.27", C, f"{wt}: resistance used, go and return together (copper at 20 C)", r_w, "ohm")

    def low_state():
        def read(s, t_from=0.0):
            t, pins, die, _, _ = fr_gate(s)
            ks = [k for k in range(len(t)) if t[k] >= t_from]
            return max(die[k] for k in ks), max(pins[k] for k in ks)
        # Q8's drain stepping to 26.4 V with a 1 us time constant (DEC 4.4's hard edge), its return on PGND_FR as S24's is; the
        # 24 V rail moves with it, so D8 carries nothing
        w = World(nl, stop={"V8_REG", "UV_DRV_OUT", "FR_SW", "FR_24V"})
        edge = f"EXP(0 {V_FR:.6g} 1e-7 1e-6 1 1)"
        w.add("VW_DRAIN", ["Q8.D", "Q8.S"], edge)
        w.add("VW_RAIL", ["C22.1", "Q8.S"], edge)
        mega_pin(w, "J14.D7", "FR", "low")
        mega_pin(w, "J14.D6", "UV", "low")
        w.add("VW_V8", ["~v8", "0"], "DC 7.6")
        w.add("RW_V8", ["~v8", "U7.VDD"], "0.02")
        s = simulate(nl, f"Q8 drain stepping to 26.4 V, output LOW, {wt}", w, ".tran 1n 8u 0 5n", tstop=8e-6, temp=60.0, para=para_fr(), opts=OPTS_WIRE)
        a, b = read(s)
        R.check("5.19", C, f"{wt}, output LOW (U7 on): Q8's drain stepping to {V_FR:g} V, time constant 1 us: highest VGS at the die", a, "V",
                VGS_OFF, note=f"at the pins {fmt(b, 'V')}; with U7 unpowered: 7.08")
        for cid, lab, ic in (("5.20", "S24's hard-edge plug-in on J3 (1 us), the dv/dt capacitor empty", None),
                             ("5.21", "S24's hard-edge re-plug on J3 (1 us), the dv/dt capacitor still charged", {"DVDT_FR": V_FR - 0.3})):
            w = switch_world(nl, "FR", I_FR, "low", 7.6, L_LEAD_FR, plug=f"PWL(0 0 1u 0 2u {V_FR:g})")
            s = simulate(nl, f"{lab}, {wt}", w, ".tran 1u 30m 0 1u", tstop=30e-3, temp=60.0, para=para_fr(), opts=OPTS_WIRE, ic=ic)
            a, b = read(s)
            R.check(cid, C, f"{wt}, output LOW (U7 on): {lab}: highest VGS at the die", a, "V", VGS_OFF,
                    note=f"at the pins {fmt(b, 'V')}; FR_24V up to {fmt(s.pin('C22.1')[-1] - s.pin('C22.2')[-1], 'V')} at the end (30 ms)")
        per = 1 / F_PWM
        for cid, lnt, (name, vdd, ip, sc) in (("5.22", 1e-9, GATE_DRIVERS[0]), ("5.23", 10e-9, GATE_DRIVERS[1])):
            para = {**para_uv(), **para_fr(), ("U7", "GND"): L_U7_GND}
            stop = 2 * per
            s = simulate(nl, f"UV at 13.5 A, 25 kHz, D 0.5, Q8 LOW, NT1 {lnt * 1e9:g} nH, {wt}", both_world(nl, pwm(320), vdd),
                         f".tran 1n {stop:.6g} 0 2n", tstop=stop, temp=60.0, para=para, opts=OPTS_WIRE, scale=sc,
                         iparams={**(ip or {}), "NT1": f"l={lnt:.3g}"}, nodeset={**op_guess("UV"), **op_guess("FR")}, sense=[("Q5", "D")])
            i5 = max(abs(x) for x in s.isense("Q5", "D"))
            a, b = read(s, 1e-6)
            R.check(cid, C, f"{wt}, output LOW: the UV strip switching 13.5 A at 25 kHz on the same driver (U7's GND pin "
                    f"{L_U7_GND * 1e9:g} nH ASSUMED, NT1 {lnt * 1e9:g} nH, {name}): highest Q8 VGS at the die", a, "V", VGS_OFF,
                    note=f"at the pins {fmt(b, 'V')}; Q5's drain current reached {fmt(i5, 'A')}. Only what comes through NT1 and U7's GND pin: "
                         "the magnetic field of the UV copper beside the wire is not in it")

    for fn in (dc, sweep, edges, wire_pulses, low_state):
        R.floating(f"5.F{fn.__name__[:2]}", C, guarded(R, f"5.E{fn.__name__[:2]}", C, fn))


# ---- circuit 6: minimum duty (DEC 6.1): fully-on times for 1-10 counts, the DUTY_MIN pulse, light against count -----------
VDS_END = 0.2                   # the drain has finished falling (the end of the gate plateau) once VDS is at or below 0.2 V
LD_CORNERS = (("NTMFS5C628NL", 25.0, "typical threshold, 25 C"), ("NTMFS5C628NL_LVT", 60.0, "lowest threshold (1.2 V), 60 C"),
              ("NTMFS5C628NL_HVT", 25.0, "highest threshold (2.0 V), 25 C"))


def gate_int(s, q, fallback_net):
    """Internal gate-source voltage of MOSFET q (behind its RG and the package's source inductance)."""
    g = s._get(f"m{q.lower()}#gate")
    try:
        src = s._get(f"l_{q.lower()}_s")
    except SimError:
        src = s.net(fallback_net)
    return [a - b for a, b in zip(g, src)]


def fully_on_times(t, vgs, vds, starts, per):
    """DEC 6.1's fully-on time for each gate pulse starting at the times in starts: from the gate passing the end of its
    plateau (read where the drain has finished falling, VDS <= VDS_END) until the gate falls back through that level
    (the turn-off delay included). 0 if the drain never finishes falling."""
    out = []
    for ts in starts:
        k0 = next((k for k in range(len(t)) if t[k] >= ts), None)
        kr = next((k for k in range(k0, len(t)) if t[k] < ts + per and vds[k] <= VDS_END), None) if k0 is not None else None
        if kr is None:
            out.append(0.0)
            continue
        a = kr - 1
        tr = t[a] + (t[kr] - t[a]) * (VDS_END - vds[a]) / (vds[kr] - vds[a]) if vds[kr] != vds[a] else t[kr]
        vpe = vgs[a] + (vgs[kr] - vgs[a]) * (tr - t[a]) / (t[kr] - t[a]) if t[kr] != t[a] else vgs[kr]
        kp = max(range(kr, next((k for k in range(kr, len(t)) if t[k] >= ts + per), len(t))), key=lambda k: vgs[k])
        tf = cross(t, vgs, vpe, t[kp], rising=False)
        out.append((tf - tr) if tf is not None else 0.0)
    return out


def op_guess(ch):
    """A starting guess for the operating point with the channel's input controller on (its charge pump up)."""
    v_in, pre = (V_UV, "UV") if ch == "UV" else (V_FR, "FR")
    return {f"{pre}_IN_F": v_in, f"SRC_{pre}": v_in, SW[ch]["rail"]: v_in, f"VCAP_{pre}": v_in + 12.4, f"GATE_{pre}": v_in + 12.2}


def low_duty_pulse(nl, ch, n, vdd=7.6, card="NTMFS5C628NL", temp=25.0):
    """One gate pulse of n counts from rest (at low duty the strip current has died away before the next pulse, so a pulse
    from rest is the steady-state pulse). Returns (fully-on time, strip charge of the pulse, peak strip current)."""
    c = SW[ch]
    i_full, lead, tag = (8.0, L_LEAD_UV, "UVS") if ch == "UV" else (I_FR, L_LEAD_FR, "FRS")
    t0 = 2e-6
    stop = t0 + n * COUNT + 3e-6        # the strip current has died away well before (its decay is about a third of the pulse)
    w = switch_world(nl, ch, i_full, pwm(n, per=1.0), vdd, lead)
    s = simulate(nl, f"{ch} {n}-count pulse, VDD {vdd:g} V, {card} at {temp:g} C", w, f".tran 0.5n {stop:.6g} 0 2n", tstop=stop,
                 cards={c["q"]: card}, sense=[(c["q"], "D")], temp=temp, para=c["para"](), opts=OPTS_POWER, nodeset=op_guess(ch))
    t = s.t()
    vds = [a - b for a, b in zip(s.net(c["sw"]), s.net(c["pg"]))]
    vgs = gate_int(s, c["q"], c["pg"])
    r = w.strip_r[tag]
    iled = [(a - b) / r for a, b in zip(s.w(f"{tag}_l"), s.w(f"{tag}_d"))]
    return fully_on_times(t, vgs, vds, [t0], stop)[0], integrate(t, iled), max(iled)


def c6_min_duty(R, nl):
    C = "6. Minimum duty: Mega pin -> U7 -> Q5 / Q8, strip + lead (UV 8 A, 5 uH; fridge 1.5 A, 2 uH), single pulses and 25 kHz runs"
    ton = {}
    light = {"UV": {}, "FR": {}}

    def table():
        for ch in ("UV", "FR"):
            for n in range(1, 11):
                for vdd in (7.6, 8.4):
                    for card, temp, _ in LD_CORNERS:
                        on, q, _pk = low_duty_pulse(nl, ch, n, vdd, card, temp)
                        ton[(ch, n, vdd, card)] = on
                        if vdd == 7.6 and card == "NTMFS5C628NL":
                            light[ch][n] = q
        # the table: typical threshold at 25 C, both VDD
        for k, n in enumerate(range(1, 11)):
            for j, vdd in enumerate((7.6, 8.4)):
                a = ton[("UV", n, vdd, "NTMFS5C628NL")]
                lo, hi = (min(ton[("UV", n, vdd, cd)] for cd, _, _ in LD_CORNERS), max(ton[("UV", n, vdd, cd)] for cd, _, _ in LD_CORNERS))
                R.check(f"6.{1 + 2 * k + j:02d}", C, f"Q5 fully-on time, {n} count{'s' if n > 1 else ''}, VDD {vdd:g} V (typical threshold, "
                        f"25 C)", a, "s", None, f"14.{1 + 4 * k + 2 * j:02d}", ("info",), guard=[f"n = {n},", f"VDD {vdd:g} V"],
                        note=f"over the three threshold corners: {fmt(lo, 's')} to {fmt(hi, 's')}; hand with a 2.6 V plateau: "
                             f"{R.hand.get(f'14.{2 + 4 * k + 2 * j:02d}', {}).get('text', '?')}; the hand takes 8 A at the plateau, "
                             f"here the 5 uH lead holds the current low, so the plateau sits near VGS(th)")
        q8_hand = {1: ("14.41", "14.42"), 2: ("14.43", "14.44"), 3: ("14.45", "14.46"), 10: ("14.47", "14.48")}
        for k, n in enumerate(range(1, 11)):
            for j, vdd in enumerate((7.6, 8.4)):
                a = ton[("FR", n, vdd, "NTMFS5C628NL")]
                lo, hi = (min(ton[("FR", n, vdd, cd)] for cd, _, _ in LD_CORNERS), max(ton[("FR", n, vdd, cd)] for cd, _, _ in LD_CORNERS))
                h = q8_hand.get(n, (None, None))[j]
                lab = f"Q8 fully-on time, {n} count{'s' if n > 1 else ''}, VDD {vdd:g} V (typical threshold, 25 C)"
                nt = f"over the three threshold corners: {fmt(lo, 's')} to {fmt(hi, 's')}; DEC 6.1's Q8 column: {Q8_DEC61[n][j]} ns"
                if h:
                    R.check(f"6.{21 + 2 * k + j:02d}", C, lab, a, "s", None, h, ("info",), guard=[f"n = {n},", f"VDD {vdd:g} V"], note=nt)
                else:
                    R.info(f"6.{21 + 2 * k + j:02d}", C, lab, a, "s", note=nt + " (no hand line for this count)")
        for j, (vdd, hid) in enumerate(((7.6, "14.49"), (8.4, "14.50"))):
            R.check(f"6.{41 + j}", C, f"Q8 at 1 count, VDD {vdd:g} V, slowest threshold corner: fully-on time (fully on from 1 count)",
                    min(ton[("FR", 1, vdd, cd)] for cd, _, _ in LD_CORNERS), "s", (">=", 1e-9, "DEC 6.1: Q8 fully on from 1 count"),
                    hid, ("info",), guard=["1 count", f"VDD {vdd:g} V"])
        R.info("6.43", C, "Q5 at 1 count, slowest threshold corner, either VDD: fully-on time (DEC 6.1: fully on from 1 count)",
               min(ton[("UV", 1, v, cd)] for v in (7.6, 8.4) for cd, _, _ in LD_CORNERS), "s", (">=", 1e-9, "DEC 6.1"))
        for ch, q in (("UV", "Q5"), ("FR", "Q8")):
            for n, cid in ((1, "44" if ch == "UV" else "46"), (DUTY_MIN, "45" if ch == "UV" else "47")):
                vals = [ton[(ch, n, v, cd)] for v in (7.6, 8.4) for cd, _, _ in LD_CORNERS]
                spread = (max(vals) / min(vals)) if min(vals) > 0 else math.inf
                lab = f"{q}, {n} count{'s' if n > 1 else ''}{' (DUTY_MIN)' if n == DUTY_MIN else ''}: fully-on time spread over VDD and threshold (max / min)"
                if n == DUTY_MIN:
                    R.check(f"6.{cid}", C, lab, spread, "x", ("<=", 2.0, "DEC 6.1: the count excluded is the one whose fully-on time "
                            "spreads more than 2x"), note=f"{fmt(min(vals), 's')} to {fmt(max(vals), 's')}")
                else:
                    R.info(f"6.{cid}", C, lab, spread, "x", ("<=", 2.0, "DEC 6.1's 2x rule"),
                           note=f"{fmt(min(vals), 's')} to {fmt(max(vals), 's')}")

    def cycles():
        for k, ch in enumerate(("UV", "FR")):
            c = SW[ch]
            i_full, lead, tag = (8.0, L_LEAD_UV, "UVS") if ch == "UV" else (I_FR, L_LEAD_FR, "FRS")
            per, n_per = 1 / F_PWM, 12
            stop = n_per * per
            w = switch_world(nl, ch, i_full, pwm(DUTY_MIN), 7.6, lead)
            s = simulate(nl, f"{ch} DUTY_MIN = {DUTY_MIN} at 25 kHz, {n_per} periods", w, f".tran 0.5n {stop:.6g} 0 2n", tstop=stop,
                         sense=[(c["q"], "D")], temp=25.0, para=c["para"](), opts=OPTS_POWER, nodeset=op_guess(ch))
            t = s.t()
            vds = [a - b for a, b in zip(s.net(c["sw"]), s.net(c["pg"]))]
            iled = [(a - b) / w.strip_r[tag] for a, b in zip(s.w(f"{tag}_l"), s.w(f"{tag}_d"))]
            vgs = gate_int(s, c["q"], c["pg"])
            ons = fully_on_times(t, vgs, vds, [2e-6 + p * per for p in range(2, n_per)], per - 1e-6)
            qs = [integrate(t, iled, p * per + 1e-6, (p + 1) * per + 1e-6) for p in range(2, n_per)]
            don = (max(ons) - min(ons)) / (sum(ons) / len(ons)) if min(ons) > 0 else math.inf
            dq = (max(qs) - min(qs)) / (sum(qs) / len(qs)) if min(qs) > 0 else math.inf
            R.check(f"6.{48 + 2 * k}", C, f"{'Q5' if ch == 'UV' else 'Q8'} at DUTY_MIN = {DUTY_MIN}, 25 kHz, periods 3-{n_per}: cycle-to-cycle "
                    f"change of the fully-on time ((max - min) / mean)", don, "x", ("<=", 0.01, "DEC 6.1 / 13: the DUTY_MIN pulse the same "
                    "every cycle (1 %, fixed here)"), note=f"{fmt(min(ons), 's')} to {fmt(max(ons), 's')}")
            R.check(f"6.{49 + 2 * k}", C, f"{ch} strip at DUTY_MIN, periods 3-{n_per}: cycle-to-cycle change of the light (strip charge per "
                    f"period)", dq, "x", ("<=", 0.01, "the same every cycle (1 %, fixed here)"),
                    note=f"average strip current {fmt(sum(qs) / len(qs) * F_PWM, 'A')}")

    def curve():
        for k, ch in enumerate(("UV", "FR")):
            for n in range(1, 65):
                if n not in light[ch]:
                    light[ch][n] = low_duty_pulse(nl, ch, n)[1]
            for n in LD_COARSE:
                r = pwm_run(nl, ch, 8.0 if ch == "UV" else I_FR, n / 640, 25.0, {"q": 25.0, "qin": 25.0, "d": 25.0}, n_per=12, n_avg=4,
                            counts=n, lead_l=L_LEAD_UV if ch == "UV" else L_LEAD_FR)
                light[ch][n] = r["led"] / F_PWM
            ns = sorted(x for x in light[ch] if x >= DUTY_MIN)
            ratios = [(light[ch][b] / light[ch][a] if light[ch][a] > 0 else math.inf, a, b) for a, b in zip(ns, ns[1:])]
            worst = min(ratios)
            R.check(f"6.{52 + 3 * k}", C, f"{ch} strip: light (strip charge per period) from one count to the next, smallest ratio, counts "
                    f"{DUTY_MIN}-64 each and {', '.join(str(x) for x in LD_COARSE)}", worst[0], "x",
                    (">=", 1.001, "DEC 6.1 / 13: light rises with every count from DUTY_MIN up"),
                    note=f"smallest between {worst[1]} and {worst[2]} counts")
            full = light[ch][max(LD_COARSE)]
            R.info(f"6.{53 + 3 * k}", C, f"{ch} strip: average current at DUTY_MIN = {DUTY_MIN} counts (25 kHz), against {fmt(full * F_PWM, 'A')} "
                   f"at {max(LD_COARSE)} counts", light[ch][DUTY_MIN] * F_PWM, "A",
                   note=f"{100 * light[ch][DUTY_MIN] / full:.3g} % of it; 1 count: {fmt(light[ch][1] * F_PWM, 'A')}")
            first = next((n for n in sorted(light[ch]) if light[ch][n] >= 1e-3 * full), None)
            R.info(f"6.{54 + 3 * k}", C, f"{ch} strip: first count whose light reaches 0.1 % of full (where light first shows; the bench "
                   f"gamma table decides)", first, "counts")

    for fn in (table, cycles, curve):
        R.floating(f"6.F{fn.__name__[:2]}", C, guarded(R, f"6.E{fn.__name__[:2]}", C, fn))


Q8_DEC61 = {1: ("49", "61"), 2: ("141", "152"), 3: ("214", "226"), 4: ("282", "294"), 5: ("348", "359"), 6: ("411", "423"),
            7: ("475", "486"), 8: ("538", "549"), 9: ("600", "612"), 10: ("663", "674")}
LD_COARSE = (96, 128, 192, 256, 384, 512, 639)


# ---- the whole board with any supplies (circuits 7-9) -------------------------------------------------------------------
# The three adapters (DEC 11): S9, S12, S24. Their current limits are ASSUMED (DEC 11: S9 hiccups at 2.2-3 A, S12 shuts
# off at 13.5 A (latch or hiccup not stated), S24 "about 1.5 A assumed"); the limit is modelled as a smooth constant-
# current limit, never a hiccup or latch.
SUPPLY = {"S9": (9.45, 3.0), "S9min": (8.55, 3.0), "S12": (12.24, 13.5), "S24": (26.4, 1.5),
          "S12hi": (12.24, 20.0),       # S12hi: a 12.24 V source able to push the 13.5 A double fault (ASSUMED, test only)
          "S12ns": (12.24, 13.5),       # S12ns: S12 that cannot sink current (a diode-rectified output), with its own
          "S9min2": (8.55, 2.2)}        # load NO_SINK_LOAD; S9min2: S9 at 8.55 V held at 2.2 A (DEC 11: hiccup at 2.2-3 A)
NO_SINK_LOAD = {"S12ns": 1e3}           # ASSUMED: the adapter's own feedback divider and dummy load, 1 kohm (12 mA)
JACK = {j: (f"{j}.centre", f"{j}.sleeve") for j in ("J1", "J2", "J3", "J7", "J12")}
R_ADAPTER, L_ADAPTER = 0.05, 1e-6       # ASSUMED adapter cable for the mis-plug rows
C_ADAPTER, ESR_ADAPTER = 470e-6, 0.05   # ASSUMED adapter output capacitor (not stated), after its current limit;
                                        # rows 5 and 11's slow ramps are also run (gated) with 10 and 47 uF (9.05f-i, 9.11f-i)


def adapter(w, tag, jack, kind, rev=False, v=None, plug_at=None, cap=C_ADAPTER):
    """Adapter `kind` (S9, S9min, S12, S24) in `jack`, centre-positive unless rev. v: a SPICE waveform instead of DC.
    plug_at: plugged in live at that time (s): the adapter is already up, its output capacitor charged, and the plug's
    contact closes over about 1 us (ASSUMED) into the 1 uH cable. cap: its output capacitor (0: none).
    A kind in NO_SINK_LOAD cannot sink current; its own load (that resistance) is across its output capacitor."""
    vv, ilim = SUPPLY[kind]
    plus, minus = JACK[jack]
    if rev:
        plus, minus = minus, plus
    w.add(f"VW_{tag}", [f"~{tag}_s", minus], v if v else f"DC {vv:.6g}")
    a, b = w.n(f"~{tag}_s"), w.n(f"~{tag}_c")
    vab = f"max(V({a},{b}),0)" if kind in NO_SINK_LOAD else f"V({a},{b})"
    w.add(f"BW_{tag}", [f"~{tag}_s", f"~{tag}_c"], f"I={ilim:.6g}*tanh({vab}/{ilim * R_ADAPTER:.6g})")
    if kind in NO_SINK_LOAD:
        w.add(f"RW_{tag}own", [f"~{tag}_c", minus], f"{NO_SINK_LOAD[kind]:.6g}")
    if plug_at is None:
        w.add(f"LW_{tag}", [f"~{tag}_c", plus], f"{L_ADAPTER:.6g}")
    else:
        c, p = w.n(f"~{tag}_c"), w.n(f"~{tag}_p")
        w.add(f"BW_{tag}plug", [f"~{tag}_c", f"~{tag}_p"],
              f"I=V({c},{p})*(1e-9+{1 / R_ADAPTER:.6g}*0.5*(1+tanh((time-{plug_at:.6g})/0.25u)))")
        w.add(f"LW_{tag}", [f"~{tag}_p", plus], f"{L_ADAPTER:.6g}")
    if cap:
        w.add(f"CW_{tag}o", [f"~{tag}_c", f"~{tag}_e"], f"{cap:.6g}", dc=False)
        w.add(f"RW_{tag}e", [f"~{tag}_e", minus], f"{ESR_ADAPTER:.6g}")


MEGA_PINS = None
RING_INPUTS = ("J5.2", "J6.2", "R26.2")    # RING1_OUT, RING2_OUT, LIGHT_DATA


def mega_pin_specs(nl):
    """Every Mega header pin that lands on a signal net of this board."""
    global MEGA_PINS
    if MEGA_PINS is None:
        MEGA_PINS = [f"{r}.{p}" for r, part in sorted(nl["parts"].items()) if part["kind"] == "mega_header"
                     for p, n in part["pins"].items() if n and n not in ("GND", "+5V_MEGA", "VIN_MEGA")]
    return MEGA_PINS


def board(nl, adapters=(), mega5=5.0, mega_vin=0.2, pins=None, loads=None, strips=(), links=(), sfx=True, extra=None, stop=(),
          ramp=20e-6, live=None):
    """The whole board. adapters: (tag, jack, kind, rev[, waveform]). mega5: the Mega's 5 V rail (None: the Mega is
    off, its rail held at 0 V). pins: {Mega pin spec: 'high' / 'low' / 'in' / waveform}. loads: {name: (a, b, amps)}.
    strips: (tag, jack, i_full, v_full, knee, n_led, lead_l). links: (tag, a, b, ohms): a wire between two pins."""
    w = World(nl, stop=stop)
    for a in adapters:                  # (tag, jack, kind, rev[, waveform or None[, output capacitor]])
        wave = a[4] if len(a) > 4 and a[4] else (f"PWL(0 0 {ramp:.6g} {SUPPLY[a[2]][0]:.6g})" if ramp else None)
        adapter(w, a[0], a[1], a[2], a[3], wave, plug_at=(live or {}).get(a[0]), cap=a[5] if len(a) > 5 else C_ADAPTER)
    if mega5 is None:
        w.add("RW_M5OFF", ["J16.5V", "0"], "1")
    else:
        mega(w, vin_load=mega_vin, v5=mega5)
    for spec, state in (pins or {}).items():
        mega_pin(w, spec, re.sub(r"[^A-Za-z0-9]", "", spec), state, v5=mega5 or 0.0)
    for spec in mega_pin_specs(nl):
        if spec not in (pins or {}):          # a Mega input: ASSUMED 100 Mohm (DS: 1 uA leakage at most)
            w.add(f"RW_K{re.sub(r'[^A-Za-z0-9]', '', spec)}", [spec, "0"], "1e8")
    for spec in RING_INPUTS:            # the rings' data inputs: ASSUMED 1 Mohm (a ring's input leakage, or none plugged)
        if spec.split(".")[0] in nl["parts"]:
            w.add(f"RW_RIN{re.sub(r'[^A-Za-z0-9]', '', spec)}", [spec, "0"], "1e6")
    for name, (a, b, amps) in (loads or {}).items():
        w.add(f"BW_{name}", [a, b], f"I={amps:.6g}*tanh(V({w.n(a)},{w.n(b)})/0.5)", dc=False)
    for tag, jack, i_full, v_full, knee, n_led, lead_l in strips:
        strip(w, tag, JACK[jack][0], JACK[jack][1], i_full, v_full, knee, n_led, lead_l)
    for tag, a, b, ohms in links:
        w.add(f"RW_{tag}", [a, b], f"{ohms:.6g}")
    if sfx:
        sfx_board(w)
    if extra:
        extra(w)
    return w


class Final:
    """The last point of a transient, read like an operating point."""

    def __init__(self, sim):
        self.sim = sim

    def __getattr__(self, name):
        f = getattr(self.sim, name)
        return lambda *a: (lambda v: v[-1] if isinstance(v, list) else v)(f(*a))


def settle(nl, title, w, stop, **kw):
    """Power-up: the supplies ramp from 0 V (as on a plug-in) and the board runs to stop; returns (Final, Sim).
    w: a World, or a function ramp -> World; then a power-up the solver cannot get through is retried with another
    supply ramp and step limit (logged), as circuit 9 does."""
    kw.setdefault("opts", OPTS_POWER)
    if not callable(w):
        s = simulate(nl, title, w, f".tran {stop / 5000:.4g} {stop:.6g} 0 {stop / 1000:.4g}", tstop=stop, **kw)
        return Final(s), s
    err = None
    for ramp, tmax in ((20e-6, stop / 1000), (1e-3, 10e-6), (1e-3, stop / 1000), (200e-6, stop / 1000)):
        try:
            s = simulate(nl, title, w(ramp), f".tran {stop / 5000:.4g} {stop:.6g} 0 {tmax:.4g}", tstop=stop, **kw)
            return Final(s), s
        except SimError as e:
            if not re.search(r"timestep too small", str(e), re.I):
                raise
            err = e
            FLOATING_LOG.pop()
            RETRY_LOG.append((title, f"plug-in ramp {ramp * 1e6:g} us, step limit {tmax * 1e6:g} us failed; retried"))
    raise err


def board_guess(adapters):
    """A starting guess for the operating point: each input fed by a right-way-round supply is taken as on."""
    g = {}
    for a in adapters:
        tag, jack, kind, rev = a[:4]
        v = SUPPLY[kind][0]
        if rev:
            continue
        if jack == "J1" and v < 16:
            g.update({"VIN_SETUP_F": v, "SRC_S": v, "VIN_PROT": v, "VCAP_S": v + 12.4, "GATE_S": v + 12.2, "+5V": 5.0,
                      "+5V_SFX": 5.0, "V8_REG": min(8.0, v - 0.5), "VIN_MEGA": min(7.7, v - 0.8)})
        elif jack == "J2" and v < 13.9:
            g.update(op_guess("UV"))
        elif jack == "J3" and 20 < v < 30:
            g.update(op_guess("FR"))
    return g or None


# the board's own loads at the DEC 7 budget: rings 1.263 A on +5V, the sound board 1.0 A on +5V_SFX (hand 7.02 / 7.07)
LOADS_FULL = {"RINGS": ("U3.VOUT", "U3.GND", 1.263), "SOUND": ("U5.VOUT", "U5.GND", 1.0)}
UV_STRIP = ("UVS", "J7", 8.0, V_UV - R_PATH_UV * 8.0, V_UV_KNEE, N_UV_LED, L_LEAD_UV)
FR_STRIP = ("FRS", "J12", I_FR, V_FR - R_PATH_FR * I_FR, V_FR_KNEE, N_FR_LED, L_LEAD_FR)


def dft_amp(t, y, f, t0, t1):
    """Amplitude (peak) of the f component of y over [t0, t1] (whole periods of f are expected). The mean is taken off
    first, so a large DC level (5 V) does not leak into the bins through the trapezoid rule's error."""
    m = integrate(t, y, t0, t1) / (t1 - t0)
    c = integrate(t, [(v - m) * math.cos(2 * math.pi * f * x) for x, v in zip(t, y)], t0, t1)
    s = integrate(t, [(v - m) * math.sin(2 * math.pi * f * x) for x, v in zip(t, y)], t0, t1)
    return 2 * math.hypot(c, s) / (t1 - t0)


# ---- circuit 7: partial power (DEC 12) and coupling into the speaker band (DEC 6 item 3) --------------------------------
# Magnetic pick-up (ASSUMED geometry, DEC 6 gives none): the UV lead and the speaker pair run side by side for 0.5 m,
# each a parallel pair with 3 mm between its conductors, the two pairs stacked 4 mm apart (touching cables, the worst
# orientation). Two-wire to two-wire mutual inductance: M = mu0 l / (2 pi) x ln(r14 r23 / (r13 r24)).
M_LEN, M_S, M_D = 0.5, 3e-3, 4e-3
M_UV_SPK = 2e-7 * M_LEN * math.log((M_S ** 2 + M_D ** 2) / M_D ** 2)
SPK_FULL = math.sqrt(1.35 * 8)          # DEC 7.5: 1.35 W into 8 ohm = 3.29 V rms, the amplifier's full scale


def c7_partial(R, nl):
    C = "7. Partial power (DEC 12) and coupling: the whole board, supplies on J1 / J2 / J3, the Mega on or off"

    def coupling():
        # Q5 / Q8 with U7 unpowered: the drain driven by an edge, the gate held by R10 / R15 (U7's output left open:
        # the worst case the hand takes). 60 C (VGS(th) min about 1.0 V).
        cases = (("Q5", "UV", 12.24, [("ramp", 1 / 272.7 * 12.24, "17.11", ("two", 0.30, 1e-3)),
                                       ("exp", 252e-6, "17.12", TRAN), ("exp", 44e-6, "17.13", TRAN),
                                       ("exp", 1e-6, "17.14", ("upper", 0.15, 0.5))]),
                 ("Q5", "UV", 23.3, [("exp", 1e-6, "17.15", ("upper", 0.15, 0.5))]),
                 ("Q8", "FR", 26.4, [("ramp", 14.52e-3, "17.04", ("two", 0.30, 1e-3)), ("exp", 44e-6, "17.03", TRAN),
                                      ("exp", 1e-6, "17.02", ("upper", 0.15, 0.5))]))
        k = 0
        for q, ch, vf, edges in cases:
            c = SW[ch]
            for shape, tau, hid, cmp in edges:
                k += 1
                w = World(nl, stop={c["sw"], "UV_DRV_OUT" if ch == "UV" else "FR_DRV_OUT", c["pg"]})
                w.add("RW_PROBE", [f"{q}.G", "~probe"], "1e12")
                w.add("RW_PROBEG", ["~probe", "0"], "1")
                w.add("RW_PG", [f"{q}.S", "0"], "1e-6")
                if shape == "ramp":
                    wave, stop = f"PWL(0 0 {tau:.6g} {vf:.6g})", tau * 1.05
                else:
                    wave, stop = f"EXP(0 {vf:.6g} 1e-7 {tau:.6g} 1 1)", 1e-7 + 8 * tau
                w.add("VW_DRAIN", [f"{q}.D", "0"], wave)
                s = simulate(nl, f"{q} drain edge {shape} {tau:.3g} s to {vf:g} V, U7 unpowered", w,
                             f".tran {stop / 4000:.4g} {stop:.6g} 0 {stop / 400:.4g}", tstop=stop, temp=60.0, opts=OPTS_SIGNAL)
                vgs = max(a - b for a, b in zip(s.pin(f"{q}.G"), s.pin(f"{q}.S")))
                R.check(f"7.{k:02d}", C, f"{q} gate with U7 unpowered, drain {'ramping' if shape == 'ramp' else 'stepping'} to {vf:g} V "
                        f"({'over ' + fmt(tau, 's') if shape == 'ramp' else 'time constant ' + fmt(tau, 's')}): highest VGS", vgs, "V",
                        ("<=", 1.0, "DEC 13: VGS(th) min about 1.0 V at 60 C"), hid, cmp, guard=[q if q == "Q8" else "Q5"])

    def states():
        # USB only: the Mega on USB (its 5 V rail up), every Mega OUTPUT pin HIGH (A0 and D19 are inputs), no supplies
        pins_hi = {p: "high" for p in ("J14.D6", "J14.D7", "J19.D22", "J19.D23", "J19.D24", "J15.D18", "J19.D27", "J19.D28",
                                        "J19.D29", "J19.D30", "J19.D31", "J19.D32", "J19.D33")}
        f, _ = settle(nl, "USB only, every Mega output HIGH", board(nl, (), 5.0, 0.0, pins_hi), 2e-3, opts=OPTS_SIGNAL)
        for k, net in enumerate(("+5V", "+5V_SFX", "VIN_PROT", "V8_REG", "UV_GATE", "FR_GATE")):
            R.check(f"7.{20 + k}", C, f"USB only, every Mega output HIGH: {net} (back-power)", f.net(net), "V",
                    ("<=", 0.1, "DEC 12: no back-powering (0.1 V, fixed here)"))
        R.check("7.26", C, "USB only: VIN_SENSE (the code reads 0 V)", f.net("VIN_SENSE"), "V", ("<=", 0.05, "DEC 12: 0 V"))
        sp = max(abs(f.i(f"VW_P{re.sub(r'[^A-Za-z0-9]', '', p)}")) for p in pins_hi)
        R.check("7.27", C, "USB only: largest current out of any Mega output driven HIGH", sp, "A",
                ("<=", 1e-3, "DEC 12: no pin feeds an unpowered part (1 mA, fixed here; the pull-downs take 0.5 mA)"))
        # SETUP on, Mega in reset (its pins inputs)
        f, _ = settle(nl, "SETUP on, Mega in reset (pins are inputs)", board(nl, (("S", "J1", "S12", False),), 5.0, 0.1), 30e-3)
        for k, (net, lim) in enumerate((("UV_DRV", 1.0), ("FR_DRV", 1.0), ("UV_GATE", 0.1), ("FR_GATE", 0.1), ("RING1_BUF", 0.44))):
            R.check(f"7.{28 + k}", C, f"SETUP on, Mega in reset: {net}", f.net(net), "V",
                    ("<=", lim, "DS U7 input low 1.0 V min" if lim == 1.0 else "gate held off (0.1 V, fixed here)" if lim == 0.1
                     else "U4 output LOW (DS VOL 0.44 V)"))
        R.check("7.32b", C, "SETUP on, Mega in reset: VIN_PROT (the board is up: the check above is not a dead board)",
                f.net("VIN_PROT"), "V", (">=", 11.5, "S12 less the input path"))
        # each light supply alone, the Mega off (no SETUP, no USB)
        for k, (jack, kind, ch, stop) in enumerate((("J2", "S12", "UV", 70e-3), ("J3", "S24", "FR", 30e-3))):
            c = SW[ch]
            st = (UV_STRIP,) if ch == "UV" else (FR_STRIP,)
            f, _ = settle(nl, f"{kind} in {jack} alone, the Mega off", board(nl, (("L", jack, kind, False),), None, 0.0, strips=st,
                          sfx=False), stop, sense=[(c["q"], "D")], temp=25.0)
            R.check(f"7.{33 + 3 * k}", C, f"{kind} in {jack} alone, the Mega off: {c['rail']} (LED{'2' if ch == 'UV' else '3'} lit)",
                    f.net(c["rail"]) - f.net(c["pg"]), "V", (">=", 0.95 * (V_UV if ch == "UV" else V_FR), "DEC 12: the rail is live"))
            R.check(f"7.{34 + 3 * k}", C, f"{kind} in {jack} alone: {c['q']} drain current (strip off)", abs(f.isense(c["q"], "D")), "A",
                    ("<=", 10e-6, "DEC 12: IDSS 10 uA max at 25 C"))
            R.check(f"7.{35 + 3 * k}", C, f"{kind} in {jack} alone: VIN_PROT and V8_REG (nothing else powered), the higher",
                    max(f.net("VIN_PROT"), f.net("V8_REG")), "V", ("<=", 0.1, "DEC 12: nothing else powered (0.1 V, fixed here)"))
        # SETUP alone, UV and fridge outputs commanded on: their rails stay dead
        on = "PWL(0 0 25m 0 25.001m 5)"      # commanded on once the board is up (U8's VCAP start and soft start take ~15 ms)
        f, _ = settle(nl, "SETUP alone, both lights commanded on", board(nl, (("S", "J1", "S12", False),), 5.0, 0.1,
                      {"J14.D6": on, "J14.D7": on}, strips=(UV_STRIP, FR_STRIP)), 30e-3)
        R.check("7.39", C, "SETUP alone, both lights commanded on: UV_12V and FR_24V, the higher (dark)",
                max(f.net("UV_12V") - f.pin("Q5.S"), f.net("FR_24V") - f.pin("Q8.S")), "V",
                ("<=", 0.1, "DEC 12: their rails are dead (0.1 V, fixed here)"))

    def speaker():
        # NT1, VIN_PROT and +5V_SFX while the UV fades: S9 in J1 with the full load budget (one S12 per unit), S12 in J2 with the strip
        # (short lead: square current). Power-up first (both supplies ramp at t = 0; U9's VCAP start and soft start take
        # about 55 ms), then the UV duty steps every 1 ms tick (DEC 6: the fade) through 4 ticks. Run at 25 C: from a cold
        # start at 60 C the solver fails as VIN_SETUP passes 3 V (U8's start); the coupling has no temperature in it.
        per, ticks, t_pwm = 1 / F_PWM, (100, 160, 220, 280), 70e-3
        pts, t = ["0 0", f"{t_pwm:.9g} 0"], t_pwm
        for n in ticks:
            for _ in range(int(round(1e-3 / per))):
                on = n * COUNT
                pts += [f"{t + 2e-9:.9g} 5", f"{t + on:.9g} 5", f"{t + on + 2e-9:.9g} 0", f"{t + per:.9g} 0"]
                t += per
        wave = "PWL(" + " ".join(pts) + ")"
        st = (("UVS", "J7", 8.0, V_UV - R_PATH_UV * 8.0, V_UV_KNEE, N_UV_LED, L_LEAD_SHORT),)
        stop = t
        w = board(nl, (("S", "J1", "S9", False), ("U", "J2", "S12", False)), 5.0, 0.2, {"J14.D6": wave, "J14.D7": "low"},
                  LOADS_FULL, st)
        s = simulate(nl, "UV fading at 25 kHz with the board running", w, f".tran 5n {stop:.6g} 0 1u", tstop=stop, temp=25.0,
                     opts=OPTS_POWER, para=para_uv())
        tt = s.t()
        t0, t1 = t_pwm + 1e-3, stop
        uv = s.net("UV_12V")
        if uv[-1] - netp(s, "PGND_UV")[-1] < 11.0:
            raise SimError("the UV output was not up when the fade started")
        nt1 = netp(s, "PGND_UV")
        v5 = s.net("+5V_SFX")
        vp = s.net("VIN_PROT")
        win = [k for k in range(len(tt)) if tt[k] >= t0]
        R.info("7.40", C, "UV fading (8 A strip, 25 kHz, duty stepped every 1 ms): voltage across NT1 (PGND_UV - GND), peak",
               max(abs(nt1[k]) for k in win), "V")
        band = lambda y: math.sqrt(sum(dft_amp(tt, y, f, t0, t1) ** 2 / 2 for f in range(1000, 20001, 1000)))
        R.info("7.41", C, "the same: NT1 voltage in the speaker band (1-20 kHz harmonics of the 1 ms tick), rms", band(nt1), "V")
        R.info("7.42", C, "the same: VIN_PROT ripple, peak to peak", max(vp[k] for k in win) - min(vp[k] for k in win), "V")
        R.info("7.43", C, "the same: +5V_SFX ripple, peak to peak (U5 follows VIN_PROT by its DS line regulation only, ASSUMED at "
               "every frequency)", max(v5[k] for k in win) - min(v5[k] for k in win), "V")
        R.info("7.44", C, "the same: +5V_SFX in the speaker band (1-20 kHz), rms", band(v5), "V")
        # magnetic pick-up into the speaker pair, the UV lead carrying the strip current at 1, 4 and 25 kHz PWM (D = 0.5)
        for k, f in enumerate((1e3, 4e3, 25e3)):
            per = 1 / f
            n = 3
            stop = n * per
            w = switch_world(nl, "UV", 8.0, f"PULSE(0 5 {per / 4:.6g} 2n 2n {per / 2 - 2e-9:.6g} {per:.6g})", 7.6, L_LEAD_SHORT)
            s = simulate(nl, f"UV lead current at {f / 1e3:g} kHz PWM, D = 0.5", w, f".tran 2n {stop:.6g} 0 {min(per / 400, 100e-9):.4g}",
                         tstop=stop, temp=60.0, opts=OPTS_POWER, nodeset=op_guess("UV"))
            tt, il = s.t(), s.i("LW_UVS")
            a, b = stop - 2 * per, stop
            harm = [(m * f, dft_amp(tt, il, m * f, a, b)) for m in range(1, int(20e3 / f) + 1)]
            emf_band = math.sqrt(sum((2 * math.pi * fh * M_UV_SPK * ih) ** 2 / 2 for fh, ih in harm))
            emf_f = 2 * math.pi * f * M_UV_SPK * dft_amp(tt, il, f, a, b) / math.sqrt(2)
            R.info(f"7.{45 + k}", C, f"magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = {fmt(M_UV_SPK, 'H')}, ASSUMED "
                   f"geometry), 8 A at {f / 1e3:g} kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms"
                   + (" (none of its harmonics falls in the band)" if f > 20e3 else ""),
                   emf_band, "V", note=f"{20 * math.log10(max(emf_band, 1e-12) / SPK_FULL):.0f} dB below the amplifier's 1.35 W full "
                   f"scale; at the PWM frequency itself {fmt(emf_f, 'V')} rms")

    def bounce():
        # Ground bounce: NT1 (PGND_UV to GND, at U7's GND pin) carries only Q5's gate-drive current (the UV supply is
        # isolated: its current returns through J2's sleeve). Q5 switching 8 A at 25 kHz, D = 0.5, 60 C, the 20 nH
        # switching loop (half of it in Q5's source, ASSUMED split), NT1 at the model's 1 nH and at 10 nH (a long, thin tie).
        per = 1 / F_PWM
        n = 320
        stop = 6 * per
        for k, lnt in enumerate((1e-9, 10e-9)):
            w = switch_world(nl, "UV", 8.0, pwm(n), 7.6, L_LEAD_SHORT)
            s = simulate(nl, f"UV PWM, NT1 {lnt * 1e9:g} nH", w, f".tran 1n {stop:.6g} 0 2n", tstop=stop,
                         iparams={"NT1": f"l={lnt:.3g}"}, temp=60.0, para=para_uv(), opts=OPTS_POWER, nodeset=op_guess("UV"),
                         sense=[("Q5", "D")])
            t, pg = s.t(), netp(s, "PGND_UV")
            vg, idq = s.pin("Q5.G"), s.isense("Q5", "D")
            die = [g - d for g, d in zip(vg, s._get("l_q5_s"))]     # VGS at the die, inside the source inductance
            net = [g - d for g, d in zip(vg, pg)]                     # VGS against the PGND_UV net (Q5's source pad)
            t0 = stop - 3 * per
            offs = [2e-6 + n * COUNT + j * per for j in range(6)]
            ons = [2e-6 + j * per for j in range(8)]
            cross_up, net_hi, i_hi, settled = 0, 0.0, 0.0, 0.0
            for e in offs:
                if e < t0:
                    continue
                nxt = min(x for x in ons if x > e)
                ks = [j for j in range(len(t)) if e <= t[j] < nxt]
                kb = next((j for j in ks if die[j] < 1.0), None)
                if kb is not None:
                    cross_up += sum(1 for j in ks if j > kb and die[j - 1] < 1.0 <= die[j])
                ka = next((j for j in ks if net[j] < 0.5), None)
                if ka is not None:
                    net_hi = max([net_hi] + [net[j] for j in ks if j >= ka])
                    i_hi = max([i_hi] + [abs(idq[j]) for j in ks if j >= ka])
                settled = max([settled] + [abs(die[j]) for j in ks if t[j] >= e + 1e-6])
            win = [j for j in range(len(t)) if t[j] >= t0]
            R.check(f"7.{48 + 3 * k}", C, f"Q5 switching 8 A at 25 kHz, NT1 {lnt * 1e9:g} nH: times Q5's VGS at the die rises back through "
                    "1.0 V once it has fallen under it (until the next turn-on)", float(cross_up), "",
                    ("<=", 0.0, "DEC 13: Q5 VGS from coupling under VGS(th) min, about 1.0 V at 60 C"),
                    note=f"three periods; from 1 us after turn-off on, |VGS| at the die at most {fmt(settled, 'V')}")
            R.info(f"7.{49 + 3 * k}", C, f"the same, NT1 {lnt * 1e9:g} nH: Q5's VGS against the PGND_UV net (its source pad), the highest "
                   "once it has fallen under 0.5 V", net_hi, "V", ("<=", 1.0, "VGS(th) min about 1.0 V at 60 C"),
                   note=f"a bump of about 15 ns at the turn-off edge: the voltage across the 10 nH of switching loop in Q5's source "
                        f"(ASSUMED), not seen at the die; the drain current stays within {fmt(i_hi, 'A')} through it, and with no loop "
                        "inductance there is no bump")
            R.info(f"7.{50 + 3 * k}", C, f"the same, NT1 {lnt * 1e9:g} nH: voltage across NT1 (PGND_UV - GND), the largest",
                   max(abs(pg[j]) for j in win), "V", note=f"{fmt(min(pg[j] for j in win), 'V')} to {fmt(max(pg[j] for j in win), 'V')}: "
                   "the gate current's own L di/dt, inside Q5's gate loop, so not added to Q5's VGS at the die")

    for fn in (coupling, states, speaker, bounce):
        R.floating(f"7.F{fn.__name__[:2]}", C, guarded(R, f"7.E{fn.__name__[:2]}", C, fn))


# ---- circuit 8: DC checks: sound-board lines (DEC 7.3, 7.4), U6, the button clamp (DEC 8), U11, VIN_PROT / VIN_MEGA ---------
PULL_LOW = ("J19.D27", "J19.D28", "J19.D29", "J19.D30", "J19.D31", "J19.D32", "J19.D33")   # DEC 7.3: D9-D15, one per line
PULL_LOW_D = ("D9", "D10", "D11", "D12", "D13", "D14", "D15")
U2_LINES = ("RST", "UG", "VOL+", "VOL-", "T0", "T1", "T2")


def logic_world(nl, pins=None, sfx_kw=None, button=None, staff=None, sfx=True):
    """The 5 V side alone: +5V_SFX and the Mega's 5 V as ideal sources, the sound board model, the Mega pins asked;
    the walk stops at the supply rails (VIN_PROT, V8_REG, +5V, +5V_SFX, VIN_MEGA)."""
    w = World(nl, stop={"+5V_SFX", "VIN_MEGA", "+5V", "VIN_PROT", "V8_REG"})
    w.add("VW_SFX5", ["U2.VIN", "0"], "DC 5")
    mega(w, vin_load=0, v5=5.0, cap=False)
    for spec, st in (pins or {}).items():
        mega_pin(w, spec, re.sub(r"[^A-Za-z0-9]", "", spec), st)
    for spec in ("J14.D2", "J14.D3", "J19.D25", "J19.D26", "J15.D19", "J17.A0"):
        if spec not in (pins or {}):
            w.add(f"RW_K{re.sub(r'[^A-Za-z0-9]', '', spec)}", [spec, "0"], "1e8")
    if sfx:
        sfx_board(w, **(sfx_kw or {}))
    if button is not None:
        w.add("VW_BTN", ["J4.4", "0"], f"DC {button:.6g}")
    if staff is not None:
        w.add("VW_STAFF", ["J8.1", "0"], f"DC {staff:.6g}")
    return w


def c8_dc(R, nl):
    C = "8. DC: Mega pins -> D9-D15 / U6 -> the sound board; BTN_EXT / STAFF_EXT clamps; U11 and the SETUP rails"

    def lines():
        low = {p: "low" for p in PULL_LOW}
        for cid, temp, hid in (("8.01", 25.0, "15.10"), ("8.02", 0.0, "15.11")):
            s = simulate(nl, f"pull-low lines LOW at {temp:g} C", logic_world(nl, low), ".op", temp=temp, opts=OPTS_SIGNAL)
            v = max(s.pin(f"U2.{p}") for p in U2_LINES)
            R.check(cid, C, f"Mega LOW on D27-D33: highest sound-board pin (the 1N4148's VF at 33 uA), {temp:g} C", v, "V",
                    ("<=", 0.99, "DEC 13: LOW <= 0.99 V (VS1000 VIL)"), hid, ("two", 0.05, 0.0))
        high = {p: "high" for p in PULL_LOW}
        # The 1N4148 model's junction (is 2.52 nA at 25 C) leaks on its own at 85 C, on top of the subcircuit's ileak: measure
        # it at the bias the lines see (about 1.6 V reversed, ileak 0) and take it off, so each diode leaks the figure named.
        vj = NgSpice.get().run(["* 1N4148 junction leakage"] + MODELS_TEXT.splitlines()
                               + ["VR k 0 1.6", "X1 0 k D1N4148 ileak=0", ".temp 85", ".op"])
        ij = -vj["vr#branch"][0]
        R.info("8.03j", C, "1N4148 model: its junction's own reverse current at 85 C, 1.6 V (ileak 0), taken off the leakage set "
               "in 8.03 / 8.04", ij, "A", note="first run: not taken off, so 8.03 / 8.04 read about 22 mV high (216 nA x 100k)")
        for cid, ileak, hid in (("8.03", 0.9604e-6, "15.07"), ("8.04", 3e-6, None)):
            ip = {d: f"ileak={ileak - ij:.6g}" for d in PULL_LOW_D}
            w = logic_world(nl, high)
            s = simulate(nl, f"pull-low lines HIGH, leakage {ileak:.3g} A", w, ".op", iparams=ip, temp=85.0, opts=OPTS_SIGNAL)
            v = max(s.pin(f"U2.{p}") for p in U2_LINES)
            iovdd = s._get(w.n("~sfx33"))
            lim = ("<=", iovdd + 0.3, f"DEC 13: sound-board pins <= IOVDD + 0.3 V (IOVDD {fmt(iovdd, 'V')} in this run)")
            if hid:
                R.check(cid, C, f"Mega HIGH on D27-D33, 1N4148 leakage {fmt(ileak, 'A')} (85 C, hand 15.05): highest sound-board pin",
                        v, "V", lim, hid, DC_RD, guard=["pin at most"])
            else:
                R.info(cid, C, f"Mega HIGH on D27-D33, 1N4148 leakage {fmt(ileak, 'A')} each, the boundary leakage: 0.3 V over the 100k "
                       f"pull-up = 3.0 uA (DEC 7.3's requirement), where a pin reaches IOVDD + 0.3 V ({fmt(iovdd + 0.3, 'V')}): "
                       "highest sound-board pin", v, "V",
                       note="sits on DEC 13's IOVDD + 0.3 V by construction: it shows the boundary, it is not a finding")

    def buffer():
        for k, (tx, act) in enumerate((("high", "idle"), ("low", "low"))):
            s = simulate(nl, f"sound board TX {tx}, ACT {act}", logic_world(nl, sfx_kw={"tx": tx, "act": act}), ".op", opts=OPTS_SIGNAL)
            if tx == "high":
                R.check("8.05", C, "VS1000 TX HIGH at U6 1A (under R27 470k and U6's input)", s.net("SFX_TX_3V3"), "V",
                        (">=", 2.0, "DS U6 VIH 2.0 V (DEC 13: VOH >= 2.31 V against it)"))
                R.check("8.06", C, "TX HIGH: the Mega's RX1 (D19) through U6 and R29", s.net("SFX_TX"), "V", (">=", 3.0, "Mega VIH 0.6 x 5 V (hand 15.17)"))
                R.check("8.07", C, "ACT idle: SFX_ACT_3V3 (100k pull-up against R28 470k)", s.net("SFX_ACT_3V3"), "V",
                        (">=", 2.0, "DS U6 VIH 2.0 V"), "15.24", DC_R, guard=["undriven ACT"])
                R.check("8.08", C, "ACT idle: the Mega's A0", s.net("SFX_ACT"), "V", (">=", 3.0, "Mega VIH 0.6 x 5 V"))
            else:
                R.check("8.09", C, "TX LOW: the Mega's D19", s.net("SFX_TX"), "V", ("<=", 1.5, "Mega VIL 0.3 x 5 V (hand 15.32)"))
                R.check("8.10", C, "ACT LOW: the Mega's A0", s.net("SFX_ACT"), "V", ("<=", 1.5, "Mega VIL 0.3 x 5 V"))
        w = logic_world(nl, sfx=False)
        w.add("IW_U6LK", ["0", "U6.1A"], "DC 1u", dc=False)          # DS U6 input leakage 1 uA (hand 15.28 takes it)
        s = simulate(nl, "sound board unplugged", w, ".op", opts=OPTS_SIGNAL)
        R.check("8.11", C, "sound board unplugged: U6 1A (R27 470k against U6's 1 uA input leakage)", s.net("SFX_TX_3V3"), "V",
                ("<=", 0.8, "DS U6 VIL 0.8 V: reads LOW"), "15.28", DC_R, guard=["unplugged"])

    def button():
        sense = [("R31", "1"), ("R32", "1"), ("D5", "K")]
        s = simulate(nl, "24 V on BTN_EXT", logic_world(nl, button=24.0, sfx=False), ".op", sense=sense, opts=OPTS_SIGNAL)
        i31, i32 = abs(s.isense("R31", "1")), abs(s.isense("R32", "1"))
        R.check("8.12", C, "24 V on BTN_EXT: D2 pin above the Mega's VCC", s.net("BTN_IN") - s.net("+5V_MEGA"), "V",
                ("<=", 0.4, "DEC 13: pin <= VCC + 0.4 V"), "15.36", ("two", 0.10, 0.0), guard=["pin under VCC + 0.4"])
        R.check("8.13", C, "24 V on BTN_EXT: R32 current (the clamp's)", i32, "A", ("<=", 5e-3, "DEC 13: clamp current <= 5 mA"), "15.35",
                ("two", 0.05, 0.0), guard=["R32 current"])
        R.check("8.14", C, "24 V on BTN_EXT: R31 current", i31, "A", None, "15.38", DC_R, guard=["R31 current"])
        R.check("8.15", C, "24 V on BTN_EXT: R31 power", i31 ** 2 * rval(nl, "R31"), "W", ("<=", 0.25, "0.25 W part (ASSUMED, DEC 8)"), "15.40",
                ("two", 0.02, 0.0), guard=["R31 power"])
        R.check("8.16", C, "24 V on BTN_EXT: R32 power", i32 ** 2 * rval(nl, "R32"), "W", ("<=", 0.25, "0.25 W part (ASSUMED, DEC 8)"), "15.41",
                ("two", 0.10, 0.0), guard=["R32 power"])
        s = simulate(nl, "12 V on BTN_EXT", logic_world(nl, button=12.0, sfx=False), ".op", sense=sense, opts=OPTS_SIGNAL)
        R.check("8.17", C, "12 V on BTN_EXT: R32 current", abs(s.isense("R32", "1")), "A", ("<=", 5e-3, "DEC 13"), "15.42",
                ("two", 0.10, 0.0), guard=["12 V on the wire"])
        s = simulate(nl, "24 V on STAFF_EXT", logic_world(nl, staff=24.0, sfx=False), ".op", opts=OPTS_SIGNAL)
        R.check("8.18", C, "24 V on STAFF_EXT (J8): D3 pin above the Mega's VCC", s.net("STAFF_BTN") - s.net("+5V_MEGA"), "V",
                ("<=", 0.4, "DEC 13: pin <= VCC + 0.4 V"))

    def rails():
        sense = [("U11", "IN"), ("U11", "OUT"), ("U11", "GND")]
        f, _ = settle(nl, "S9 at 8.55 V, full load, U11 at its 7.6 V minimum", lambda ramp: board(nl, (("S", "J1", "S9min", False),), 5.0, 0.2,
                      loads=LOADS_FULL, ramp=ramp), 30e-3, iparams={"U11": "vset=7.6"})
        R.check("8.19", C, "8.55 V in, 1.26 A rings + 1.0 A sound + 0.2 A Mega: VIN_PROT", f.net("VIN_PROT"), "V",
                (">=", 7.0, "DEC 13: VIN_PROT >= 7.0 V"), "5.05", ("two", 0.02, 0.0), guard=["VIN_PROT"])
        R.check("8.20", C, "the same, U11 at its 7.6 V minimum: VIN_MEGA (the lowest)", f.pin("J16.VIN"), "V",
                (">=", 7.0, "DEC 13: VIN_MEGA >= 7.0 V"), "5.10", ("two", 0.03, 0.0), guard=["VIN_MEGA (a)"])
        R.check("8.21", C, "the same: +5V (U3 at 1.26 A)", f.net("+5V"), "V", (">=", 4.8, "DEC 13: 4.8-5.2 V"))
        R.check("8.22", C, "the same: +5V_SFX (U5 at 1.0 A)", f.net("+5V_SFX"), "V", (">=", 4.8, "DEC 13: 4.8-5.2 V"))
        f, _ = settle(nl, "S12, Mega 0.1 A, U11 at its 8.4 V maximum", lambda ramp: board(nl, (("S", "J1", "S12", False),), 5.0, 0.1, ramp=ramp), 30e-3,
                      iparams={"U11": "vset=8.4"})
        R.check("8.23", C, "12.24 V in, Mega 0.1 A, U11 at its 8.4 V maximum: VIN_MEGA (the highest; U11 regulates over the whole "
                "SETUP range, so the input does not move it)", f.pin("J16.VIN"), "V", ("<=", 8.4, "DEC 13: VIN_MEGA <= 8.4 V"), "5.18",
                ("two", 0.03, 0.0), guard=["VIN_MEGA max"])
        for k, (vin, kind, t_air, hl, ht) in enumerate(((12.24, "S12", 60.0, "5.29", "5.31"), (12.24, "S12", 50.0, None, "5.30"),
                                                       (9.45, "S9", 60.0, "5.26", "5.28"))):
            f, _ = settle(nl, f"U11 at {vin:g} V in, Mega 0.2 A", lambda ramp: board(nl, (("S", "J1", kind, False),), 5.0, 0.2, ramp=ramp), 30e-3,
                          iparams={"U11": "vset=7.6"}, sense=sense, temp=t_air)
            p = f.net("VIN_PROT") * f.isense("U11", "IN") + f.pin("U11.OUT") * f.isense("U11", "OUT")
            if hl:
                R.check(f"8.{24 + 2 * k}", C, f"U11 at {vin:g} V in, 0.2 A Mega + U7 + R42, Vout at its 7.6 V minimum: loss", p, "W", None,
                        hl, ("upper", 0.10, 0.7), guard=["U11 loss", f"{vin:g} V in"], note="the hand takes a 20-30 mA ground current")
            R.check(f"8.{25 + 2 * k}", C, f"U11 junction at {vin:g} V in, {t_air:g} C air (50 C/W)", t_air + RTH_U11 * p, "C",
                    ("<=", 125.0, "DEC 13: U11 Tj <= 125 C"), ht, ("rise_upper", 0.10, t_air, 0.7), guard=["U11 Tj", f"{t_air:g} C"])

    def input_fets():
        for k, (amps, t_air, hid, lim) in enumerate(((3.0, 60.0, "11.02", 125.0), (13.5, 60.0, "11.19", 175.0))):
            def mk(ip, amps=amps):
                w = World(nl, stop={"VIN_PROT"})
                adapter(w, "S", "J1", "S12" if amps < 5 else "S12hi")
                w.add("BW_LOAD", ["Q2.S", "0"], f"I={amps:.6g}*tanh(V({w.n('Q2.S')})/0.5)", dc=False)
                w.add("RW_LOADK", ["Q2.S", "0"], "1e4")
                s = simulate(nl, f"Q1/Q2 at {amps:g} A", w, ".op", iparams=ip, sense=[("Q1", "D"), ("Q2", "D")], temp=t_air,
                             opts=OPTS_POWER, nodeset=board_guess((("S", "J1", "S12", False),)))
                if s.net("VIN_PROT") < 10.0:
                    raise SimError(f"SETUP input not on at {amps:g} A (VIN_PROT {s.net('VIN_PROT'):.2f} V): a wrong operating point")
                return s
            s, th = thermal(nl, mk, ["Q1", "Q2"], t_air, rth=RTH_SMALL)
            R.check(f"8.{30 + k}", C, f"Q1 / Q2 at {amps:g} A{' (adapter overload)' if amps < 5 else ' (the double fault, until F1 trips)'}, "
                    f"{t_air:g} C air, 125 C/W: the hotter junction", max(th["Q1"][1], th["Q2"][1]), "C",
                    ("<=", lim, f"DEC 13: Tj <= {lim:g} C"), hid, ("rise", 0.30, t_air), guard=["3.0 A"] if amps < 5 else ["Tj if it lasted"])

    for fn in (lines, buffer, button, rails, input_fets):
        R.floating(f"8.F{fn.__name__[:2]}", C, guarded(R, f"8.E{fn.__name__[:2]}", C, fn))


# ---- circuit 9: every mis-plug row of DEC 11 (1-41) and "two supplies at once" ------------------------------------------
# Each row is run electrically, whether or not the plug fits (DEC 11, rev 3.2: "The simulation still runs every row
# electrically"). Every run is scanned against every rated part it reaches (stress() below); a row DEC 11 calls harmless
# FAILS if any rating is broken. Rows DEC 11 calls "not shown harmless", and rows that are impossible or off the board,
# are shown as INFO with what the simulation found.
JACK["MJ"] = ("~mj_in", "0")          # the Mega's own DC jack (off our board): its M7 diode feeds the Mega's VIN
DIODE_RATING = {"SB560": (60.0, 5.0), "1N5819": (40.0, 1.0), "BAT85": (30.0, 0.2), "1N4148": (75.0, 0.15)}   # DS VR, IF(AV)
FUSE_HOLD = {"MF-R300": 3.0, "MF-R185": 1.85, "ATOF": 7.5}
ON_LATE = "PWL(0 0 25m 0 25.001m 5)"  # the Mega turns a light fully on once the board is up
REV_LIMIT = -1.0                      # electrolytic reverse voltage: no rating stated; flagged past -1 V (ASSUMED)


PIN_OF = {"VIN_MEGA": "J16.VIN", "PGND_UV": "Q5.S", "PGND_FR": "Q8.S", "V8_REG": "U11.OUT"}


def netp(s, name):
    """A net read through a part pin that sits on it, so a net merged away by a planted fault (mutants.py) still reads as
    whatever that pin is now joined to, instead of stopping the check."""
    return s.pin(PIN_OF[name]) if name in PIN_OF else s.net(name)


def isense0(s, ref, pin):
    """A sensed pin current; 0 if the part is not in the run (removed, or both pins on one net by a planted fault)."""
    if ref not in s.parts:
        t = s.t()
        return [0.0] * len(t)
    return s.isense(ref, pin)


def rval(nl, ref):
    """A resistor's value as the netlist gives it (so a fault planted in the netlist reaches the check's arithmetic)."""
    m = re.match(r"\s*[0-9.]+\s*[kKM]?(?:\s*ohm)?", nl["parts"][ref]["value"])
    return parse_resistor(m.group(0))


def param_value(name):
    m = re.search(rf"\b{name}\s*=\s*([0-9.eE+-]+[a-zA-Z]*)", MODELS_TEXT)
    if not m:
        raise SimError(f"no .param {name} in models.lib")
    return spice_num(m.group(1))


def stress_sense(nl):
    out = []
    for r, p in nl["parts"].items():
        if p.get("fitted") is False:
            continue
        if p["kind"] == "diode":
            out.append((r, "A"))
        elif p["kind"] in ("tvs_bidirectional", "fuse"):
            out.append((r, "1"))
    return out


def m7_diode(w):
    """The Mega's M7 (1N4007 class, ASSUMED VF 0.94 V at 1 A) from its jack to its VIN pin."""
    w.lines.append(".model DM7 D(is=1e-8 n=1.9 rs=0.04)")
    w.add("DW_M7", ["~mj_in", "J16.VIN"], "DM7")
    w.add("RW_MJK", ["~mj_in", "0"], "1e6")


def stress(s, nl, adapters, frac=0.8, mega_ok=False):
    """Every rating this run reaches. Returns (harm, events): harm = a rating broken; events = protection acting
    (a fuse over its hold current, a supply at its current limit), which is not harm by itself."""
    t = s.t()
    t0, t1 = t[-1] * frac, t[-1]
    avg = lambda y: integrate(t, y, t0, t1) / (t1 - t0)
    d = lambda a, b: [x - y for x, y in zip(s.pin(a), s.pin(b))]
    harm, ev = [], []
    for ref in sorted(s.parts):
        part = nl["parts"][ref]
        kind, val = part["kind"], part["value"]
        if kind in ("capacitor", "capacitor_polarised"):
            m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", val)
            v = d(f"{ref}.1", f"{ref}.2")
            if m and max(abs(x) for x in v) > float(m.group(1)):
                harm.append(f"{ref} {fmt(max(abs(x) for x in v), 'V')} over its {m.group(1)} V")
            if kind == "capacitor_polarised" and min(v) < REV_LIMIT:
                harm.append(f"{ref} reversed to {fmt(min(v), 'V')} (no reverse rating stated)")
        elif kind == "nmos":
            vds, vgs = d(f"{ref}.D", f"{ref}.S"), d(f"{ref}.G", f"{ref}.S")
            if max(vds) > 60.0:
                harm.append(f"{ref} VDS {fmt(max(vds), 'V')} over 60 V")
            if max(vgs) > 20.0 or min(vgs) < -20.0:
                harm.append(f"{ref} VGS {fmt(max(vgs, key=abs), 'V')} beyond +/-20 V")
        elif kind == "diode":
            key = next((k for k in DIODE_RATING if k in val), None)
            if key:
                vr = max(d(f"{ref}.K", f"{ref}.A"))
                if vr > DIODE_RATING[key][0]:
                    harm.append(f"{ref} reverse {fmt(vr, 'V')} over {DIODE_RATING[key][0]:g} V")
                ia = avg(s.isense(ref, "A"))
                if ia > DIODE_RATING[key][1]:
                    harm.append(f"{ref} {fmt(ia, 'A')} average over its {fmt(DIODE_RATING[key][1], 'A')}")
        elif kind == "tvs_bidirectional":
            ia = abs(avg(s.isense(ref, "1")))
            if ia > 1e-3:
                harm.append(f"{ref} clamping continuously ({fmt(ia, 'A')})")
        elif kind == "fuse":
            hold = next((h for k, h in FUSE_HOLD.items() if k in val), None)
            ia = abs(avg(s.isense(ref, "1")))
            if hold and ia > hold:
                ev.append(f"{ref} at {fmt(ia, 'A')}, over its {hold:g} A hold (it trips: protection acting)")
        elif ref in ("U8", "U9", "U10"):
            vs = d(f"{ref}.VS", f"{ref}.GND")
            if max(vs) > 65.0 or min(vs) < -65.0:
                harm.append(f"{ref} VS {fmt(max(vs, key=abs), 'V')} beyond +/-65 V")
            gs = d(f"{ref}.GATE", f"{ref}.SRC")
            if max(gs) > 15.0:
                harm.append(f"{ref} GATE-SRC {fmt(max(gs), 'V')} over 15 V")
        elif ref == "U11":
            vi = d("U11.IN", "U11.GND_2")
            k0 = next(k for k in range(len(t)) if t[k] >= t0)
            if max(vi) > 60.0 or max(vi[k0:]) > 26.0:
                harm.append(f"U11 input {fmt(max(vi), 'V')} (26 V continuous, 60 V for 100 ms)")
        elif ref in ("U3", "U5"):
            vi = d(f"{ref}.VIN", f"{ref}.GND")
            if max(vi) > 36.0:
                harm.append(f"{ref} input {fmt(max(vi), 'V')} over 36 V")
        elif ref == "U7":
            vi = d("U7.VDD", "U7.GND")
            if max(vi) > 20.0:
                harm.append(f"U7 VDD {fmt(max(vi), 'V')} over 20 V")
        elif ref in ("U4", "U6"):
            vi = d(f"{ref}.VCC", f"{ref}.GND")
            if max(vi) > 7.0:
                harm.append(f"{ref} VCC {fmt(max(vi), 'V')} over 7 V")
    if "J16" in s.parts or True:
        try:
            vm = max(netp(s, "VIN_MEGA"))
            if vm > 15.0:
                (ev if mega_ok else harm).append(f"the Mega's VIN {fmt(vm, 'V')} over its 15 V (the Mega, not our board)")
        except SimError:
            pass
    for a in adapters:
        ia = abs(avg(s.i(f"VW_{a[0]}")))
        if ia > 0.9 * SUPPLY[a[2]][1]:
            ev.append(f"{a[2]} at its {SUPPLY[a[2]][1]:g} A limit ({fmt(ia, 'A')}; its behaviour there is not stated)")
    return harm, ev


def c9_misplug(R, nl):
    C = "9. Mis-plug rows 1-41 (DEC 11) and two supplies at once"
    SENSE = stress_sense(nl)
    LO = {"J14.D6": "low", "J14.D7": "low"}

    class case:
        """One scenario: a run that cannot be simulated becomes an ERROR row of its own, and the next scenario still runs."""

        def __init__(self, cid):
            self.cid = cid

        def __enter__(self):
            return self

        def __exit__(self, et, e, tb):
            if et is not None and issubclass(et, SimError):
                R.error(f"{self.cid}E", C, str(e)[:400])
                return True
            return False

    nt2 = []                            # (run, highest, steady, I2t) of the current through NT2 and the PGND_FR link, every run
    start = []                          # (run, net, volts): the net furthest from 0 V at the start of each power-up
    NETS = sorted({n_ for p_ in nl["parts"].values() for n_ in p_["pins"].values() if n_ and n_ != "GND"})

    def run(title, adapters, stop, pins=None, strips=(), links=(), extra=None, mega5=5.0, mvin=0.1, loads=None, temp=25.0,
            iparams=None, sense=(), sfx=True, fast_first=False, live=None):
        """Power-up from 0 V: the supplies rise over 1 ms (a live plug-in's faster edge is circuits 1-3's subject), with
        time steps of at most 10 us (a coarser step let a floating source node ring to -56 V in row 41's first run).
        If the solver cannot get through it, the ramp and the step limit are changed (each retry is logged): the states
        the checks read do not depend on them."""
        err = None
        rungs = [(1e-3, 10e-6, None, 1.0), (20e-6, 10e-6, None, 1.0), (1e-3, stop / 1000, None, 1.0),
                 (1e-3, 10e-6, 32e-3, 1.5), (200e-6, stop / 1000, 32e-3, 0.7), (5e-3, 10e-6, 18e-3, 1.25)]
        if fast_first:                  # the source's 20 us edge first (the adapter's capacitor still sets the rise)
            rungs[0], rungs[1] = rungs[1], rungs[0]
        for ramp, tmax, on_t, slow in rungs:
            pp = dict(pins if pins is not None else (LO if mega5 is not None else {}))
            if on_t:                    # the light switched on at another moment, over 10 us (logged)
                pp = {k: (f"PWL(0 0 {on_t:.6g} 0 {on_t + 10e-6:.6g} 5)" if v == ON_LATE else v) for k, v in pp.items()}
            ad = []
            for a_ in adapters:         # an explicit slow ramp 'PWL(0 0 T V)' is stretched by `slow` (logged)
                m = re.fullmatch(r"PWL\(0 0 ([0-9.e+-]+m?) ([0-9.]+)\)", a_[4]) if len(a_) > 4 and a_[4] else None
                ad.append(a_[:4] + (f"PWL(0 0 {spice_num(m.group(1)) * slow:.6g} {m.group(2)})",) + a_[5:] if m else a_)
            w = board(nl, tuple(ad), mega5, mvin, pp, loads, strips, links, sfx, extra, ramp=ramp, live=live)
            # a part with every pin on GND (a planted fault can do that to NT1) is not in the run: nothing to sense
            sen = [(r_, p_) for r_, p_ in list(SENSE) + list(sense) + [("NT2", "1")] if nl["parts"][r_].get("fitted", True) is not False
                   and any(n_ not in (None, "GND") for n_ in nl["parts"][r_]["pins"].values())]
            try:
                s_ = simulate(nl, title, w, f".tran {stop / 5000:.4g} {stop:.6g} 0 {tmax:.4g}", tstop=stop, temp=temp,
                              opts=OPTS_POWER, sense=sen, iparams=iparams, nodeset={n_: 0.0 for n_ in NETS})
                if not live:
                    start.append((title,) + max(((n_, s_.net(n_)[0]) for n_ in NETS if node(n_) in s_.vec),
                                                key=lambda x: abs(x[1])))
                s_.variant = (f"supplies rise over {ramp * 1e6:g} us, steps <= {tmax * 1e6:g} us"
                              + (f", light switched on at {on_t * 1e3:g} ms" if on_t else "")
                              + (f", the slow ramp x{slow:g}" if slow != 1 else ""))
                t_, i_ = s_.t(), isense0(s_, "NT2", "1")
                nt2.append((title, max(abs(x) for x in i_), abs(integrate(t_, i_, 0.8 * t_[-1], t_[-1])) / (0.2 * t_[-1]),
                            integrate(t_, [x * x for x in i_])))
                return s_
            except SimError as e:
                if not re.search(r"timestep too small", str(e), re.I):
                    raise
                err = e
                FLOATING_LOG.pop()
                RETRY_LOG.append((title, f"plug-in ramp {ramp * 1e6:g} us, step limit {tmax * 1e6:g} us"
                                  + (f", light on at {on_t * 1e3:g} ms" if on_t else "") + (f", slow ramp x{slow:g}" if slow != 1 else "")
                                  + " failed; retried"))
        raise err

    def last(y):
        return y[-1]

    IREV = {"U8": "irev=150u", "U9": "irev=150u", "U10": "irev=150u"}   # DS I(REV) max 150 uA (lm74502.txt line 258)

    def rev_current(cid, row, s, tag, kind, u, div):
        """Current drawn from a reversed supply, against what the parts on it may draw by their ratings: the LM74502's
        I(REV) max, the OV divider (netlist values) and the TVS's leakage (M.70's 1 uA, ASSUMED)."""
        rd = rval(nl, div[0]) + rval(nl, div[1])
        v = SUPPLY[kind][0]
        lim = 150e-6 + v / rd + 1e-6
        R.info(cid, C, f"row {row}: current drawn from the reversed {kind} ({u} at its DS I(REV) maximum, plus the OV divider "
               f"{div[0]} + {div[1]})", abs(last(s.i(f"VW_{tag}"))), "A",
               ("<=", lim, f"DS I(REV) 150 uA max + {v:g} V / {fmt(rd, 'ohm')} ({div[0]} + {div[1]}) + 1 uA TVS (M.70, ASSUMED)"),
               note=f"{u}'s VS pin alone: {fmt(abs(last(s.isense(u, 'VS'))), 'A')}. DEC 11 gives no figure for this row: shown, "
                    "not gated (the bound is the model's own parts)")

    def dpow(s, ref):
        t = s.t()
        if ref not in s.parts:
            return 0.0
        pd = [i * (va - vk) for i, va, vk in zip(s.isense(ref, "A"), s.pin(f"{ref}.A"), s.pin(f"{ref}.K"))]
        return integrate(t, pd, t[-1] * 0.8, t[-1]) / (t[-1] * 0.2)

    def verdict(cid, row, what, s, adapters, harmless=True, why="", mega_ok=False):
        harm, ev = stress(s, nl, adapters, mega_ok=mega_ok)
        note = ("; ".join(harm + ev) or "no rating reached") + f" [run: {getattr(s, 'variant', '?')}]"
        if harmless:
            R.check(cid, C, f"row {row}: {what}: ratings broken", float(len(harm)), "", ("<=", 0.0, "DEC 11: harmless"), note=note)
        else:
            R.info(cid, C, f"row {row}: {what}: ratings broken ({why})", float(len(harm)), "", ("<=", 0.0, "a harmless row"), note=note)
        return harm, ev

    UVS = ("UVS", "J7", 8.0, V_UV - R_PATH_UV * 8.0, V_UV_KNEE, N_UV_LED, L_LEAD_UV)
    FRS = ("FRS", "J12", I_FR, V_FR - R_PATH_FR * I_FR, V_FR_KNEE, N_FR_LED, L_LEAD_FR)
    Q5ON = {"J14.D6": ON_LATE, "J14.D7": "low"}
    Q8ON = {"J14.D6": "low", "J14.D7": ON_LATE}
    UVT, SUT = 90e-3, 40e-3            # run lengths: the UV input's soft start takes ~55 ms; SETUP and FRIDGE ~15-30 ms
    rail = lambda s, a, b: [x - y for x, y in zip(netp(s, a), netp(s, b))]

    def setup_rows():
        with case("9.01"):
            a = (("S", "J1", "S9min", False),)
            s = run("row 1: S9 at 8.55 V in J1, full load", a, SUT, loads=LOADS_FULL, mvin=0.2, iparams={"U11": "vset=7.6"})
            verdict("9.01a", 1, "S9 (8.55 V) in J1, rings 1.26 A, sound 1.0 A, Mega 0.2 A", s, a)
            R.check("9.01b", C, "row 1: VIN_PROT", last(netp(s, "VIN_PROT")), "V", (">=", 7.0, "DEC 13: >= 7.0 V"), "16.01",
                    ("two", 0.02, 0.0), guard=["VIN_PROT"])
            R.check("9.01c", C, "row 1: VIN_MEGA (U11 at its 7.6 V minimum)", last(netp(s, "VIN_MEGA")), "V", (">=", 7.0, "DEC 13: >= 7.0 V"),
                    "16.02", ("two", 0.03, 0.0), guard=["VIN_MEGA"])
        with case("9.01d"):
            # start-up from S9 at its lowest: 8.55 V, held at 2.2 A (the bottom of DEC 11's 2.2-3 A hiccup range, held steady),
            # no output capacitor in the adapter, U3 and U5 at their 5 A DS-maximum limit inception (their start-up surge, 1.13b)
            a = (("S", "J1", "S9min2", False, None, 0.0),)
            s = run("row 1: S9 at 8.55 V, 2.2 A, no adapter capacitor, OKIs at 5 A, powering up", a, SUT,
                    iparams={"U3": "ilim=5", "U5": "ilim=5"}, mvin=0.1)
            t, vp, v5, vs5 = s.t(), netp(s, "VIN_PROT"), s.net("+5V"), s.net("+5V_SFX")
            k7 = next((k for k in range(len(t)) if vp[k] >= 7.0), None)
            kup = next((k for k in range(len(t)) if v5[k] >= 4.9 and vs5[k] >= 4.9), None)
            R.info("9.01d", C, "row 1 power-up (S9 8.55 V, 2.2 A, no adapter capacitor, OKIs at 5 A): VIN_PROT lowest from its first 7 V "
                   "until +5V and +5V_SFX are up", min(vp[k7:kup + 1]) if None not in (k7, kup) and kup >= k7 else None, "V",
                   (">=", 7.0, "OKI-78SR-5 7 V minimum (DS)"),
                   note=f"S9 at {fmt(max(-x for x in s.i('VW_S')), 'A')} at most; U11's output (V8_REG) is still rising "
                        "(dropout) through it; S9's real overload response (hiccup, its timing) is not stated: bench check")
            R.check("9.01e", C, "row 1 power-up, the same: VIN_PROT at the end (the board came up)", vp[-1], "V", (">=", 7.0, "DEC 13: >= 7.0 V"),
                    note=f"+5V {fmt(v5[-1], 'V')}, +5V_SFX {fmt(vs5[-1], 'V')} at the end. It comes up in the model, with S9 held "
                         "steady at 2.2 A; an S9 that hiccups on the surge is not shown: bench check")
        with case("9.02"):
            a = (("S", "J1", "S9", True),)
            s = run("row 2: S9 reversed in J1", a, SUT, sense=[("U8", "VS")], iparams=IREV)
            verdict("9.02a", 2, "S9 reversed in J1", s, a)
            R.check("9.02b", C, "row 2: current drawn from the reversed S9 (U8 at its DS I(REV) maximum, 150 uA, plus the OV "
                    "divider R1 + R2)", abs(last(s.i("VW_S"))), "A",
                    ("<=", 230e-6, "DEC 11 row 2 (rev 3.4): <= 150 uA in U8 + about 77 uA in R1 + R2, <= 230 uA in all"),
                    note=f"U8's VS pin alone: {fmt(abs(last(s.isense('U8', 'VS'))), 'A')}; first run: limit 150 uA (U8 alone) "
                         "with U8 at 100 uA, 177 uA, FAIL")
            R.check("9.02c", C, "row 2: VIN_PROT (blocked)", max(abs(x) for x in netp(s, "VIN_PROT")), "V", ("<=", 0.1, "DEC 11: blocked (0.1 V, fixed here)"))
        a = (("S", "J1", "S12", False),)
        for k, (mv, hids) in enumerate(((0.2, ("16.03", "16.05", "16.04")), (0.1, (None, "16.07", "16.06")))):
            with case(f"9.03{k}"):
                s = run(f"row 3: S12 in J1, Mega {mv:g} A{', full load' if k == 0 else ''}", a, SUT, loads=LOADS_FULL if k == 0 else None,
                        mvin=mv, temp=60.0, iparams={"U11": "vset=7.6"}, sense=[("U11", "IN"), ("U11", "OUT")])
                if k == 0:
                    verdict("9.03a", 3, "S12 in J1, the show's full 5 V load, Mega 0.2 A", s, a)
                p = last(netp(s, "VIN_PROT")) * last(s.isense("U11", "IN")) + last(netp(s, "V8_REG")) * last(s.isense("U11", "OUT"))
                if hids[0]:
                    R.check("9.03b", C, "row 3: U11 loss at 12.24 V, 0.2 A", p, "W", None, hids[0], ("upper", 0.10, 0.7), guard=["U11 loss"])
                R.check(f"9.03{'cd'[k]}", C, f"row 3: U11 Tj at {mv:g} A, 60 C air", 60.0 + RTH_U11 * p, "C", ("<=", 125.0, "DEC 13"), hids[1],
                        ("rise_upper", 0.10, 60.0, 0.7), guard=["60 C"])
                R.check(f"9.03{'ef'[k]}", C, f"row 3: U11 Tj at {mv:g} A, 50 C air", 50.0 + RTH_U11 * p, "C", ("<=", 125.0, "DEC 13"), hids[2],
                        ("rise_upper", 0.10, 50.0, 0.7), guard=["50 C"])
        with case("9.03g"):
            s = run("row 3: S12 in J1, U11 at its 8.4 V maximum", a, SUT, iparams={"U11": "vset=8.4"})
            vm = last(netp(s, "VIN_MEGA"))
            R.check("9.03g", C, "row 3: VIN_MEGA, U11 at its 8.4 V maximum", vm, "V", ("<=", 8.4, "DEC 13: <= 8.4 V"))
            R.check("9.03h", C, "row 3: the Mega's regulator at 0.1 A, 50 C air: 50 + (VIN_MEGA - 5) x 0.1 x 110", 50 + (vm - 5) * 0.1 * 110,
                    "C", None, "16.08", ("upper", 0.05, 0.9), guard=["Mega regulator"], note="VIN_MEGA from this simulation")
        for row, kind, rev in ((4, "S12", True), (5, "S24", False), (6, "S24", True)):
            with case(f"9.{row:02d}"):
                a = (("S", "J1", kind, rev),)
                s = run(f"row {row}: {kind}{' reversed' if rev else ''} in J1", a, SUT, fast_first=True,
                        iparams=IREV if rev else None, sense=[("U8", "VS")] if rev else ())
                verdict(f"9.{row:02d}a", row, f"{kind}{' reversed' if rev else ''} in J1 (adapter switched on while plugged in)", s, a)
                if rev:
                    rev_current(f"9.{row:02d}i", row, s, "S", kind, "U8", ("R1", "R2"))
                R.check(f"9.{row:02d}b", C, f"row {row}: VIN_PROT (U8 never on)", max(abs(x) for x in netp(s, "VIN_PROT")), "V",
                        ("<=", 0.1, "DEC 11: blocked / never on (0.1 V, fixed here)"))
                if row == 6:
                    R.check("9.06c", C, "row 6: U8 VS, the lowest (the plug-in step rings below -26.4 V)", min(s.pin("U8.VS")), "V",
                            (">=", -65.0, "DEC 13: VS >= -65 V"))
                    R.check("9.06d", C, "row 6: U8 VS once settled", last(s.pin("U8.VS")), "V", (">=", -65.0, "DEC 13: VS >= -65 V"),
                            "16.10", ("two", 0.02, 0.0), guard=["VS"])
        for row, kind, rev in ((4, "S12", True), (5, "S24", False), (6, "S24", True)):
            with case(f"9.{row:02d}L"):     # plugged in live: the adapter already up, its capacitor charged, contact at 10 ms
                a = (("S", "J1", kind, rev),)
                s = run(f"row {row}: {kind}{' reversed' if rev else ''} plugged live into J1", a, 20e-3, live={"S": 10e-3})
                verdict(f"9.{row:02d}L", row, f"{kind}{' reversed' if rev else ''} plugged live into J1 (charged adapter, 1 us contact)", s, a)
                vs = s.pin("U8.VS")
                R.check(f"9.{row:02d}Lv", C, f"row {row}, live plug: U8 VS, the furthest from 0 (the plug-in ring)",
                        max(vs, key=abs), "V", ("<=" if not rev else ">=", 65.0 if not rev else -65.0, "DEC 13: |VS| <= 65 V"))
                R.check(f"9.{row:02d}Lb", C, f"row {row}, live plug: VIN_PROT (U8 never on)", max(abs(x) for x in netp(s, "VIN_PROT")),
                        "V", ("<=", 0.1, "DEC 11: blocked / never on (0.1 V, fixed here)"))
        with case("9.11L"):
            a = (("U", "J2", "S24", False), ("S", "J1", "S12", False))
            s = run("row 11: S24 plugged live into J2, S12 in J1, UV strip on, Q5 on", a, 60e-3, pins=Q5ON, strips=(UVS,),
                    live={"U": 40e-3})
            verdict("9.11L", 11, "S24 plugged live into J2 (charged adapter, 1 us contact), UV strip on, Q5 on", s, a)
            R.check("9.11Lv", C, "row 11, live plug: U9 VS, the highest (the plug-in ring)", max(s.pin("U9.VS")), "V",
                    ("<=", 65.0, "DEC 13: |VS| <= 65 V"))
            R.check("9.11Lb", C, "row 11, live plug: UV_12V (U9 never on)", max(abs(x) for x in rail(s, "UV_12V", "PGND_UV")), "V",
                    ("<=", 0.1, "DEC 11: U9 never turns on (0.1 V, fixed here)"))
        with case("9.05c"):
            a = (("S", "J1", "S24", False, "PWL(0 0 30m 26.4)"),)
            s = run("row 5: S24 in J1, the adapter ramping up slowly (switched on at the wall)", a, 60e-3)
            verdict("9.05c", 5, "S24 in J1, ramping up over 30 ms", s, a)
            pk = max(netp(s, "VIN_PROT"))
            R.check("9.05d", C, "row 5, slow ramp: VIN_PROT peak (U8 trips on the way up)", pk, "V",
                    ("<=", 16.9, "DEC 13: must block >= 21.6 V; the rail never above the trip window"), note=f"run: {s.variant}")
            R.check("9.05e", C, "row 5: margin from the protected rail's peak to 21.6 V", 21.6 - pk, "V", None, "16.09", ("info",),
                    guard=["21.6"], note="the hand margin is from the trip maximum (16.82 V); the simulation's is from the rail's own peak")
        for k, cap in enumerate((10e-6, 47e-6)):   # the adapter's output capacitor is not stated: two small ones as well
            ids = ("9.05f", "9.05g") if k == 0 else ("9.05h", "9.05i")
            with case(ids[0]):
                a = (("S", "J1", "S24", False, "PWL(0 0 30m 26.4)", cap),)
                s = run(f"row 5: S24 in J1 ramping up over 30 ms, adapter capacitor {fmt(cap, 'F')}", a, 60e-3)
                verdict(ids[0], 5, f"S24 in J1, ramping up over 30 ms, the adapter's output capacitor only {fmt(cap, 'F')}", s, a)
                R.check(ids[1], C, f"row 5, slow ramp, adapter capacitor {fmt(cap, 'F')}: VIN_PROT peak", max(netp(s, "VIN_PROT")), "V",
                        ("<=", 16.9, "DEC 13: must block >= 21.6 V; the rail never above the trip window"),
                        note=f"U8 VS highest {fmt(max(s.pin('U8.VS')), 'V')} (rated 65 V); run: {s.variant}")

    def uv_rows():
        for row, kind, j1 in ((7, "S12", "S9"), (9, "S9", "S12")):
            with case(f"9.{row:02d}"):
                a = (("U", "J2", kind, False), ("S", "J1", j1, False))
                s = run(f"row {row}: {kind} in J2, {j1} in J1, UV strip on, Q5 on", a, UVT, pins=Q5ON, strips=(UVS,))
                verdict(f"9.{row:02d}a", row, f"{kind} in J2 with the UV strip, Q5 fully on", s, a)
                if row == 9:
                    R.check("9.09b", C, "row 9: voltage on the UV strip (UV_12V - UV_SW)", max(rail(s, "UV_12V", "UV_SW")), "V",
                            ("<=", 9.45, "DEC 11 row 9: <= 9.45 V"), "16.11", ("upper", 0.01, 0.8), guard=["9 V"])
        for row, kind in ((8, "S12"), (10, "S9"), (12, "S24")):
            with case(f"9.{row:02d}"):
                a = (("U", "J2", kind, True),)
                s = run(f"row {row}: {kind} reversed in J2", a, UVT, iparams=IREV, sense=[("U9", "VS")])
                verdict(f"9.{row:02d}a", row, f"{kind} reversed in J2", s, a)
                rev_current(f"9.{row:02d}i", row, s, "U", kind, "U9", ("R6", "R7"))
                R.check(f"9.{row:02d}b", C, f"row {row}: UV_12V (blocked)", max(abs(x) for x in rail(s, "UV_12V", "PGND_UV")), "V",
                        ("<=", 0.1, "DEC 11: blocked (0.1 V, fixed here)"))
        with case("9.11"):
            a = (("U", "J2", "S24", False), ("S", "J1", "S12", False))
            s = run("row 11: S24 in J2, S12 in J1, UV strip on, Q5 on", a, UVT, pins=Q5ON, strips=(UVS,), fast_first=True)
            verdict("9.11a", 11, "S24 in J2 (adapter switched on while plugged in), UV strip on, Q5 on", s, a)
            R.check("9.11b", C, "row 11: UV_12V (U9 never on)", max(abs(x) for x in rail(s, "UV_12V", "PGND_UV")), "V",
                    ("<=", 0.1, "DEC 11: U9 never turns on (0.1 V, fixed here)"))
        with case("9.11c"):
            a = (("U", "J2", "S24", False, "PWL(0 0 30m 26.4)"), ("S", "J1", "S12", False))
            s = run("row 11: S24 in J2 ramping up over 30 ms", a, UVT, pins=Q5ON, strips=(UVS,))
            verdict("9.11c", 11, "S24 in J2, ramping up over 30 ms", s, a)
            pk = max(rail(s, "UV_12V", "PGND_UV"))
            R.check("9.11d", C, "row 11, slow ramp: UV_12V peak (the 12 V strip never sees 24 V)", pk, "V",
                    ("<=", 16.9, "DEC 13: UV_12V <= 16.9 V whenever fed through J2"), note=f"run: {s.variant}")
            R.check("9.11e", C, "row 11: margin from UV_12V's peak to 21.6 V", 21.6 - pk, "V", None, "16.12", ("info",), guard=["21.6"])
        for k, cap in enumerate((10e-6, 47e-6)):
            ids = ("9.11f", "9.11g") if k == 0 else ("9.11h", "9.11i")
            with case(ids[0]):
                a = (("U", "J2", "S24", False, "PWL(0 0 30m 26.4)", cap), ("S", "J1", "S12", False, None, cap))
                s = run(f"row 11: S24 in J2 ramping up over 30 ms, adapter capacitors {fmt(cap, 'F')}", a, UVT, pins=Q5ON, strips=(UVS,))
                verdict(ids[0], 11, f"S24 in J2, ramping up over 30 ms, the adapters' output capacitors only {fmt(cap, 'F')}", s, a)
                R.check(ids[1], C, f"row 11, slow ramp, adapter capacitors {fmt(cap, 'F')}: UV_12V peak", max(rail(s, "UV_12V", "PGND_UV")),
                        "V", ("<=", 16.9, "DEC 13: UV_12V <= 16.9 V whenever fed through J2"),
                        note=f"U9 VS highest {fmt(max(rail(s, 'UV_IN_F', 'PGND_UV')), 'V')} (rated 65 V); run: {s.variant}")

    def fridge_rows():
        for row, kind, j1 in ((13, "S24", "S9"), (15, "S9", "S12"), (16, "S12", "S9")):
            with case(f"9.{row:02d}"):
                a = (("F", "J3", kind, False), ("S", "J1", j1, False))
                s = run(f"row {row}: {kind} in J3, {j1} in J1, fridge strip on, Q8 on", a, SUT, pins=Q8ON, strips=(FRS,), sense=[("F3", "1")])
                verdict(f"9.{row:02d}a", row, f"{kind} in J3, fridge strip on, Q8 fully on", s, a)
                if row == 13:
                    R.info("9.13b", C, "row 13: FR_24V (the trip and release figures are circuit 3's checks 3.01-3.06)",
                           last(netp(s, "FR_24V")) - last(netp(s, "PGND_FR")), "V")
                if row == 16:
                    R.check("9.16b", C, "row 16: F3 current with 12 V on the fridge strip", abs(last(s.isense("F3", "1"))), "A",
                            ("<=", 1.85, "F3 hold 1.85 A (no trip needed)"))
        for row, kind, sfx_ in ((14, "S24", "a"), (17, "S9", "a"), (17, "S12", "c")):
            with case(f"9.{row:02d}{sfx_}"):
                a = (("F", "J3", kind, True),)
                s = run(f"row {row}: {kind} reversed in J3", a, SUT, iparams=IREV, sense=[("U10", "VS")])
                verdict(f"9.{row:02d}{sfx_}", row, f"{kind} reversed in J3", s, a)
                rev_current(f"9.{row:02d}{'i' if sfx_ == 'a' else 'j'}", row, s, "F", kind, "U10", ("R12", "R13"))
                R.check(f"9.{row:02d}{chr(ord(sfx_) + 1)}", C, f"row {row}: FR_24V with {kind} reversed (blocked)",
                        max(abs(x) for x in rail(s, "FR_24V", "PGND_FR")), "V", ("<=", 0.1, "DEC 11: blocked (0.1 V, fixed here)"))

    def uv_out_rows():
        for k, (kind, hid) in enumerate((("S12", "16.16"), ("S9", "16.17"))):
            with case(f"9.18{'ab'[k]}"):
                a = (("X", "J7", kind, False),)
                s = run(f"row 18: {kind} in J7, nothing else", a, SUT)
                verdict(f"9.18{'ab'[k]}", 18, f"{kind} in J7 (right way round), J1 empty", s, a)
                R.check(f"9.18{'cd'[k]}", C, f"row 18: {kind} in J7: UV_12V (C15-C17 through Q5's body diode)",
                        last(netp(s, "UV_12V")) - last(netp(s, "PGND_UV")), "V", ("<=", 35.0, "DEC 13: C15-C17 35 V"), hid,
                        ("two", 0.0, 0.3), guard=[kind])
        with case("9.18e"):
            a = (("X", "J7", "S12", False), ("S", "J1", "S9", False))
            s = run("row 18: S12 in J7, S9 in J1, Q5 on", a, SUT, pins=Q5ON)
            verdict("9.18e", 18, "S12 in J7 with Q5 on (S9 in J1, show running)", s, a)
        with case("9.18f"):
            a = (("X", "J7", "S9", False), ("U", "J2", "S12", False))
            s = run("row 18: S9 in J7, S12 in J2, J1 empty", a, UVT, mega5=None)
            verdict("9.18f", 18, "S9 in J7, S12 in J2, J1 empty (Q5 off)", s, a)
        for k, (kind, hid, harmless) in enumerate((("S9", "16.18", True), ("S12", "16.19", False))):
            with case(f"9.18{'gh'[k]}"):
                a = (("X", "J7", kind, True),)
                s = run(f"row 18: {kind} reversed in J7", a, SUT)
                verdict(f"9.18{'gh'[k]}", 18, f"{kind} reversed in J7 (D4 across it)", s, a, harmless,
                        "DEC 11: not shown harmless (S12 drives up to 13.5 A through D4)")
                if harmless:
                    R.check("9.18i", C, "row 18: S9 reversed: D4 heat (S9 held at its 3 A limit; its hiccup ASSUMED as a steady limit)",
                            dpow(s, "D4"), "W", ("<=", 2.0, "DEC 11 row 18: about 2 W, harmless"), hid, ("two", 0.20, 0.0), guard=["S9 reversed"])
                else:
                    R.check("9.18j", C, "row 18: S12 reversed: D4 heat at S12's 13.5 A limit (not shown harmless)", dpow(s, "D4"), "W", None,
                            hid, ("info",), guard=["S12 reversed"])
        with case("9.19"):
            a = (("X", "J7", "S24", False),)
            s = run("row 19: S24 in J7, J3 empty", a, UVT)       # 3 mF at 1.5 A takes ~55 ms
            verdict("9.19a", 19, "S24 in J7 (J3 empty), Q5 off", s, a)
            R.check("9.19b", C, "row 19: UV_12V (C15-C17) with S24 at 26.4 V", last(netp(s, "UV_12V")) - last(netp(s, "PGND_UV")), "V",
                    ("<=", 35.0, "DEC 13: C15-C17 35 V"), "16.21", ("two", 0.02, 0.0), guard=["26.4 V"])
            r11 = (last(s.pin("R11.1")) - last(s.pin("R11.2"))) ** 2 / rval(nl, "R11")
            R.check("9.19c", C, "row 19: R11 power", r11, "W", ("<=", 0.25, "DEC 11 row 19: R11 0.25 W"), "16.23", ("upper", 0.05, 0.8),
                    guard=["R11"], note="the hand takes LED2 at 2 V; the violet LED model drops more, so the hand is an upper bound "
                                        "(first run: a 5 % two-sided band, -7.5 %, FAIL; changed to one-sided)")
        with case("9.19d"):
            a = (("X", "J7", "S24", False), ("S", "J1", "S12", False))
            s = run("row 19: S24 in J7, S12 in J1, Q5 on", a, UVT, pins=Q5ON)
            verdict("9.19d", 19, "S24 in J7 with Q5 on (S12 in J1)", s, a)
        with case("9.20"):
            a = (("X", "J7", "S24", True), ("S", "J1", "S12", False))
            s = run("row 20: S24 reversed in J7, S12 in J1, Q5 on", a, UVT, pins=Q5ON)
            verdict("9.20a", 20, "S24 reversed in J7, Q5 on, J2 empty", s, a)
            R.check("9.20b", C, "row 20: D4 heat at S24's 1.5 A limit", dpow(s, "D4"), "W", None, "16.25", ("two", 0.30, 0.0), guard=["1.5 A"])
            R.info("9.20c", C, "row 20: C15-C17 voltage, the lowest (reverse rating not stated)", min(rail(s, "UV_12V", "PGND_UV")), "V",
                   (">=", REV_LIMIT, "ASSUMED -1 V"))
        with case("9.20d"):
            a = (("X", "J7", "S24", True), ("U", "J2", "S12", False), ("S", "J1", "S9", False))
            s = run("row 20: S24 reversed in J7, S12 in J2, S9 in J1, Q5 on", a, UVT, pins=Q5ON)
            verdict("9.20d", 20, "S24 reversed in J7 with S12 in J2 and Q5 on", s, a, False, "DEC 11: not shown harmless")
            R.info("9.20e", C, "row 20, second case: S12's current (its limit is 13.5 A)", abs(last(s.i("VW_U"))), "A")

    def fr_out_rows():
        with case("9.21"):
            a = (("X", "J12", "S24", False),)
            s = run("row 21: S24 in J12, J3 empty", a, SUT)
            verdict("9.21a", 21, "S24 in J12 (J3 empty), Q8 off", s, a)
            v = last(s.pin("C22.1")) - last(s.pin("C22.2"))
            R.check("9.21b", C, "row 21: C22's stored energy, 1/2 x C22 x V^2 (C22 from the netlist)", 0.5 * parse_capacitor(nl["parts"]["C22"]["value"])[0] * v * v, "J", None, "16.26", ("two", 0.10, 0.0),
                    guard=["C22"])
            R.check("9.21c", C, "row 21: FR_IN behind Q7 (blocked back to J3: U10 stays off)", max(abs(x) for x in netp(s, "FR_IN_F")), "V",
                    ("<=", 1.16, "U10 stays off: EN/UVLO (tied to VS) under its DS rising threshold minimum, 1.16 V"),
                    note="first run's limit was 0.1 V (fixed here, no source); it read 105 mV from Q7's leakage and the limit was "
                         "moved to 1.0 V citing the 1.24 V typical; now the DS minimum, 1.16 V")
        with case("9.21e"):
            def q7_idss(w):                 # Q7 at its DS IDSS maximum (10 uA at 25 C, VDS 60 V), drain to source
                w.add("IW_Q7IDSS", ["Q7.D", "Q7.S"], "DC 10u")
            a = (("X", "J12", "S24", False),)
            s = run("row 21: S24 in J12, J3 empty, Q7 leaking its DS 10 uA", a, SUT, extra=q7_idss)
            R.info("9.21e", C, "row 21 with Q7 at its DS IDSS maximum (10 uA, 25 C, 60 V): FR_IN behind Q7", max(abs(x) for x in netp(s, "FR_IN_F")),
                   "V", ("<=", 1.16, "U10's EN/UVLO rising minimum"),
                   note="U10's model loads FR_IN with its EN sink (5 uA, DS max; no minimum stated) and 1 uA on VS; with neither, "
                        "10 uA x (R12 + R13) = 2.65 V, at VS POR's lowest rising point (2.2 V falling min + 0.44 V hysteresis min): "
                        "'U10 stays off' is not shown by stated limits alone")
        with case("9.21d"):
            a = (("X", "J12", "S24", False), ("S", "J1", "S9", False))
            s = run("row 21: S24 in J12, S9 in J1, Q8 on", a, SUT, pins=Q8ON)
            verdict("9.21d", 21, "S24 in J12 with Q8 on", s, a)
        with case("9.22"):
            a = (("X", "J12", "S24", True),)
            s = run("row 22: S24 reversed in J12", a, SUT)
            verdict("9.22a", 22, "S24 reversed in J12", s, a)
            R.check("9.22b", C, "row 22: D8 heat at S24's 1.5 A limit", dpow(s, "D8"), "W", None, "16.27", ("two", 0.30, 0.0), guard=["1.5 A"])
        with case("9.23"):
            a = (("X", "J12", "S12", False),)
            s = run("row 23: S12 in J12, J3 empty", a, SUT)
            verdict("9.23a", 23, "S12 in J12 (if its plug were 2.5 mm), J3 empty", s, a)
            R.check("9.23b", C, "row 23: C22 charged by S12 through F4 and Q8's body diode", last(s.pin("C22.1")) - last(s.pin("C22.2")), "V",
                    ("<=", 50.0, "C22 50 V"), "16.28", ("two", 0.0, 0.3), guard=["C22"])
        with case("9.23c"):
            a = (("X", "J12", "S12", False), ("F", "J3", "S24", False), ("S", "J1", "S9", False))
            s = run("row 23: S12 in J12, S24 in J3, S9 in J1, Q8 on", a, SUT, pins=Q8ON)
            verdict("9.23c", 23, "S12 in J12 while the fridge runs (S24 in J3, Q8 on)", s, a, False, "DEC 11: not shown harmless")
            R.info("9.23d", C, "row 23, second case: current pushed INTO S12's output (the model lets S12 sink; a real one may not)",
                   max(s.i("VW_X")), "A", note="first run read max(-i), S12's output current, not the current into it")
        for k, cap in enumerate((10e-6, 47e-6)):
            with case(f"9.23{'ef'[k]}"):
                a = (("X", "J12", "S12", False, None, cap), ("F", "J3", "S24", False, None, cap), ("S", "J1", "S9", False, None, cap))
                s = run(f"row 23: S12 in J12, S24 in J3, S9 in J1, Q8 on, adapter capacitors {fmt(cap, 'F')}", a, SUT, pins=Q8ON)
                verdict(f"9.23{'ef'[k]}", 23, f"S12 in J12 while the fridge runs, the adapters' output capacitors only {fmt(cap, 'F')}",
                        s, a, False, "DEC 11: not shown harmless")
        with case("9.24"):
            a = (("X", "J12", "S12", True),)
            s = run("row 24: S12 reversed on J12 (bare wires)", a, SUT)
            verdict("9.24a", 24, "S12 reversed on J12 (impossible plug; bare wires)", s, a, False, "impossible in both designs")
            R.check("9.24b", C, "row 24: D8 heat at S12's limit until F4 trips", dpow(s, "D8"), "W", None, "16.30", ("info",), guard=["D8"],
                    note="F4 carries it: F4's trip time (16.29) is its own curve, not simulated")
        with case("9.25"):
            a = (("X", "J12", "S9", True),)
            s = run("row 25: S9 reversed on J12 (bare wires)", a, SUT)
            verdict("9.25a", 25, "S9 reversed on J12 (impossible plug; bare wires)", s, a, False, "impossible in both designs")
            R.check("9.25b", C, "row 25: D8 heat with S9 reversed", dpow(s, "D8"), "W", ("<=", 2.0, "DEC 11 row 25: <= 2 W"), "16.31",
                    ("info",), guard=["S9 reversed"])
        with case("9.25c"):
            a = (("X", "J12", "S9", False), ("F", "J3", "S24", False), ("S", "J1", "S12", False))
            s = run("row 25: S9 on J12, S24 in J3, S12 in J1, Q8 on", a, SUT, pins=Q8ON)
            verdict("9.25c", 25, "S9 on J12 while the fridge runs (bare wires)", s, a, False, "impossible plug; as row 23")

    def mega_rows():
        for row, kind, rev in ((26, "S9", False), (27, "S12", False), (28, "S24", False), (29, "S24", True)):
            with case(f"9.{row}"):
                a = (("M", "MJ", kind, rev),)
                s = run(f"row {row}: {kind}{' reversed' if rev else ''} in the Mega's own jack", a, 150e-3 if row == 26 else SUT,
                        extra=m7_diode, temp=60.0 if row == 26 else 25.0, iparams={"D7": "ileak=2.9m"} if row == 26 else None)
                verdict(f"9.{row}a", row, f"{kind}{' reversed' if rev else ''} in the Mega's own jack, SETUP off", s, a, mega_ok=(row == 28))
                if row == 26:
                    R.check("9.26b", C, "row 26: V8_REG at 60 C with D7's 2.9 mA leakage (into R42 and U7 in UVLO)", last(netp(s, "V8_REG")), "V",
                            ("<=", 3.7, "DEC 13: <= 3.7 V (U7's lowest start)"), "16.32", ("upper", 0.05, 0.8), guard=["V8_REG"],
                            note="first run: 1.98 V, with U7 modelled drawing its full 0.7 mA in UVLO and C34 still charging at 40 ms; "
                                 "the model was corrected to the DS start-up current, the run lengthened to 150 ms, and the band made "
                                 "one-sided (the hand puts all the leakage into R42)")
                if row == 27:
                    vm = last(netp(s, "VIN_MEGA"))
                    R.check("9.27b", C, "row 27: the Mega's regulator rise, (VIN_MEGA - 5) x 0.1 A x 110 C/W", (vm - 5) * 0.1 * 110, "C", None,
                            "16.33", ("two", 0.05, 0.0), guard=["Mega regulator"])
                    R.check("9.27c", C, "row 27: D7 reverse voltage", vm - last(netp(s, "V8_REG")), "V", ("<=", 40.0, "1N5819 40 V"))
                if row == 28:
                    R.info("9.28b", C, "row 28: the Mega's VIN (its regulator is rated 15 V: destroyed; owner accepts 'covered by the case')",
                           last(netp(s, "VIN_MEGA")), "V", ("<=", 15.0, "the Mega's 15 V"))
                    R.check("9.28c", C, "row 28: D7 reverse, SETUP off", last(netp(s, "VIN_MEGA")) - last(netp(s, "V8_REG")), "V",
                            ("<=", 40.0, "1N5819 40 V"))
        with case("9.28d"):
            a = (("M", "MJ", "S24", False), ("S", "J1", "S9", False))
            s = run("row 28: S24 in the Mega's jack, S9 in J1", a, SUT, extra=m7_diode)
            verdict("9.28d", 28, "S24 in the Mega's jack with SETUP on", s, a, mega_ok=True)
            R.check("9.28e", C, "row 28: D7 reverse, SETUP on", last(netp(s, "VIN_MEGA")) - last(netp(s, "V8_REG")), "V", ("<=", 40.0, "1N5819 40 V"),
                    "16.34", ("info",), guard=["SETUP on"], note="the hand takes 24 V - 0.7 V; the simulation S24's 26.4 V")

    def lead_rows():
        lead = lambda j: (("Lc", "J7.centre", f"{j}.centre", 0.02), ("Ls", "J7.sleeve", f"{j}.sleeve", 0.02))  # ASSUMED 20 mOhm a wire
        for k, pins in enumerate((LO, Q5ON)):
            with case(f"9.31{'ab'[k]}"):
                a = (("U", "J2", "S12", False),)
                s = run(f"row 31: UV lead J7 -> J1, S12 in J2, Q5 {'off' if k == 0 else 'on'}", a, UVT, pins=pins, links=lead("J1"),
                        loads=LOADS_FULL, mvin=0.2, sense=[("NT1", "1")])
                verdict(f"9.31{'ab'[k]}", 31, f"UV lead J7 -> J1 with S12 in J2, Q5 {'off' if k == 0 else 'on'}", s, a)
                i_nt = abs(last(isense0(s, "NT1", "1")))
                R.check(f"9.31{'cd'[k]}", C, f"row 31: NT1 current, Q5 {'off' if k == 0 else 'on'} (the board's return from 12 V)", i_nt, "A",
                        ("<=", 2.0, "DEC 11 row 31: NT1 sized for 2 A"), "16.35" if k == 0 else None, ("two", 0.20, 0.0) if k == 0 else None,
                        guard=["return current"] if k == 0 else None)
                R.check(f"9.31{'ef'[k]}", C, "row 31: VIN_PROT (the board runs from 12 V, as row 3)", last(netp(s, "VIN_PROT")), "V",
                        (">=", 7.0, "DEC 13: >= 7.0 V"))
        with case("9.33"):
            a = (("U", "J2", "S12", False), ("S", "J1", "S9", False))
            frs7 = ("FR7", "J7", I_FR, V_FR - R_PATH_FR * I_FR, V_FR_KNEE, N_FR_LED, L_LEAD_FR)
            s = run("row 33: the fridge strip on J7 (UV OUT), Q5 on", a, UVT, pins=Q5ON, strips=(frs7,))
            verdict("9.33a", 33, "the fridge strip on UV OUT at 12 V (also row 35's circuit)", s, a)
            R.check("9.33b", C, "row 33: the fridge strip's current at 12 V (read as S12's current; the strip is J2's only load)",
                    abs(last(s.i("VW_U"))), "A", ("<=", 1.0, "DEC 11 row 33: under 1 A"))
        with case("9.34"):
            uvs12 = ("UV12", "J12", 8.0, V_UV - R_PATH_UV * 8.0, V_UV_KNEE, N_UV_LED, L_LEAD_FR)
            a = (("F", "J3", "S24", False), ("S", "J1", "S9", False))
            s = run("row 34: the UV strip on J12 (FRIDGE OUT), Q8 on", a, SUT, pins=Q8ON, strips=(uvs12,), sense=[("F4", "1")])
            verdict("9.34a", 34, "the UV strip on FRIDGE OUT, Q8 on (the strip drawing 8 A at 11.7 V)", s, a, False,
                    "DEC 11: not shown harmless (S24 at its limit)")
            R.info("9.34b", C, "row 34: current through F4 (S24's limit 1.5 A ASSUMED; F4 trips at 3.7 A; strip rating 6.0 A)",
                   abs(last(s.isense("F4", "1"))), "A", ("<=", 6.0, "DEC 11 row 34: under the strip's 6.0 A"))
        for k, pins in enumerate(({"J14.D6": "low", "J14.D7": ON_LATE}, {"J14.D6": ON_LATE, "J14.D7": ON_LATE})):
            with case(f"9.38{'ab'[k]}"):
                a = (("U", "J2", "S12", False), ("S", "J1", "S9", False))
                s = run(f"row 38: UV lead J7 -> J3, S12 in J2, fridge strip on, Q8 on, Q5 {'off' if k == 0 else 'on'}", a, UVT, pins=pins,
                        links=lead("J3"), strips=(FRS,), sense=[("NT1", "1"), ("NT2", "1")])
                verdict(f"9.38{'ab'[k]}", 38, f"UV lead J7 -> J3 with S12 in J2, fridge on, Q5 {'off' if k == 0 else 'on'}", s, a)
                R.check(f"9.38{'cd'[k]}", C, f"row 38: NT1 / NT2 current, the higher (Q5 {'off' if k == 0 else 'on'})",
                        max(abs(last(isense0(s, "NT1", "1"))), abs(last(isense0(s, "NT2", "1")))), "A", ("<=", 2.0, "NT1, NT2 sized for 2 A"))
        with case("9.39"):
            a = (("F", "J3", "S12", False), ("X", "J12", "S24", False), ("S", "J1", "S9", False))
            s = run("row 39: S12 in J3 with S24 in J12, Q8 on", a, SUT, pins=Q8ON)
            verdict("9.39a", 39, "S12 in J3 with S24 in J12 (impossible in every case), Q8 on", s, a, False, "impossible: plug sizes")

    def loop_rows():
        t0 = 40e-3
        step = lambda tt: 0.5 * (1 + math.tanh((tt - t0) / 1e-6))
        for sock in ("J7", "J2", "J1"):
            with case(f"9.41{sock}"):
                def ex(w, sock=sock):
                    for tag, pa, pb in (("c", "J12.centre", f"{sock}.centre"), ("s", "J12.sleeve", f"{sock}.sleeve")):
                        a_, b_ = w.n(pa), w.n(pb)
                        w.add(f"BW_L41{tag}", [pa, pb], f"I=V({a_},{b_})*50*0.5*(1+tanh((time-{t0})/1u))", dc=False)  # ASSUMED 20 mOhm
                a = (("F", "J3", "S24", False),)
                stop = t0 + (110e-3 if sock == "J7" else 40e-3)
                sens = [("C22", "1"), ("C15", "1"), ("C16", "1"), ("C17", "1"), ("C18", "1"), ("C23", "1")] if sock == "J7" else []
                s = run(f"row 41: the kit lead J12 -> {sock}, S24 in J3", a, stop, extra=ex, mega5=None, sense=sens)
                verdict(f"9.41{'abc'[['J7', 'J2', 'J1'].index(sock)]}", 41, f"kit lead looped J12 -> {sock} with S24 in J3", s, a)
                if sock != "J7":
                    continue
                t = s.t()
                vuv = rail(s, "UV_12V", "PGND_UV")
                R.check("9.41d", C, "row 41: C15-C17, the highest", max(vuv), "V", ("<=", 35.0, "DEC 13: 35 V (DEC 11 row 41: <= 26.4 V)"))
                ta, tb = t0 - 20e-6, t0 + 500e-6
                ka = next(k for k in range(len(t)) if t[k] >= ta)
                kb = next(k for k in range(len(t)) if t[k] >= tb)

                def e_caps(k):
                    e = 0.0
                    for ref in ("C22", "C15", "C16", "C17", "C18", "C23"):
                        c = parse_capacitor(nl["parts"][ref]["value"])[0]
                        vc = s.pin(f"{ref}.1")[k] - s.pin(f"{ref}.2")[k]
                        e += 0.5 * c * vc * vc
                    return e
                pin_ = [abs(i) * (x - y) for i, x, y in zip(s.i("VW_F"), s.pin("J3.centre"), s.pin("J3.sleeve"))]
                e_in = integrate(t, pin_, t[ka], t[kb])
                loss = e_caps(ka) + e_in - e_caps(kb)
                R.check("9.41e", C, "row 41: energy lost as C22 shares its charge with C15-C18 (stored before + S24's input - stored "
                        "after, over the 0.5 ms after the plug-in)", loss, "J", None, "16.38", ("upper", 0.05, 0.5), guard=["26.4 V"],
                        note=f"S24 put in {fmt(e_in, 'J')} over the window. First run: only the lead and the capacitors' ESR were "
                             "summed (F4's 0.11 ohm, the largest resistance in the loop, was left out); now an energy balance")
                vf = vuv[-1]
                tc = cross(t, vuv, 0.99 * vf, t0 + 1e-3, True)
                R.check("9.41f", C, "row 41: time for S24 to charge both to within 1 % of their final voltage", None if tc is None else tc - t0,
                        "s", None, "16.39", ("two", 0.30, 0.0), guard=["1.5 A"])
                cs = sum(parse_capacitor(nl["parts"][r]["value"])[0] for r in ("C15", "C16", "C17", "C18", "C22", "C23"))
                R.check("9.41g", C, "row 41: C15-C18 + C22 + C23 (from the netlist)", cs, "F", None, "16.41", ("two", 0.01, 0.0), guard=["C22"])
                R.check("9.41h", C, "row 41: stored at the end, 1/2 x C x V^2 (V from this simulation)", 0.5 * cs * vf * vf, "J", None, "16.40",
                        ("two", 0.05, 0.0), guard=["stored"])

        with case("9.41s"):
            # the same loop with SETUP on (U7 powered, both lights LOW). C22 stands on PGND_FR and C15-C17 on PGND_UV, and both sleeves
            # go to drains, so the charge C22 shares comes back through NT1, NT2 and the fridge link: the link's drop lifts Q8's gate
            def ex7(w):
                for tag, pa, pb in (("c", "J12.centre", "J7.centre"), ("s", "J12.sleeve", "J7.sleeve")):
                    a_, b_ = w.n(pa), w.n(pb)
                    w.add(f"BW_L41{tag}", [pa, pb], f"I=V({a_},{b_})*50*0.5*(1+tanh((time-{t0})/1u))", dc=False)
            a = (("F", "J3", "S24", False), ("S", "J1", "S9", False))
            s = run("row 41: the kit lead J12 -> J7, S24 in J3, S9 in J1 (U7 on, both lights LOW)", a, t0 + 20e-3, extra=ex7,
                    sense=[("Q8", "D"), ("NT1", "1")])
            verdict("9.41s", 41, "kit lead looped J12 -> J7 with S24 in J3 and SETUP on, both lights off", s, a)
            t = s.t()
            vg = [x - y for x, y in zip(s.pin("Q8.G"), s.pin("Q8.S"))]
            vd = [x - y for x, y in zip(s.pin("Q8.D"), s.pin("Q8.S"))]
            iq, i2 = s.isense("Q8", "D"), isense0(s, "NT2", "1")
            on = integrate(t, [1.0 if x > 1.0 else 0.0 for x in vg])
            R.info("9.41t", C, "row 41 with SETUP on: Q8's gate-source voltage while C22 shares its charge, the highest", max(vg), "V",
                   ("<=", 1.0, "DEC 13: VGS(th) min about 1.0 V at 60 C"),
                   note=f"over 1.0 V for {fmt(on, 's')}; PGND_FR {fmt(min(netp(s, 'PGND_FR')), 'V')} at the lowest against GND; Q8 then carries "
                        f"{fmt(max(abs(x) for x in iq), 'A')} at most and takes {fmt(integrate(t, [abs(x * y) for x, y in zip(vd, iq)]), 'J')}. "
                        "No strip is on either lead, so nothing lights")
            e2 = integrate(t, [x * x for x in i2], t0 - 1e-3, t0 + 2e-3)
            R.info("9.41u", C, "row 41 with SETUP on: current through NT2 and the fridge link, the highest (a pulse; the 2 A rule is for steady "
                   "current)", max(abs(x) for x in i2), "A",
                   note=f"I2t {fmt(e2, 'A2s')}: about {e2 * CU_RHO * 1e-3 / ((FR_WIRE_RET_W * CU_T * 1e-6) ** 2 * 3.45e6):.2g} C in a {FR_WIRE_RET_W:g} mm "
                        "track of 1 oz (no heat lost)")

    def pulses(t, p, cuts=()):
        """The pulses of |p| between the times in cuts: in each part, from the first to the last point above 10 % of
        that part's peak. Returns [(energy, length, peak, start, end)]."""
        out, edges = [], [t[0]] + sorted(c for c in cuts if t[0] < c < t[-1]) + [t[-1]]
        for a_, b_ in zip(edges, edges[1:]):
            ks = [k for k in range(len(t)) if a_ <= t[k] <= b_]
            pk = max((abs(p[k]) for k in ks), default=0.0)
            if len(ks) < 2 or pk <= 0.0:
                continue
            above = [k for k in ks if abs(p[k]) > 0.1 * pk]
            if above[-1] > above[0]:
                out.append((integrate(t, [abs(x) for x in p], t[above[0]], t[above[-1]]), t[above[-1]] - t[above[0]], pk,
                            t[above[0]], t[above[-1]]))
        return out

    def two_ratings(pre, s, cuts, what):
        """The input FETs against Fig. 11 (each pulse's average power against the line for its length), F2's I2t over
        each pulse, C15-C17's voltage: gated against the ratings."""
        t = s.t()
        worst_f2 = (0.0, None)
        for ref, cid in (("Q4", f"{pre}5"), ("Q3", f"{pre}6")):
            pw = [(d_ - s_) * i for d_, s_, i in zip(s.pin(f"{ref}.D"), s.pin(f"{ref}.S"), s.isense(ref, "D"))]
            ps = pulses(t, pw, cuts)
            if not ps:
                R.info(cid, C, f"{what}: {ref} carries no pulse", 0.0, "W")
                continue
            e, dur, pk, ta, tb = max(ps, key=lambda x: (x[0] / x[1]) / soa_power(x[1]))
            R.check(cid, C, f"{what}: {ref}'s worst pulse, average power over it, against Fig. 11's line for its length",
                    e / dur, "W", ("<=", soa_power(dur), f"DS Fig. 11 (hand 4.25 / 4.35 readings) at {fmt(dur, 's')}"),
                    note=f"{len(ps)} pulse(s); this one {fmt(e, 'J')} over {fmt(dur, 's')} from {fmt(ta, 's')}, peak {fmt(pk, 'W')}")
            if ref == "Q4":
                i2 = s.isense("F2", "1")
                for e_, d_, p_, ta_, tb_ in ps:
                    v = integrate(t, [x * x for x in i2], ta_, tb_)
                    worst_f2 = max(worst_f2, (v, ta_), key=lambda x: x[0])
        R.check(f"{pre}7", C, f"{what}: F2 I2t over the worst pulse", worst_f2[0], "A2s",
                ("<=", 60.0, "DS ATOF 7.5 A melting I2t 60 A2s (DEC 4.3)"))
        R.check(f"{pre}8", C, f"{what}: C15-C17, the highest", max(rail(s, "UV_12V", "PGND_UV")), "V", ("<=", 35.0, "DEC 13: C15-C17 35 V"))

    def ov_events(s):
        t, o = s.t(), s._get("xu9.o")
        trips = [t[k] for k in range(1, len(t)) if o[k - 1] < 0.5 <= o[k]]
        rels = [t[k] for k in range(1, len(t)) if o[k - 1] >= 0.5 > o[k]]
        return trips, rels

    def two_supplies():
        with case("9.T"):
            # S12 as modelled everywhere else: it can sink. U9's soft start ramps its gate (60 uA into C14); once past
            # UV_IN + VGS(th) (about 60 ms) C15-C17, charged by S24 to about 26 V, empty into S12. Run to 150 ms to see it settle.
            a = (("X", "J7", "S24", False), ("U", "J2", "S12", False), ("S", "J1", "S9", False))
            s = run("two supplies: S24 in J7, S12 in J2, S9 in J1, Q5 on", a, 150e-3, pins=Q5ON, sense=[("Q3", "D"), ("Q4", "D")])
            verdict("9.T1", "2S", "S24 in J7 with S12 in J2 (reported, not required)", s, a, False, "DEC 11: reported, not required")
            t = s.t()
            k0 = next(k for k in range(len(t)) if t[k] >= 30e-3)
            vj2 = [x - y for x, y in zip(s.pin("J2.centre"), s.pin("J2.sleeve"))][k0:]
            R.check("9.T2", C, "two supplies: the highest voltage on S12's output (J2)", max(vj2), "V", None, "16.43", ("info",), guard=["high end"])
            R.check("9.T3", C, "two supplies: the lowest voltage on S12's output once up", min(vj2), "V", None, "16.42", ("info",), guard=["low end"])
            iu = s.i("VW_U")            # positive: into S12's output (the model lets it sink)
            R.info("9.T4", C, "two supplies: current pushed INTO S12's output, the highest (the model lets it sink)", max(iu), "A",
                   note="first run read max(-i) after 30 ms, S12's own output current (209 uA), not the current into it")
            R.info("9.T4b", C, "two supplies: current into S12's output at the end (S24's whole current, through Q4, Q3 and F2)", iu[-1], "A")
            trips, rels = ov_events(s)
            R.info("9.T9", C, "two supplies: U9's over-voltage trips (UV_IN stays under the trip: S12 takes the current)", float(len(trips)), "",
                   note=f"UV_IN_F highest {fmt(max(rail(s, 'UV_IN_F', 'PGND_UV')), 'V')} against the 13.98 V trip minimum")
            two_ratings("9.T", s, (), "two supplies, S12 sinking")
        with case("9.TN"):
            # S12 that cannot sink (its own load 1 kohm, ASSUMED): UV_IN rises at the gate's pace, U9 trips, and turns back on
            # only once S12's own load has pulled UV_IN under the release threshold.
            a = (("X", "J7", "S24", False), ("U", "J2", "S12ns", False), ("S", "J1", "S9", False))
            s = run("two supplies: S24 in J7, S12 (no sink) in J2, S9 in J1, Q5 on", a, 300e-3, pins=Q5ON, sense=[("Q3", "D"), ("Q4", "D")])
            verdict("9.TN1", "2S", "S24 in J7 with S12 that cannot sink in J2 (reported, not required)", s, a, False,
                    "DEC 11: reported, not required")
            vj2 = [x - y for x, y in zip(s.pin("J2.centre"), s.pin("J2.sleeve"))]
            R.check("9.TN2", C, "two supplies, S12 cannot sink: the highest voltage on S12's output (J2)", max(vj2), "V",
                    ("<=", 16.82, "DEC 11: S12 sees at most the UV trip window, 16.82 V"), "16.43", ("info",), guard=["high end"])
            trips, rels = ov_events(s)
            gaps = [b_ - a_ for a_, b_ in zip(rels, rels[1:])]
            R.info("9.TN3", C, "two supplies, S12 cannot sink: U9's over-voltage trips in 300 ms", float(len(trips)), "",
                   note=(f"first trip {fmt(trips[0], 's')}; U9 back on every {fmt(sum(gaps) / len(gaps), 's')} (set by S12's own load "
                         f"and output capacitor, both ASSUMED), not 5-10 us" if gaps else "no re-close in the run"))
            pw = [(d_ - s_) * i for d_, s_, i in zip(s.pin("Q4.D"), s.pin("Q4.S"), s.isense("Q4", "D"))]
            t = s.t()
            if len(rels) >= 2:
                R.info("9.TN4", C, "two supplies, S12 cannot sink: Q4's average power over the re-close cycles",
                       integrate(t, [abs(x) for x in pw], rels[0], rels[-1]) / (rels[-1] - rels[0]), "W")
            two_ratings("9.TN", s, rels, "two supplies, S12 cannot sink")

    for fn in (setup_rows, uv_rows, fridge_rows, uv_out_rows, fr_out_rows, mega_rows, lead_rows, loop_rows, two_supplies):
        R.floating(f"9.F{fn.__name__[:4]}", C, guarded(R, f"9.E{fn.__name__[:4]}", C, fn))
    if start:
        x = max(start, key=lambda r: abs(r[2]))
        R.check("9.ST", C, f"every one of circuit 9's {len(start)} power-ups starts from 0 V: the furthest any net is from it", abs(x[2]), "V",
                ("<=", 5.1, "only the Mega's own 5 V is on at t = 0"), note=f"{x[1]} at {fmt(x[2], 'V')} in '{x[0]}'")
    if nt2:
        x = max(nt2, key=lambda r: r[2])
        R.check("9.NT2", C, f"NT2 and the fridge link, every one of circuit 9's {len(nt2)} runs: the highest steady current", x[2], "A",
                ("<=", 2.0, "DEC 11 row 31 / 17.4: NT1, NT2 and this link sized for 2 A"), note=f"in '{x[0]}' (mean of the run's last 20 %)")
        x = max(nt2, key=lambda r: r[1])
        R.info("9.NT2p", C, "the same: the highest pulse", x[1], "A", note=f"in '{x[0]}', I2t {fmt(x[3], 'A2s')}; runs over 1 A: "
               + ("; ".join(f"{r[0]} {fmt(r[1], 'A')}" for r in sorted(nt2, key=lambda r: -r[1]) if r[1] > 1.0) or "none"))
    for row, why in ((24, "impossible in both designs (run on bare wires above)"), (25, "impossible (run on bare wires above)"),
                     (29, "covered by the case; run above"), (30, "no source on the lead: nothing to simulate (its other end: rows 31, 38)"),
                     (32, "impossible; electrically row 41's J7 case or row 34"), (35, "the same circuit as row 33's J7 case"),
                     (36, "correct use: row 13"), (37, "off the board: S24 into the UV strip; no board part in the circuit"),
                     (39, "impossible: run above"), (40, "impossible, and no source")):
        R.rows.append(dict(id=f"9.N{row}", circuit=C, quantity=f"row {row}: {why}", sim=None, unit="", limit=None, hand=None, cmp=None,
                           note="", hand_val=None, hand_txt="", agree=None, lim_ok=None, status="INFO", why=""))


# __MORE_CIRCUITS__

# =============================================================================
# 9. Main
# =============================================================================
CIRCUITS = [("0", c0_models), ("1", c1_setup), ("2", c2_uv_in), ("3", c3_fr_in), ("4", c4_uv_switch), ("5", c5_fr_switch), ("6", c6_min_duty), ("7", c7_partial), ("8", c8_dc), ("9", c9_misplug)]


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
        if "--notes" in sys.argv and r["note"]:
            print(f"        note: {r['note'][:400]}", file=stream)


def summary(R):
    n = len(R.rows)
    st = {s: sum(1 for r in R.rows if r["status"] == s) for s in ("PASS", "INFO", "FAIL", "ERROR")}
    return n, st


def main(argv):
    nl = load_netlist()
    t0 = time.time()
    only = next((a.split("=", 1)[1].split(",") for a in argv if a.startswith("--only=")), None)
    R = run_all(nl, only=only)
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
    if c[0] == "rise":
        return f"rise over {c[2]:g} C within {c[1] * 100:g} %"
    if c[0] == "rise_upper":
        return f"hand rise over {c[2]:g} C is an upper bound: {c[3]:g}x to {1 + c[1]:g}x of it"
    return "information only"


def _md(t):
    return str(t).replace("|", "/").replace("\n", " ")


ASSUMPTIONS = [
    "Supplies (S9 9.45 V / 3 A, S9 minimum 8.55 V, S12 12.24 V / 13.5 A, S24 26.4 V / 1.5 A): an ideal source behind a smooth "
    "current limit (tanh, 0.05 ohm), a 470 uF output capacitor (0.05 ohm ESR) and 1 uH of cable; a live plug-in closes the contact "
    "over about 1 us (ASSUMED). Rows 5 and 11's slow ramps are also gated with 10 and 47 uF (9.05f-i, 9.11f-i) and row 23's second "
    "case shown with both (9.23e/f). With no capacitor at all the solver cannot finish row 5's slow ramp (time step too small at "
    "VIN_SETUP_F, U8's VS node, at U8's trip, where the first run showed 60-100 V spikes; not reproduced here). It is clean with "
    "as little as 100 nF, and by hand the cable's kick into C1 is 0.5 A x sqrt(1 uH / 1 uF), about 0.5 V: the spikes are inferred "
    "to have been the solver's, not physical. Their behaviour at the "
    "limit (hiccup, latch, fold-back) is not stated, so the limit is held steady, and the model can also SINK current; a real "
    "adapter may not (rows 20, 23, two supplies). Two supplies are also run with an S12 that cannot sink (S12ns, 9.TN): its own "
    "load (feedback divider, dummy load) is ASSUMED 1 kohm and sets how soon U9 turns back on. 9.01d/e hold S9 at 8.55 V and "
    "2.2 A (S9min2, the bottom of DEC 11's 2.2-3 A hiccup range, held steady) with no output capacitor.",
    "LED strips: one lumped diode (n = 2 per LED; UV 3 LEDs at 9.6 V knee, fridge 6 LEDs at 19.2 V knee) plus a resistor set so the "
    "strip draws its full current (UV 8 A, fridge 1.5 A) at the supply less the path drop; 100k leakage. The strip is off the board, so "
    "its curve stays at 25 C. Leads: UV 5 uH, fridge 2 uH (DEC 4.7 / 6.1, not stated); 0.5 uH for the runs compared with the hand "
    "calculation (a 5 uH lead never lets an 8 A strip reach its current inside a 40 us period at 25 kHz; DEC 6.1 says so).",
    "The Mega: its 5 V rail is an ideal source (or 0 V when off), its VIN pin a 0.1 or 0.2 A load with 47 uF (DEC 2.1 pick), each "
    "output pin 25 ohm to 0 or 5 V, each input 100 Mohm. Its own DC jack feeds VIN through M7, modelled as a 1N4007-class diode "
    "(0.94 V at 1 A, ASSUMED). Its regulator is not modelled; rows 3 and 27 work out its temperature from VIN_MEGA as the hand does.",
    "OKI-78SR-5 (U3, U5): an averaged buck at 89 % efficiency with the DS line regulation (+/-0.25 % over 7-36 V) applied at every "
    "frequency (the DS gives no line rejection against frequency). So the +5V_SFX ripple in 7.43/7.44 is a line-regulation "
    "estimate, not a measured rejection.",
    "Magnetic pick-up (7.45-7.47): two parallel wire pairs, 0.5 m side by side, 3 mm apart, 4 mm loop width: "
    "M = 2e-7 x 0.5 x ln(1 + (3/4)^2) = 44.6 nH. The voltage is M x dI/dt of the UV lead's current at 1, 4 and 25 kHz from the "
    "simulated current, against the speaker's 1.35 W into 8 ohm (3.3 V rms). The real cable layout is not known.",
    "Wires between sockets in rows 31, 38 and 41 (the UV lead or the kit lead in the wrong socket): 20 mOhm a wire.",
    "Electrolytic capacitors: no reverse rating is stated; a reverse voltage past -1 V is counted as a broken rating.",
    "Thermal: junction temperature = air + RthJA x loss, with the loss at the hot junction worked out in Python (two passes), "
    "not a thermal network in SPICE. Long heating is taken as steady state.",
    "The light rings' data inputs (J5, J6, LIGHT_DATA) are 1 Mohm to ground in every whole-board run: the outputs of U4 "
    "had nothing else on them, and one planted fault (D7 bypassed) made the solver's matrix singular there. On the real netlist "
    "it changes nothing: without it the runs solve and the lines read 0 V with the Mega's pins high-impedance (in reset), held "
    "low by R21-R23 through U4, which is powered from +5V as the rings are.",
    "The adapters' outputs are isolated: no path to mains earth (Y-capacitor leakage is not modelled), so the UV supply's current "
    "returns through J2's sleeve, not through NT1.",
    "Speaker run (7.40-7.47) at 25 C: from a cold start at 60 C the solver fails as VIN_SETUP passes 3 V (U8 starting); "
    "the coupling has no temperature dependence in these models.",
]

NOT_SIMULATED = [
    "Fuse trip times (F2's 10.1 A / 13.5 A opening, F4's 4.1 s in row 24): the fuses are their cold resistance plus R1max. F2's I2t on a "
    "re-plug is integrated from the simulated current (2.10) and compared with the DS melting figure; the trip times are the "
    "manufacturers' curves, not a simulation.",
    "What a supply does at its current limit (hiccup, latch): not stated by any source, so not simulated; rows 18 (S12 reversed), 20 "
    "(second case), 23 (second case) and 34 stay 'not shown harmless' (INFO).",
    "The speaker itself and the sound board's amplifier input: the coupling is given as voltages at NT1, +5V_SFX and in the "
    "speaker pair, not as sound.",
    "Rows with no source or no board part: 30 (the UV lead with nothing on it), 37 (S24 straight into the UV strip), 40 (strips straight "
    "into the board: impossible and no source). Rows 32, 35 and 36 are electrically the same as rows already run (41 / 34, 33, 13).",
    "Hours of heating: steady state only (the B.5 precedent's show-length stepping is not needed: every case here is held for good).",
    "The VS1000's own pins and the WS2812B ring inputs beyond the levels in circuit 8: their internals are not modelled.",
    "An adapter with no output capacitor at all: row 5's slow ramp aborts (time step too small at VIN_SETUP_F at U8's trip). "
    "Every SMPS adapter has some; 100 nF, 10 uF and 47 uF run clean (10 and 47 uF gated: 9.05f-i).",
]

CHANGED_AFTER_FIRST_RUN = [
    "Strip model temperature: the first circuit 4 runs let the strip diode follow .temp, so at 60 C air the strip drew 5.24 A instead "
    "of 8 A. The strip is off the board; it is now held at 25 C (temp=25 on the diode).",
    "Solver: the first PWM runs could not take their first time step with SPICE's 1 pA abstol beside 3 mF; OPTS_POWER (abstol 10 uA, "
    "vntol 10 uV) and the retry ladder were added. Every retry is logged below. No limit or band changed for this.",
    "LM74502 operating point: a first operating point landed on a non-physical state (charge pump down, input FET half on); a starting "
    "guess (nodeset) and a check that the controller is on were added. The first circuit 4 run's one FAIL (4.17) was this artefact.",
    "Comparison bands, circuits 4 and 5: the Q5, Q8 and D4 temperatures were first compared with 'two'-sided bands; the hand lines are "
    "picks that can only over-estimate, so they became one-sided (rise_upper), D4's an upper bound, and the hand comparisons were moved "
    "to the 0.5 uH lead runs (the 5 uH runs keep their limits but are not compared: see the strip assumption).",
    "Circuit 6: 'fully on' was first read as VDS <= 1 V, which is inflated at low current; it was changed to DEC 6.1's gate-based "
    "definition (gate past the plateau, VDS <= 0.2 V) before the first full circuit 6 run.",
    "Circuit 7: 7.27 first drove two Mega INPUT pins (A0, D19) high, so A0 fed U6's low output through R30 (4.63 mA, FAIL): a test "
    "error, the pins were taken out. The partial-power states were first operating points, which landed on a non-physical state (S12 "
    "at its limit, VIN_PROT 8 V); they are now power-up transients. 7.32b was added to show the SETUP-on state is a live board; its "
    "first run read 11.07 V at 15 ms (still ramping) and the run was lengthened to 30 ms. The lights in 7.39 are switched on at "
    "25 ms, once the board is up.",
    "OKI-78SR-5 model: line regulation (kline, DS +/-0.25 %) was added so +5V_SFX can follow VIN_PROT at all (7.43/7.44); its "
    "self-check M.54L failed on its first run (2.0 % instead of 0.25 %) because the model's turn-on edge at 7 V was 0.25 V wide and "
    "still held the output low at 7.5 V (the edge scaled the set point). The edge now gates the output current only (a sharper "
    "edge, tried first, stalled the solver at start-up); every circuit was run again after it.",
    "MOSFET threshold corners for circuit 6: a low-threshold card (VGS(th) 1.2 V, the DS minimum, M.10L) was added next to the "
    "high-threshold one before circuit 6's first full run.",
    "Circuit 7 speaker run: the first runs put S12 in both J1 and J2; there is one S12 per unit, so J1 now holds S9.",
    "LM74502 model (circuit 1, during development): the charge-pump enable (Bcp) was given a 0.05 V width and a -0.15 V offset "
    "after the first circuit 1 run, which read 889 mA of SETUP inrush (1.10) from the pump starting early; it now reads 602 mA "
    "against the hand's 584 mA.",
    "Power-up helper settle() (circuits 7, 8): a power-up the solver cannot get through is retried with another supply ramp and "
    "step limit (logged below), added when circuit 8's rails first failed to start after the OKI model change.",
    "mutants.py's score over its runs: 15 of 18 on the first run, 17 on the second, 18 on the third. Between them: a part "
    "a fault removes (D8) or puts with every pin on GND (NT1) is read as 0 A / 0 W instead of stopping its run; the "
    "PWM runs of circuits 4 and 5 run without their freewheel diode when a fault removes it (so D8 removed is now caught by "
    "Q8's drain overshoot, 5.09/5.10, about 60 V against 40 V, and not only by 9.22b reading 0 W); D8 removed was also given "
    "circuit 9; the light rings' inputs got their keeper (D7 bypassed could not run before); and checks that multiply by "
    "a part's value now read it from the netlist (R11, R31, R32, C22), so a wrong value reaches the arithmetic.",
    "mutants.py departs from B.5 in one rule: B.5 refused to run when the baseline had any FAIL; here a check that FAILS on the real "
    "netlist (9.02b until the second review below) is simply never counted as a catch, and the others still count.",
    "Circuit 7 speaker band: the first run's DFT did not take the mean off, so +5V_SFX's 5 V leaked into the bins (7.44 read 5.7 mV); "
    "the mean is now removed first.",
    "Circuit 8: 8.30's guard read '3 A' where the hand line reads '3.0 A' (ERROR, fixed). 8.31 (13.5 A double fault) first used S12, "
    "which cannot push 13.5 A through its own 13.5 A limit; a 20 A-limit source (S12hi, test only) is used.",
    "Circuit 9 (first run): 9.06 compared U8's lowest VS (the plug-in ring, -27.5 V) with the hand's steady -26.4 V; the hand comparison "
    "now uses the settled value (9.06d) and the lowest keeps the -65 V limit (9.06c). 9.21c's first limit (FR_IN_F <= 0.1 V) read "
    "105 mV of Q7 leakage; the limit is now what 'blocked' means for U10 (under its 1.24 V EN/UVLO). 9.26b read 1.98 V: U7 was "
    "modelled drawing its full 0.7 mA in UVLO (the DS start-up current is 75 uA typ; model corrected, self-check M.44 added) and "
    "C34 was still charging at 40 ms (run lengthened to 150 ms); its band is one-sided (the hand puts all the leakage into R42). "
    "The supply model gained its output capacitor (470 uF, ASSUMED) after circuit 9's runs: without it nothing absorbed the cable "
    "inductor's current when a FET snapped off or two supplies met, five mis-plug runs could not be simulated, and row 5's slow "
    "ramp showed non-physical 60-100 V spikes at U8's trip (a FAIL of 9.05c on that run). Circuits 7, 8 and 9 were run again with it. "
    "After the first mutants.py run: the light rings' data inputs got a 1 Mohm keeper (the D7-bypassed fault could not be "
    "simulated: singular matrix at U4's outputs), starting values are given only for nodes the deck has, and a part with "
    "every pin on GND is no longer current-sensed. All circuits were run again after these.",
    "Rows 4, 5, 6 and 11: once the supply had its output capacitor, the runs labelled 'plugged in live' were in fact the adapter "
    "switching on while plugged in (it rises over its capacitor's charge time, about 1.5-8 ms), so they were relabelled and a "
    "true live plug-in run was added for each (9.04L-9.06L, 9.11L: the adapter up and charged, a 1 us contact into 1 uH). "
    "Row 5's slow ramp, row 11's slow ramp and row 23's second case were also run with a 10 uF and a 47 uF output capacitor "
    "(no rating reached at either; not kept as checks at first: they are now 9.05f-i, 9.11f-i, 9.23e/f).",
    "9.19c (R11 power) had a two-sided 5 % band and read 7.5 % under the hand line, which takes LED2 at 2 V; the violet LED drops "
    "more, so the hand is an upper bound and the band is now one-sided. "
    "9.41e first summed the loss in the lead and the capacitors' ESR only, without the lead's plug-in step (1.13 J), then "
    "with it (25 mJ, F4's 0.11 ohm left out); it is now an energy balance over the capacitors and S24's input. 9.19 first ran "
    "for 40 ms, before S24 (1.5 A) had charged C15-C17 (19.96 V of 25.7 V); it runs 90 ms. The mis-plug runs now raise "
    "the supplies over 1 ms with 10 us steps, after a 150 us step let a floating node ring to -56 V in row 41 (9.41a's "
    "'Q6 VDS 60.5 V' on the first run). A run that cannot be simulated now "
    "makes its own ERROR row instead of stopping the rest of its group, and a failed power-up is retried with another plug-in ramp.",
    "Second review (decisions rev 3.4). 9.02b: its limit was 150 uA (U8 alone) and it FAILED at 177 uA; DEC 11 row 2 now says "
    "<= 150 uA in U8 plus about 77 uA in R1 + R2 (9.45 V / 123k), <= 230 uA, which is the limit, and U8 now runs at its DS "
    "I(REV) maximum, 150 uA (models.lib: new parameter irev, default still the 100 uA typical): 226.9 uA. The other reversed "
    "supplies had no current check; 9.04i, 9.06i, 9.08i, 9.10i, 9.12i, 9.14i, 9.17i and 9.17j now show it (INFO: DEC 11 gives "
    "no figure) against the DS I(REV) maximum + the supply over its OV divider (netlist values) + 1 uA of TVS leakage (M.70, ASSUMED).",
    "Second review, two supplies (9.T): 9.T4 read max(-i) after 30 ms, which is S12's own output current (209 uA), not the "
    "current into it; it is now max(i) (12.8 A while C15-C17 empty into S12, then S24's whole 1.5 A, 9.T4b). 9.23d had the "
    "same sign error (now 13.5 A, S12's sink limit). The run is lengthened from 90 to 150 ms (it settles by 75 ms) and the "
    "ratings are gated: Q4 and Q3 against Fig. 11 per pulse (9.T5/9.T6), F2's I2t against 60 A2s (9.T7), C15-C17 against 35 V "
    "(9.T8). A second case with an S12 that cannot sink (9.TN, 300 ms, ASSUMED 1 kohm own load) shows the trip and re-close "
    "cycle, gated the same way (9.TN5-9.TN8) and S12's output against DEC 11's 16.82 V (9.TN2).",
    "Second review, 1.13: the run feeds SETUP from an ideal 12.24 V source (no supply limit), so 3.013 A is U3 + U5 at their "
    "2.5 A current-limit inception, not a clipped figure; 1.13b repeats it at the DS maximum inception (5.0 A). 9.01d/e power "
    "the board from S9 at 8.55 V held at 2.2 A with no adapter capacitor and the modules at 5 A. All INFO except 9.01e "
    "(VIN_PROT >= 7.0 V at the end, DEC 13).",
    "Second review, 8.03 / 8.04: both read about 22 mV over the hand line because the 1N4148 model's junction (is 2.52 nA) leaks "
    "215 nA of its own at 85 C on top of the subcircuit's ileak. That current is now measured (8.03j) and taken off ileak, so "
    "each diode leaks the figure named: 8.03 reads 3.396 V (hand 3.396 V). The limit is now IOVDD + 0.3 V with IOVDD read from "
    "the run (3.3 V: the same 3.6 V). 8.04 is set at the boundary leakage, 3.0 uA a line, and reads the limit by construction.",
    "Second review, 9.21c: its limit had been moved to 1.0 V after the first run read 105 mV, citing U10's 1.24 V typical "
    "EN/UVLO threshold; it is now the DS rising minimum, 1.16 V. 9.21e (INFO) adds Q7 at its DS IDSS maximum.",
    "Second review, ground bounce: 7.48-7.53 added (NT1 at 1 and 10 nH: re-crossings of 1.0 V by Q5's VGS at the die once off, "
    "gated at 0 against DEC 13's VGS(th) min; VGS against the PGND_UV net and NT1's voltage, INFO). 8.04 lost its limit "
    "(it sits on it by construction).",
]

NETLIST_NOTES = [
    "No disagreement between `netlist.json` and `decisions.md` was found in the parts these circuits use.",
    "NT1 and NT2 have no electrical value in the netlist ('at least 1 mm of 1 oz'): modelled as 0.5 mOhm and 1 nH (models.lib NETTIE).",
    "XF2 (the ATO fuse holder) is listed on the same two nets as F2; it is not an electrical part here (F2 is the fuse).",
    "JP1 is open by default in both the netlist and DEC 7 (simulated open).",
]


def write_results(R, secs):
    n, st = summary(R)
    ng = NgSpice.get()
    old_mut = ""
    if os.path.exists(RESULTS_PATH):
        txt = open(RESULTS_PATH, encoding="utf-8").read()
        if MUT_BEGIN in txt and MUT_END in txt:
            old_mut = txt[txt.index(MUT_BEGIN):txt.index(MUT_END) + len(MUT_END)]
    if not old_mut:
        old_mut = f"{MUT_BEGIN}\n## Fault injection (mutants.py)\n\n_Not run yet: `python3 -I b6/tests/sim/mutants.py --write-results` fills this section._\n{MUT_END}"
    by = {r["id"]: r for r in R.rows}

    def v(cid):
        r = by.get(cid)
        return fmt(r["sim"], r["unit"]) if r and r["sim"] is not None else "?"

    def stt(cid):
        r = by.get(cid)
        return r["status"] if r else "not run"

    out = []
    w = out.append
    w("# MagicMillipod carrier rev B.6: circuit simulation results")
    w("")
    w(f"Written by `python3 -I b6/tests/sim/run_sim.py --write-results` on {time.strftime('%Y-%m-%d %H:%M')}, from the unmodified "
      f"`b6/design/netlist.json` and `b6/tests/sim/models.lib`. Simulator: {ng.version} (the library inside KiCad), {ng.runs} "
      f"simulations in {secs:.0f} s.")
    w("")
    w(f"**{n} checks: {st['PASS']} PASS, {st['INFO']} INFO (shown, not gated), {st['FAIL']} FAIL, {st['ERROR']} ERROR.** "
      "`run_sim.py` exits 0 only when there is no FAIL and no ERROR.")
    w("")
    fails = [r for r in R.rows if r["status"] in ("FAIL", "ERROR")]
    w("## FAIL and ERROR rows")
    w("")
    if not fails:
        w("None.")
    for r in fails:
        w(f"* **{r['id']} {r['status']}**: {_md(r['quantity'])}: {fmt(r['sim'], r['unit'])}"
          + (f" (hand {fmt(r['hand_val'], r['unit'])}, {r['hand_txt'].split(':')[0]})" if r["hand_val"] is not None else "")
          + (f"; limit {r['limit'][0]} {fmt(r['limit'][1], r['unit'])} ({_md(r['limit'][2])})" if r["limit"] else "")
          + f". {_md(r['why'])}." + (f" _{_md(r['note'])}_" if r["note"] else ""))
    w("")
    w("## Not shown harmless (INFO rows over a limit)")
    w("")
    over = [r for r in R.rows if r["status"] == "INFO" and r.get("lim_ok") is False]
    if not over:
        w("None.")
    for r in over:
        w(f"* **{r['id']}**: {_md(r['quantity'])}: {fmt(r['sim'], r['unit'])}"
          + (f" (limit {r['limit'][0]} {fmt(r['limit'][1], r['unit'])})" if r["limit"] else "") + (f". _{_md(r['note'])}_" if r["note"] else ""))
    w("")
    w("## DUTY_MIN = 2 (DEC 6.1 / 13)")
    w("")
    w(f"* Light rises with every count from DUTY_MIN up: UV {v('6.52')} (smallest count-to-count ratio, {stt('6.52')}), fridge "
      f"{v('6.55')} ({stt('6.55')}), against 1.001.")
    w(f"* The DUTY_MIN pulse is the same every cycle: fully-on time changes by {v('6.48')} (Q5) and {v('6.50')} (Q8) from cycle to cycle, "
      f"the light by {v('6.49')} and {v('6.51')}, against 1 % ({stt('6.48')}, {stt('6.50')}).")
    w(f"* Spread over VDD 7.6-8.4 V and the threshold corners at DUTY_MIN: Q5 {v('6.45')}, Q8 {v('6.47')} (<= 2x, {stt('6.45')}, "
      f"{stt('6.47')}). At 1 count: Q5 {v('6.44')}, Q8 {v('6.46')} (information; Q8 over 2x).")
    w("* Q8's fully-on time (typical threshold, 25 C), VDD 7.6 / 8.4 V:")
    w("")
    w("| counts | Q8 7.6 V | Q8 8.4 V | hand (14.41-14.48) | Q5 7.6 V | Q5 8.4 V |")
    w("|---|---|---|---|---|---|")
    for k in range(10):
        a, b = f"6.{21 + 2 * k}", f"6.{22 + 2 * k}"
        qa, qb = f"6.{1 + 2 * k:02d}", f"6.{2 + 2 * k:02d}"
        ha = by.get(a, {}).get("hand_val") if by.get(a) else None
        hb = by.get(b, {}).get("hand_val") if by.get(b) else None
        hand = f"{fmt(ha, 's')} / {fmt(hb, 's')}" if ha is not None else ""
        w(f"| {k + 1} | {v(a)} | {v(b)} | {hand} | {v(qa)} | {v(qb)} |")
    w("")
    w(f"* Q8 at 1 count, slowest threshold corner: {v('6.41')} / {v('6.42')} (fully on from 1 count). DEC 6.1 gives Q8 49 / 61 ns "
      "at 1 count and 141 / 152 ns at 2; the hand lines 14.41-14.44 give 34.6 / 48 and 130 / 143 ns. The simulation sits with DEC 6.1 "
      "at 2 counts and above both at 1 count; from 3 counts on it agrees with the hand lines.")
    w(f"* Verdict: DUTY_MIN = 2 holds on every gated check above. DUTY_MIN = 1 would not: Q8's spread at 1 count is {v('6.46')} "
      "against the 2x rule. That is the only check that catches mutants.py's 'DUTY_MIN set to 1' fault, by a margin of a few per cent.")
    w("")
    w("## Coupling into the speaker band (circuit 7)")
    w("")
    for cid in ("7.40", "7.41", "7.42", "7.43", "7.44", "7.45", "7.46", "7.47"):
        r = by.get(cid)
        if r:
            w(f"* {cid}: {_md(r['quantity'])}: **{v(cid)}**")
    w("")
    w("Read 7.41 and 7.44 as 'under the solver's resolution', not as figures: they sit far below its voltage tolerance "
      "(10 uV absolute, plus 0.1 % of the node), and they moved by a factor of 2-5 between runs that changed nothing near "
      "them. The conducted coupling is below about 10 uV; the magnetic pick-up (7.45, 7.46, ASSUMED geometry) is the "
      "larger path. All of it assumes isolated adapters (no path to mains earth).")
    w("")
    w("## Assumptions (ASSUMED: not stated by any source)")
    w("")
    for a in ASSUMPTIONS:
        w(f"* {a}")
    w("")
    w("## Changed after a first run, said plainly")
    w("")
    for a in CHANGED_AFTER_FIRST_RUN:
        w(f"* {a}")
    w("")
    w("## What could not be simulated, and why")
    w("")
    for a in NOT_SIMULATED:
        w(f"* {a}")
    w("")
    w("## Netlist and decisions.md")
    w("")
    for a in NETLIST_NOTES:
        w(f"* {a}")
    w("")
    w("## Solver retries in this run")
    w("")
    if not RETRY_LOG:
        w("None.")
    else:
        cnt = {}
        for title, what in RETRY_LOG:
            cnt.setdefault(title, []).append(what)
        w(f"{len(RETRY_LOG)} retries in {len(cnt)} runs. A retry loosens the solver's absolute tolerances or the first time step "
          "(or, in circuit 9, changes the plug-in ramp); every result was still checked against its limits.")
        w("")
        for title, whats in cnt.items():
            w(f"* {_md(title)}: {len(whats)} ({_md(whats[-1])})")
    w("")
    w("## How to read the tables")
    w("")
    w("* Every circuit is built from `b6/design/netlist.json` by net name and part value; only the device models (`models.lib`, each "
      "checked against its datasheet in circuit 0) and the outside world are written by hand.")
    w("* **Hand calc** is the line of `b6/tests/numbers/RESULTS.md` with that number, read at run time; a guard word must still be in "
      "that line, or the check is an ERROR. A check FAILS when it breaks its **limit** or falls outside its **agreement** band. "
      "Bands were fixed before each check's first run, except as listed above.")
    w("* Each circuit ends with a floating-node check: a node with no DC path to ground is a FAIL, even though the run is given a "
      "1 Tohm keeper to finish.")
    w("* Circuit 9 runs every mis-plug row electrically, whether or not the plug fits, and scans every part the run reaches against "
      "its rating (capacitor voltage, FET VDS / VGS, diode reverse voltage and average current, TVS clamping, regulator and driver "
      "inputs, the LM74502's VS and GATE-SRC). A row DEC 11 calls harmless FAILS on any broken rating; a fuse over its hold "
      "current or a supply at its limit is listed as protection acting, not harm.")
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
    w(old_mut)
    w("")
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


# __WRITE_RESULTS__

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
