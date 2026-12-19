#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent wiring checks for the MagicMillipod carrier board, revision B.6
(a shield on an ELEGOO Mega 2560 R3).

Written from b6/design/decisions.md (revision 3.2) and b6/design/PINS.md alone,
WITHOUT looking at the wiring list it checks (b6/design/netlist.json) or at the
script that writes it (netlist.py), so that a slip in the wiring list is not
copied into its own test. b6/design/PINKEYS.md was used only to spell part
kinds and pin keys the way the wiring list does.

Run (Python 3 standard library only), from the project folder:

    python3 -I b6/tests/wiring/test_wiring.py            # checks b6/design/netlist.json
    python3 -I b6/tests/wiring/test_wiring.py -v         # every check by name
    NETLIST=/some/other.json python3 -I b6/tests/wiring/test_wiring.py

Three groups of test classes, told apart by the first letter of the class name:

  S...  self-checks of this file: value readers, its own tables, the window
        arithmetic, and a made-up board built from the tables, which must pass
        every A and B check. They never read the netlist.
  A...  LAYER A, table checks: decisions.md's part tables ("Connections"
        columns) repeated part by part and pin by pin.
  B...  LAYER B, reasoning checks on a small graph model of the netlist. They
        do not look nets up in the layer A tables. They start at the jacks, the
        Mega header and the sound board and follow the copper, and work out
        the numbers (cut-off windows, inrush, clamp currents) from part values.

mutants.py (same folder) breaks the netlist in memory, one fault at a time,
and shows which check catches each.
"""
import collections
import json
import os
import re
import sys
import unittest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))          # .../b6/tests/wiring
B6_DIR = os.path.dirname(os.path.dirname(HERE))            # .../b6
DEFAULT_NETLIST = os.path.join(B6_DIR, "design", "netlist.json")

GND = "GND"
P5 = "+5V"            # our ring rail (U3)
P5SFX = "+5V_SFX"     # the sound board's rail (U5)
P5MEGA = "+5V_MEGA"   # the Mega's own 5 V


# =============================================================================
# Loading (lazy, with an in-memory override for mutants.py)
# =============================================================================

class NetlistProblem(AssertionError):
    """Raised by the accessors, so a missing part or pin is a named FAILURE, not a crash."""


_override = None
_cache = {}


def netlist_path():
    return os.environ.get("NETLIST") or DEFAULT_NETLIST


def set_netlist(data):
    """Used by mutants.py and the S checks: check this dict instead of the file. None = back to the file."""
    global _override
    _override = data
    _cache.clear()


def raw_netlist():
    if _override is not None:
        return _override
    if "raw" not in _cache:
        path = netlist_path()
        if not os.path.isfile(path):
            raise NetlistProblem(
                "NETLIST FILE MISSING: %s\nNothing was checked. Write the wiring list there, "
                "or point the NETLIST environment variable at it." % path)
        try:
            with open(path, encoding="utf-8") as fh:
                _cache["raw"] = json.load(fh)
        except ValueError as exc:
            raise NetlistProblem("NETLIST FILE IS NOT VALID JSON: %s (%s)" % (path, exc))
    return _cache["raw"]


def board():
    if "board" not in _cache:
        _cache["board"] = Board(raw_netlist())
    return _cache["board"]


# Parts that are copper or a socket on the board itself: they count as present
# whether or not a part is soldered there (J9 is "not fitted" but its pads are wired).
COPPER_KINDS = ("connector", "barrel_jack", "mega_header", "jumper2", "testpoint", "hole", "net_tie")


class Board(object):
    """Thin, strict view of the netlist. Every lookup failure is a NetlistProblem."""

    def __init__(self, data):
        if not isinstance(data, dict):
            raise NetlistProblem("the netlist's top level is not a JSON object")
        parts = data.get("parts")
        if not isinstance(parts, dict):
            raise NetlistProblem('the netlist has no "parts" object')
        self.data = data
        self.parts = parts
        self._nets = None
        self.memo = {}

    def has(self, ref):
        return ref in self.parts

    def part(self, ref):
        if ref not in self.parts:
            raise NetlistProblem("part %s is not in the netlist" % ref)
        p = self.parts[ref]
        if not isinstance(p, dict):
            raise NetlistProblem("part %s is not a JSON object" % ref)
        return p

    def kind(self, ref):
        return self.part(ref).get("kind")

    def value(self, ref):
        v = self.part(ref).get("value")
        return "" if v is None else str(v)

    def label(self, ref):
        v = self.part(ref).get("label")
        return "" if v is None else str(v)

    def pins(self, ref):
        pins = self.part(ref).get("pins")
        if pins is None:
            return {}
        if not isinstance(pins, dict):
            raise NetlistProblem('part %s: "pins" is not a JSON object' % ref)
        return pins

    def net(self, ref, pin):
        """Net on a pin (None when the pin is explicitly not connected). A missing key fails."""
        pins = self.pins(ref)
        if pin not in pins:
            raise NetlistProblem("part %s has no pin %r (it has: %s)"
                                 % (ref, pin, ", ".join(sorted(map(str, pins))) or "none"))
        n = pins[pin]
        if n is not None and not isinstance(n, str):
            raise NetlistProblem("part %s pin %s: net is neither text nor null" % (ref, pin))
        return n

    def need(self, ref, pin):
        n = self.net(ref, pin)
        if n is None:
            raise NetlistProblem("%s pin %s is not connected (null)" % (ref, pin))
        return n

    def on_board(self, ref):
        p = self.parts.get(ref)
        if not isinstance(p, dict):
            return False
        return p.get("fitted") is not False or p.get("kind") in COPPER_KINDS

    def of_kind(self, *kinds):
        return sorted(r for r, p in self.parts.items()
                      if isinstance(p, dict) and p.get("kind") in kinds and self.on_board(r))

    def nets(self):
        """net -> sorted list of (ref, pin)."""
        if self._nets is None:
            nets = collections.defaultdict(list)
            for ref, p in self.parts.items():
                if not isinstance(p, dict) or not isinstance(p.get("pins"), dict):
                    continue
                for pin, n in p["pins"].items():
                    if isinstance(n, str):
                        nets[n].append((ref, str(pin)))
            self._nets = dict((n, sorted(m)) for n, m in nets.items())
        return self._nets

    def members(self, net):
        return list(self.nets().get(net, []))

    def solid(self, net, *skip):
        """Members of a net, without test points and without the parts named in skip."""
        return [(r, p) for r, p in self.members(net)
                if r not in skip and self.parts.get(r, {}).get("kind") != "testpoint"]


def show(members):
    return ", ".join("%s.%s" % (r, p) for r, p in sorted(members)) or "nothing"


# =============================================================================
# Reading values out of free text
# =============================================================================

_R_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s*(meg|Meg|MEG|[kKmMrR])?(\d+)?\s*"
    r"(?:[oO][hH][mM][sS]?|Ω|Ω)?(?![A-Za-z0-9])")
_R_SCALE = {None: 1.0, "r": 1.0, "R": 1.0, "k": 1e3, "K": 1e3,
            "M": 1e6, "meg": 1e6, "Meg": 1e6, "MEG": 1e6, "m": 1e-3}


def parse_resistance(text):
    """'10k', '4k7', '4.7k', '330R', '330 Ω', '10M', '113k 1 % 0805' -> ohms. None if unreadable."""
    if text is None:
        return None
    s = str(text).strip().replace(",", ".")
    m = _R_RE.match(s)
    if not m:
        return None
    num, mult, frac = m.group(1), m.group(2), m.group(3)
    if frac:
        if not mult or "." in num:
            return None
        val = float("%s.%s" % (num, frac))
    else:
        val = float(num)
    return val * _R_SCALE[mult]


_C_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*([pPnNuUµμ]|m(?=F))(\d+)?\s*F?(?![A-Za-z0-9])")
_C_SCALE = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3}


def parse_capacitance(text):
    """'100 nF', '0.47 µF 25 V', '1000uF 35V', '4u7' -> farads. None if unreadable."""
    if text is None:
        return None
    s = str(text).replace(",", ".")
    m = _C_RE.search(s)
    if not m:
        return None
    num, unit, frac = m.group(1), m.group(2), m.group(3)
    if frac:
        if "." in num:
            return None
        val = float("%s.%s" % (num, frac))
    else:
        val = float(num)
    unit = unit if unit in _C_SCALE else unit.lower()
    return val * _C_SCALE[unit]


_V_RE = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*V(?:DC|dc)?(?![A-Za-z0-9])")


def parse_voltage(text):
    """First 'NN V' in the text ('470 uF 35V' -> 35.0). Ignores things like Y5V and 3V3."""
    if text is None:
        return None
    m = _V_RE.search(str(text).replace(",", "."))
    return float(m.group(1)) if m else None


def squash(text):
    """Upper-case with everything but letters and digits removed: 'LM2937ES-8.0/NOPB' -> 'LM2937ES80NOPB'."""
    return re.sub(r"[^A-Z0-9]", "", str(text or "").upper())


def label_key(text):
    """Labels compared without spaces or dots, keeping + and - ('VOL−' and 'VOL -' agree)."""
    s = str(text or "").upper().replace("−", "-").replace("–", "-")
    return re.sub(r"[^A-Z0-9+\-]", "", s)


def close(a, b, tol=0.011):
    return a is not None and b is not None and abs(a - b) <= tol * abs(b)


def jumper_state(part):
    """'open', 'closed' or None for a solder jumper. The schema has no field for it,
    so a "default" field is read if there is one, then the value text."""
    for text in (part.get("default"), part.get("value")):
        s = squash(text)
        if not s:
            continue
        if "OPEN" in s:
            return "open"
        if "CLOSED" in s or "BRIDGED" in s or "SHORTED" in s:
            return "closed"
    if part.get("fitted") is False:
        return "open"
    return None


# =============================================================================
# Figures used by layer B, each with the decisions.md section it comes from
# =============================================================================

S24_MAX = 26.4          # §11: fridge supply 24 V, +10 % assumed
S12_MAX = 12.24         # §2.2 item 3, §4.2: Waveform 12 V +2 %
S9_CLAMP = 12.6         # §2.2 item 1: the 9 V adapter's own over-voltage clamp
LOAD_DUMP = 0.15        # §4.2: rise when the UV switches off from 8 A
BLOCK_MIN = 21.6        # §2.2 item 2, §4.2: the 24 V supply at -10 %, must always be blocked
UV_RAIL_MAX = 16.9      # §13 UV cut-off row: UV_12V <= 16.9 V while fed through J2
OV_RISE = (1.165, 1.333)  # §2.2: LM74502 OV trip rising, min / max
OV_FALL_MIN = 1.063     # §2.2: release falling, min
OV_LEAK = 110e-9        # §2.2: OV pin leakage, max
DIV_SPREAD = 0.0135     # §2.2: 1 % + 100 ppm/K x 35 K
I_GATE_MAX = 77e-6      # §2.1: LM74502 I_GATE 40/60/77 uA
MEGA_VIN_CAP = 47e-6    # §2.1: the Mega's own input capacitor, about 47 uF (not stated there)
INRUSH_MAX = {"SETUP": 1.0, "UV": 1.5, "FRIDGE": 1.0}   # §13 inrush row, first plug-in
DVDT_EMPTY_MAX = 3.0    # §2.1 R38 "empties it in a few seconds"; §13: R x C 0.22 / 2.2 / 0.33 s
VCAP_MIN = 72e-9        # §2.1 VCAP rule: 10 x two NTMFS gates (2 x 3.6 nF)
GATE_PUMP = 15.0        # §13: GATE - SRC <= 15 V (the VCAP capacitor sees the charge pump)
LDO_OUT_MAX = 8.4       # §2.1: U11 7.6-8.4 V
LDO_OUT_CAP_MIN = 10e-6  # §2.1: TI asks for at least 10 uF on U11's output
OKI_OUT_MAX = 5.2       # §3.1: OKI-78SR 4.8-5.2 V
OKI_CAP_MAX = 3300e-6   # §3.1: Murata allows up to 3300 uF
MEGA_5V_MAX = 5.5       # ASSUMED: the Mega's own 5 V, USB 5 V + 10 %
U7_VIH = 2.3            # §4.4: input high at 2.3 V max
U7_UVLO_MIN = 3.7       # §2.4: UCC27524A start threshold, min
D7_LEAK = 2.9e-3        # §2.4: D7 reverse leakage at 60 C
MEGA_VCC = 5.0
MEGA_PIN_MAX_A = 0.020  # ATmega2560 40 mA absolute (§4.4); half of it taken as the working limit
BUTTON_FAULT_V = 24.0   # §8: 24 V touching BTN_EXT or STAFF_EXT
BAT85_VF_10MA = 0.40    # §8: BAT85 0.32-0.40 V at 1-10 mA
CLAMP_I_MAX = 5e-3      # §13 button clamp: clamp current <= 5 mA
CLAMP_V_OVER = 0.4      # §13 button clamp: pin <= VCC + 0.4 V
CLAMP_LEAK = 20e-6      # §8: BAT85 leakage taken when warm
LOW_MAX = 0.5           # a button's LOW through its series resistor stays under this (VIL is 1.5 V, §8)
RES_W = 0.25            # header of decisions.md: resistors are 0.25 W
SFX_PULLUP = 100e3      # §7.4: the sound board's own 100k pull-up
SFX_IOVDD = 3.3
AHCT_VIH = 2.0          # §7.4
AHCT_VIL = 0.8          # §7.4 ("under VIL 0.8 V")
AHCT_II = 1e-6          # §7.4: input leakage up to 1 uA, even with VCC = 0
HOLD_MARGIN = 0.25      # ASSUMED margin on the U6 input holders (§7.4 gets 2.72 V vs 2.0 V and 0.47 V vs 0.8 V)
SFX_SERIES_MIN = 1e3    # §7.4: a sketch driving D19/A0 meets the buffer through 1k (at most 5 mA)
RING_TAU_MAX = 0.2e-6   # §12: tau = R x 215 pF < 0.2 us
RING_CABLE_C = 215e-12  # §8.1, §12: cable 200 pF + 15 pF
RING_PULLDOWN_MAX = 10e3   # §8.1: 10k pull-downs hold the rings idle while the Mega resets
LED_VF = 2.0            # §3.1, §4.1, §5.1: (V - 2) / R
LED_I_MAX = 10e-3       # 3 mm indicator LED: the design runs them at 2.2-4.7 mA
VIN_SENSE_SPLIT = 2.0   # §9.1: the code flags a 12 V adapter "over 2.0 V"
S9_MAX = 9.45           # §2.2 item 1: 9 V adapter at +5 %
S12_NOM = 12.0
SPLIT_TOL = 0.02        # two 1 % resistors

# Input jacks and output jacks, by role. Everything else is found by following the copper.
INPUT_JACKS = (("SETUP", "J1"), ("UV", "J2"), ("FRIDGE", "J3"))
# (light, output jack, its supply's input jack, Mega timer pin, driver input, driver output)
LIGHTS = (("UV", "J7", "J2", "D6", "INA", "OUTA"),
          ("FRIDGE", "J12", "J3", "D7", "INB", "OUTB"))

LM_KEYS = ("EN/UVLO", "GND", "NC", "VCAP", "VS", "GATE", "OV", "SRC")
AHCT_CHANNELS = (("1A", "1Y", "OE_1"), ("2A", "2Y", "OE_4"), ("3A", "3Y", "OE_10"), ("4A", "4Y", "OE_13"))


# =============================================================================
# The graph model used by layer B
# =============================================================================

El = collections.namedtuple("El", "ref label type a b x")

TWO_PIN_KEYS = (("1", "2"), ("A", "K"))


def ends(b, ref):
    """(net, net) on a two-terminal part, in key order 1/2 or A/K."""
    pins = b.pins(ref)
    for k1, k2 in TWO_PIN_KEYS:
        if k1 in pins and k2 in pins and len(pins) == 2:
            return b.net(ref, k1), b.net(ref, k2)
    raise NetlistProblem("%s is not a two-terminal part (pins: %s)" % (ref, ", ".join(sorted(map(str, pins)))))


def other_end(b, ref, net):
    n1, n2 = ends(b, ref)
    if n1 == net:
        return n2
    if n2 == net:
        return n1
    raise NetlistProblem("%s is not on %s" % (ref, net))


def elements(b):
    """Every conduction element in the netlist. A missing pin key is a NetlistProblem
    (so a renamed key cannot quietly empty the graph); a null pin drops the element.

    type    a -> b means
    R       resistor (x = ohms, None if unreadable)
    CAP     ordinary capacitor (x = farads)
    ECAP    electrolytic, a = minus, b = plus (the way it conducts when reversed)
    FUSE    fuse. A fuse HOLDER is not an element: its clips are joined only by
            the fuse sitting in it
    TVS     bidirectional TVS (conducts only above 31 V; no search below uses it)
    TIE     net tie
    JUMPER  2-pad solder jumper (x = True when closed as built)
    SWITCH  tactile switch or one DIP position
    DIODE   diode or LED, a = anode, b = cathode
    BODY    N-MOSFET body diode, a = source, b = drain
    CHANNEL N-MOSFET channel, drain - source
    REG     regulator, a = input, b = output
    LOAD    something that conducts from its ground pin (a) to its supply pin (b)
            when the supply is the wrong way round
    """
    out = []

    def add(ref, label, typ, a, bb, x=None):
        if isinstance(a, str) and isinstance(bb, str):
            out.append(El(ref, label, typ, a, bb, x))

    for ref in sorted(b.parts):
        if not isinstance(b.parts[ref], dict) or not b.on_board(ref):
            continue
        k = b.kind(ref)
        n = lambda pin: b.net(ref, pin)   # noqa: E731  (strict: a missing key raises)
        if k == "resistor":
            add(ref, ref, "R", n("1"), n("2"), parse_resistance(b.value(ref)))
        elif k == "capacitor":
            add(ref, ref, "CAP", n("1"), n("2"), parse_capacitance(b.value(ref)))
        elif k == "capacitor_polarised":
            add(ref, ref + " (electrolytic, backwards)", "ECAP", n("2"), n("1"), parse_capacitance(b.value(ref)))
        elif k == "fuse":
            add(ref, ref, "FUSE", n("1"), n("2"))
        elif k == "tvs_bidirectional":
            add(ref, ref, "TVS", n("1"), n("2"))
        elif k == "net_tie":
            add(ref, ref, "TIE", n("1"), n("2"))
        elif k == "jumper2":
            add(ref, ref, "JUMPER", n("1"), n("2"), jumper_state(b.part(ref)) == "closed")
        elif k == "tactile_switch":
            add(ref, ref, "SWITCH", n("1"), n("2"))
        elif k == "dip_switch":
            for pin in sorted(b.pins(ref)):
                if str(pin).endswith("A"):
                    add(ref, "%s position %s" % (ref, str(pin)[:-1]), "SWITCH", n(pin), n(str(pin)[:-1] + "B"))
        elif k in ("diode", "led"):
            add(ref, ref, "DIODE", n("A"), n("K"), k)
        elif k == "nmos":
            add(ref, ref + " body diode", "BODY", n("S"), n("D"))
            add(ref, ref + " channel", "CHANNEL", n("D"), n("S"))
        elif k == "regulator":
            add(ref, ref, "REG", n("VIN"), n("VOUT"))
            add(ref, ref + " (reverse-fed)", "LOAD", n("GND"), n("VIN"))
            add(ref, ref + " (reverse-fed)", "LOAD", n("GND"), n("VOUT"))
        elif k == "ic":
            keys = set(b.pins(ref))
            if {"IN", "OUT", "GND_2"} <= keys:                       # the 8 V LDO
                add(ref, ref, "REG", n("IN"), n("OUT"))
                add(ref, ref + " (reverse-fed)", "LOAD", n("GND_2"), n("IN"))
                add(ref, ref + " (reverse-fed)", "LOAD", n("GND_2"), n("OUT"))
            elif {"VCC", "GND"} <= keys:                             # logic buffer
                add(ref, ref + " (reverse-fed)", "LOAD", n("GND"), n("VCC"))
            elif {"VDD", "GND"} <= keys:                             # gate driver
                add(ref, ref + " (reverse-fed)", "LOAD", n("GND"), n("VDD"))
            # The LM74502 is made to sit on a reversed input (VS to -65 V): no LOAD.
        elif k == "module":
            gnds = sorted(p for p in b.pins(ref) if str(p).startswith("GND"))
            if gnds and "VIN" in b.pins(ref):
                add(ref, ref + " (reverse-fed)", "LOAD", n(gnds[0]), n("VIN"))
    return out


def AS_BUILT(e):
    return "both" if e.x else None


def build(b, rules, skip=(), only=None):
    """Adjacency map net -> [(net, label)]. rules: type -> 'both' | 'fwd' | None or a
    function of the element. A JUMPER not named in rules conducts as built.
    skip: refs left out. only: if given, the refs whose CHANNEL is forced on."""
    adj = collections.defaultdict(list)
    for e in elements(b):
        if e.ref in skip:
            continue
        mode = rules.get(e.type, AS_BUILT if e.type == "JUMPER" else None)
        if only is not None and e.type == "CHANNEL" and e.ref in only:
            mode = "both"
        if callable(mode):
            mode = mode(e)
        if not mode:
            continue
        adj[e.a].append((e.b, e.label))
        if mode == "both":
            adj[e.b].append((e.a, e.label))
    return adj


def search(adj, starts, stop=()):
    """Breadth-first search: net -> (previous net, label) for every net reached.
    Nets in stop are reached but not walked through."""
    starts = list(starts)
    seen = dict((s, None) for s in starts)
    queue = collections.deque(starts)
    while queue:
        n = queue.popleft()
        if n in stop and n not in starts:
            continue
        for nxt, label in adj.get(n, ()):
            if nxt not in seen:
                seen[nxt] = (n, label)
                queue.append(nxt)
    return seen


def route(seen, net):
    steps = []
    while seen.get(net) is not None:
        prev, label = seen[net]
        steps.append("-[%s]-> %s" % (label, net))
        net = prev
    return " ".join([net] + steps[::-1])


def below(limit):
    return lambda e: "both" if (e.x is None or e.x < limit) else None


DC_ANY = {"R": "both", "FUSE": "both", "TIE": "both", "SWITCH": "both", "JUMPER": "both",
          "DIODE": "both", "CHANNEL": "both", "REG": "both"}
GUARD_ON = {"FUSE": "both", "TIE": "both", "CHANNEL": "both"}
BODY_ONLY = {"FUSE": "both", "TIE": "both", "BODY": "fwd"}
POWER_FORWARD = {"FUSE": "both", "TIE": "both", "DIODE": "fwd", "BODY": "fwd", "CHANNEL": "both", "REG": "fwd"}
# A wrong sketch or a powered rail pushing a 5 V level: every resistor, switch and
# jumper conducts; diodes only forward.
HIGH_PUSH = {"R": "both", "FUSE": "both", "TIE": "both", "JUMPER": "both", "SWITCH": "both",
             "DIODE": "fwd", "BODY": "fwd", "CHANNEL": "both"}
USB_PUSH = {"R": below(10e3), "FUSE": "both", "TIE": "both", "SWITCH": "both",
            "DIODE": "fwd", "BODY": "fwd", "CHANNEL": "both"}
# A reversed plug (B.5's model): diodes and body diodes one way, resistors under 1k
# and fuses both ways, MOSFET channels OPEN, switches closed; plus the parts that
# conduct when their own supply goes negative.
REVERSE = {"R": below(1000.0), "FUSE": "both", "TIE": "both", "SWITCH": "both", "DIODE": "fwd", "BODY": "fwd"}
REVERSE_WITH_LOADS = dict(REVERSE, ECAP="fwd", LOAD="fwd")


# ---- finding things by their pins ------------------------------------------------

def one(items, what):
    items = list(items)
    if len(items) != 1:
        raise NetlistProblem("expected exactly one %s, found %s" % (what, ", ".join(map(str, items)) or "none"))
    return items[0]


def ics_with(b, *keys):
    return [r for r in b.of_kind("ic") if all(k in b.pins(r) for k in keys)]


def controllers(b):
    return ics_with(b, *LM_KEYS)


def driver(b):
    return one(ics_with(b, "INA", "INB", "OUTA", "OUTB", "VDD"), "gate driver (an ic with INA, INB, OUTA, OUTB, VDD)")


def ldo(b):
    return one(ics_with(b, "IN", "OUT"), "8 V regulator (an ic with IN and OUT)")


def buffers(b):
    return ics_with(b, "1A", "1Y", "VCC")


def sound_module(b):
    return one(b.of_kind("module"), "sound board module")


def mega_refs(b):
    return b.of_kind("mega_header")


def mega_name(key):
    """Header key -> Mega pin name: '5V_1' -> '5V', 'GND_35' -> 'GND', 'D22' -> 'D22'."""
    return re.sub(r"^(5V|GND)_\d+$", r"\1", str(key))


def mega_pins(b):
    """[(ref, key, Mega pin name)] over every header."""
    return [(r, k, mega_name(k)) for r in mega_refs(b) for k in sorted(b.pins(r))]


def mega_pin(b, name):
    return one([(r, k) for r, k, nm in mega_pins(b) if k == name], "Mega header pin %s" % name)


def mega_net(b, name):
    r, k = mega_pin(b, name)
    return b.net(r, k)


def mega_power_net(b, name):
    nets = set(b.net(r, k) for r, k, nm in mega_pins(b) if nm == name)
    return one(nets, "net shared by every Mega %s pin" % name)


def grounds(b):
    """GND and every net joined to it by a net tie."""
    g = {GND}
    ties = [ends(b, r) for r in b.of_kind("net_tie")]
    grew = True
    while grew:
        grew = False
        for n1, n2 in ties:
            for x, y in ((n1, n2), (n2, n1)):
                if x in g and y is not None and y not in g:
                    g.add(y)
                    grew = True
    return g


def returns(b):
    """Every supply return: the grounds and the three input jacks' sleeves."""
    r = set(grounds(b))
    for _name, jack in INPUT_JACKS:
        if b.has(jack):
            s = b.net(jack, "sleeve")
            if s:
                r.add(s)
    return r


# ---- the input guards, followed from the jack ---------------------------------------

def fused_line(b, jack):
    """Jack centre -> exactly one fuse -> the fused line. Returns (centre, return, fuse, fused)."""
    centre, ret = b.need(jack, "centre"), b.need(jack, "sleeve")
    if centre == ret:
        raise NetlistProblem("%s: centre and sleeve are on one net (%s)" % (jack, centre))
    rest = [(r, p) for r, p in b.solid(centre, jack) if b.kind(r) != "fuse_holder"]
    fuses = [(r, p) for r, p in rest if b.kind(r) == "fuse" and b.on_board(r)]
    if len(rest) != 1 or len(fuses) != 1:
        raise NetlistProblem("%s centre (%s) must go to one fuse and nothing else; it goes to %s"
                             % (jack, centre, show(rest)))
    fuse = fuses[0][0]
    fused = other_end(b, fuse, centre)
    if fused == centre:
        raise NetlistProblem("%s is bypassed: both its ends are on %s" % (fuse, centre))
    return centre, ret, fuse, fused


def guard_pair(b, fused):
    """The back-to-back pair behind a fused line: (qin, qout, src, gate, out)."""
    fets = [(r, p) for r, p in b.members(fused) if b.kind(r) == "nmos"]
    if len(fets) != 1 or fets[0][1] != "D":
        raise NetlistProblem("the fused line %s must carry exactly one MOSFET, by its drain (the input "
                             "FET); it carries %s" % (fused, show(fets)))
    qin = fets[0][0]
    src, gate = b.need(qin, "S"), b.need(qin, "G")
    srcs = sorted(r for r, p in b.members(src) if b.kind(r) == "nmos" and p == "S")
    if len(srcs) != 2:
        raise NetlistProblem("back-to-back pair: %s's source net %s must join exactly two MOSFET sources; "
                             "it joins %s" % (qin, src, ", ".join(srcs) or "none"))
    qout = [r for r in srcs if r != qin][0]
    if b.need(qout, "G") != gate:
        raise NetlistProblem("back-to-back pair: the gates of %s and %s are not joined (%s, %s)"
                             % (qin, qout, gate, b.net(qout, "G")))
    out = b.need(qout, "D")
    if out in (fused, src, gate):
        raise NetlistProblem("back-to-back pair: %s's drain is on %s" % (qout, out))
    return qin, qout, src, gate, out


def guard_ctrl(b, fused):
    return one([r for r in controllers(b) if b.net(r, "VS") == fused], "LM74502 whose VS is on %s" % fused)


Guard = collections.namedtuple("Guard", "name jack centre ret fuse fused ctrl qin qout src gate out")


def guard(b, jack):
    key = ("guard", jack)
    if key not in b.memo:
        name = dict((j, n) for n, j in INPUT_JACKS)[jack]
        centre, ret, fuse, fused = fused_line(b, jack)
        ctrl = guard_ctrl(b, fused)
        qin, qout, src, gate, out = guard_pair(b, fused)
        b.memo[key] = Guard(name, jack, centre, ret, fuse, fused, ctrl, qin, qout, src, gate, out)
    return b.memo[key]


def ov_divider(b, ctrl, fused, ret):
    """OV pin -> (net, top resistor to the fused line, bottom resistor to the return, filter capacitor)."""
    ov = b.need(ctrl, "OV")
    rest = b.solid(ov, ctrl)
    tops = [r for r, p in rest if b.kind(r) == "resistor" and other_end(b, r, ov) == fused]
    bots = [r for r, p in rest if b.kind(r) == "resistor" and other_end(b, r, ov) == ret]
    caps = [r for r, p in rest if b.kind(r) == "capacitor" and other_end(b, r, ov) == ret]
    if len(rest) != 3 or len(tops) != 1 or len(bots) != 1 or len(caps) != 1:
        raise NetlistProblem("%s's OV pin (%s) must see one resistor from the fused line %s, one resistor "
                             "and one capacitor to the return %s, and nothing else; it sees %s"
                             % (ctrl, ov, fused, ret, show(rest)))
    return ov, tops[0], bots[0], caps[0]


def ov_window(rtop, rbot, spread=DIV_SPREAD):
    """§2.2: threshold = OV pin x (1 + Rtop/Rbot), with the resistor spread applied."""
    kmin = 1.0 + rtop * (1.0 - spread) / (rbot * (1.0 + spread))
    kmax = 1.0 + rtop * (1.0 + spread) / (rbot * (1.0 - spread))
    return dict(trip_min=OV_RISE[0] * kmin, trip_max=OV_RISE[1] * kmax + OV_LEAK * rtop,
                release_min=OV_FALL_MIN * kmin)


def dvdt_network(b, g):
    """Gate -> diode (anode at the gate) -> RG -> node with Cdvdt and a bleed to the return."""
    on_gate = b.solid(g.gate)
    known = {(g.qin, "G"), (g.qout, "G"), (g.ctrl, "GATE")}
    extra = [m for m in on_gate if m not in known]
    diodes = [(r, p) for r, p in extra if b.kind(r) == "diode" and p == "A"]
    if len(extra) != 1 or len(diodes) != 1:
        raise NetlistProblem("%s guard: the gate net %s must carry only the two gates, the LM74502 GATE pin "
                             "and the dv/dt diode's anode; besides those it carries %s"
                             % (g.name, g.gate, show(extra)))
    d = diodes[0][0]
    mid = b.need(d, "K")
    mid_rest = b.solid(mid, d)
    if len(mid_rest) != 1 or b.kind(mid_rest[0][0]) != "resistor":
        raise NetlistProblem("%s guard: the dv/dt diode %s's cathode (%s) must go to one resistor (RG) only; "
                             "it goes to %s" % (g.name, d, mid, show(mid_rest)))
    rg = mid_rest[0][0]
    node = other_end(b, rg, mid)
    node_rest = b.solid(node, rg)
    caps = [r for r, p in node_rest if b.kind(r) == "capacitor" and other_end(b, r, node) == g.ret]
    bleeds = [r for r, p in node_rest if b.kind(r) == "resistor" and other_end(b, r, node) == g.ret]
    if len(node_rest) != 2 or len(caps) != 1 or len(bleeds) != 1:
        raise NetlistProblem("%s guard: the dv/dt node %s must carry one capacitor and one bleed resistor to "
                             "the return %s; it carries %s" % (g.name, node, g.ret, show(node_rest)))
    return d, rg, node, caps[0], bleeds[0]


def caps_between(b, net, others):
    """[(ref, farads)] for every capacitor with one end on net and the other in others."""
    out = []
    for r in b.of_kind("capacitor", "capacitor_polarised"):
        n1, n2 = ends(b, r)
        if (n1 == net and n2 in others) or (n2 == net and n1 in others):
            out.append((r, parse_capacitance(b.value(r))))
    return out


def light(b, ojack):
    """The light's minus (output jack sleeve) -> its switch FET and freewheel diode."""
    sleeve, centre = b.need(ojack, "sleeve"), b.need(ojack, "centre")
    rest = b.solid(sleeve, ojack)
    drains = [r for r, p in rest if b.kind(r) == "nmos" and p == "D"]
    anodes = [r for r, p in rest if b.kind(r) == "diode" and p == "A"]
    if len(rest) != 2 or len(drains) != 1 or len(anodes) != 1:
        raise NetlistProblem("the light's minus (%s sleeve, %s) must go only to its switch FET's drain and its "
                             "freewheel diode's anode; it goes to %s" % (ojack, sleeve, show(rest)))
    return dict(sleeve=sleeve, centre=centre, q=drains[0], d=anodes[0])


def regs_feeding(b, net):
    out = [r for r in b.of_kind("regulator") if b.net(r, "VOUT") == net]
    out += [r for r in ics_with(b, "IN", "OUT") if b.net(r, "OUT") == net]
    return sorted(out)


def powered(b):
    """Every net a supply can lift, followed forward from the input jacks and the Mega's 5V and VIN."""
    starts = [b.need(j, "centre") for _n, j in INPUT_JACKS]
    starts += [mega_power_net(b, "5V"), mega_power_net(b, "VIN")]
    return set(search(build(b, POWER_FORWARD), starts, stop=returns(b)))


def worst_volts(b):
    """net -> the highest steady voltage it can see, worked out from the copper."""
    if "worst" in b.memo:
        return b.memo["worst"]
    w = {}
    for name, jack in INPUT_JACKS:
        g = guard(b, jack)
        w[g.centre] = w[g.fused] = S24_MAX            # rows 5, 11: any supply can be pushed into any input
        ov, top, bot, cap = ov_divider(b, g.ctrl, g.fused, g.ret)
        rt, rb = parse_resistance(b.value(top)), parse_resistance(b.value(bot))
        if rt is None or rb is None:
            raise NetlistProblem("cannot read the %s divider (%s, %s)" % (name, top, bot))
        trip = ov_window(rt, rb)["trip_max"]
        if name == "SETUP":
            w[g.out] = trip                            # §2.2 item 5: a slow ramp up to the trip maximum
        elif name == "UV":
            w[g.out] = max(trip, S24_MAX)              # §11 rows 19, 41: S24 into J7 lifts UV_12V to 26.4 V
        else:
            w[g.out] = max(S24_MAX, 0.0)               # §5.2: the fridge supply itself
    for _l, ojack, _i, _p, _in, _out in LIGHTS:
        w.setdefault(b.need(ojack, "centre"), S24_MAX)
    for r in b.of_kind("regulator"):
        w[b.need(r, "VOUT")] = OKI_OUT_MAX
    for r in ics_with(b, "IN", "OUT"):
        w[b.need(r, "OUT")] = LDO_OUT_MAX
    w[mega_power_net(b, "5V")] = MEGA_5V_MAX
    b.memo["worst"] = w
    return w


# =============================================================================
# LAYER A data: decisions.md's part tables, transcribed part by part
# =============================================================================

EXPECT = collections.OrderedDict()


def _part(ref, section, kind, pins=None, pair=None, value=None, label=None, fitted=True, positions=None):
    """pins: exact key -> net. pair: (first-named net, second-named net) of a two-terminal part.
    positions: DIP switch position -> (A-row net, B-row net)."""
    if ref in EXPECT:
        raise ValueError("duplicate ref %s" % ref)
    EXPECT[ref] = dict(section=section, kind=kind, pins=pins, pair=pair, value=value, label=label,
                       fitted=fitted, positions=positions)


def _res(ref, section, ohms, a, z):
    _part(ref, section, "resistor", pair=(a, z), value=("R", ohms))


def _cap(ref, section, farads, volts, a, z):
    _part(ref, section, "capacitor", pair=(a, z), value=("C", farads, volts))


def _ecap(ref, section, farads, volts, plus, minus):
    _part(ref, section, "capacitor_polarised", pins={"1": plus, "2": minus}, value=("C", farads, volts))


def _tp(ref, section, net):
    _part(ref, section, "testpoint", pins={"1": net})


def _lm74502(vs, gnd, vcap, gate, ov, src):
    return {"EN/UVLO": vs, "GND": gnd, "NC": None, "VCAP": vcap, "VS": vs, "GATE": gate, "OV": ov, "SRC": src}


def _ahct(vcc, a1, y1, a2, y2, a3, y3, a4, y4):
    return {"VCC": vcc, "GND": GND, "OE_1": GND, "OE_4": GND, "OE_10": GND, "OE_13": GND,
            "1A": a1, "1Y": y1, "2A": a2, "2Y": y2, "3A": a3, "3Y": y3, "4A": a4, "4Y": y4}


NTMFS = ("TEXT", ["NTMFS5C628N"])
LM74502 = ("TEXT", ["LM74502"])
SMBJ = ("TEXT", ["SMBJ28CA"])
SB560 = ("TEXT", ["SB560"])
D1N4148 = ("TEXT", ["1N4148"])
BAT85 = ("TEXT", ["BAT85"])
OKI = ("TEXT", ["OKI78SR5"])
AHCT = ("TEXT", ["74AHCT125"])
MFR185 = ("TEXT", ["MFR185"])

# --- §2.1 SETUP input
_part("J1", "2.1", "barrel_jack", pins={"centre": "VIN_SETUP", "sleeve": GND, "switch": None},
      value=("TEXT", ["PJ063AH"]), label="SETUP 9V")
_part("F1", "2.1", "fuse", pair=("VIN_SETUP", "VIN_SETUP_F"), value=("TEXT", ["MFR300"]))
_part("D1", "2.1", "tvs_bidirectional", pair=("VIN_SETUP_F", GND), value=SMBJ)
_cap("C1", "2.1", 1e-6, 50.0, "VIN_SETUP_F", GND)
_part("U8", "2.1", "ic", pins=_lm74502("VIN_SETUP_F", GND, "VCAP_S", "GATE_S", "OV_S", "SRC_S"), value=LM74502)
_cap("C2", "2.1", 0.47e-6, 25.0, "VCAP_S", "VIN_SETUP_F")
_res("R1", "2.1", 113e3, "VIN_SETUP_F", "OV_S")
_res("R2", "2.1", 10e3, "OV_S", GND)
_cap("C3", "2.1", 10e-9, 50.0, "OV_S", GND)
_part("Q1", "2.1", "nmos", pins={"D": "VIN_SETUP_F", "S": "SRC_S", "G": "GATE_S"}, value=NTMFS)
_part("Q2", "2.1", "nmos", pins={"D": "VIN_PROT", "S": "SRC_S", "G": "GATE_S"}, value=NTMFS)
_part("D16", "2.1", "diode", pins={"A": "GATE_S", "K": "DVDT_S_D"}, value=D1N4148)
_res("R37", "2.1", 1e3, "DVDT_S_D", "DVDT_S")
_cap("C32", "2.1", 22e-9, 50.0, "DVDT_S", GND)
_res("R38", "2.1", 10e6, "DVDT_S", GND)
_ecap("C4", "2.1", 100e-6, 35.0, "VIN_PROT", GND)
_part("U11", "2.1", "ic", pins={"IN": "VIN_PROT", "GND_2": GND, "GND_TAB": GND, "OUT": "V8_REG"},
      value=("TEXT", ["LM2937ES80", "LM2937ES8"]))
_cap("C35", "2.1", 1e-6, 50.0, "VIN_PROT", GND)
_ecap("C34", "2.1", 22e-6, 50.0, "V8_REG", GND)
_res("R42", "2.1", 1e3, "V8_REG", GND)
_part("D7", "2.1", "diode", pins={"A": "V8_REG", "K": "VIN_MEGA"}, value=("TEXT", ["1N5819"]))
_tp("TP1", "2.1", "VIN_PROT")
_tp("TP2", "2.1", "VIN_MEGA")

# --- §3.1 the two 5 V rails
_part("U3", "3.1", "regulator", pins={"VIN": "VIN_PROT", "GND": GND, "VOUT": P5}, value=OKI)
_ecap("C5", "3.1", 22e-6, 50.0, "VIN_PROT", GND)
_ecap("C6", "3.1", 470e-6, 16.0, P5, GND)
_part("U5", "3.1", "regulator", pins={"VIN": "VIN_PROT", "GND": GND, "VOUT": P5SFX}, value=OKI)
_ecap("C7", "3.1", 22e-6, 50.0, "VIN_PROT", GND)
_ecap("C8", "3.1", 220e-6, 16.0, P5SFX, GND)
_cap("C9", "3.1", 100e-9, 50.0, P5SFX, GND)
_part("LED1", "3.1", "led", pins={"A": "LED1_A", "K": GND}, value=("TEXT", ["GREEN"]), label="5V")
_res("R5", "3.1", 1e3, P5, "LED1_A")
_tp("TP3", "3.1", P5)
_tp("TP4", "3.1", P5SFX)
_tp("TP5", "3.1", P5MEGA)

# --- §4.1 UV path
_part("J2", "4.1", "barrel_jack", pins={"centre": "UV_IN", "sleeve": "PGND_UV", "switch": None},
      value=("TEXT", ["JACKC", "JACKL", "PJ063AH"]), label="UV 12V IN")          # part OPEN (§14.1)
_part("F2", "4.1", "fuse", pair=("UV_IN", "UV_IN_F"),
      value=("TEXT", ["0287075", "0287010", "ATOF"]))                            # 7.5 A or 10 A, bench choice
_part("XF2", "4.1", "fuse_holder", pair=("UV_IN", "UV_IN_F"), value=("TEXT", ["3557"]))
_part("D2", "4.1", "tvs_bidirectional", pair=("UV_IN_F", "PGND_UV"), value=SMBJ)
_cap("C11", "4.1", 1e-6, 50.0, "UV_IN_F", "PGND_UV")
_part("U9", "4.1", "ic", pins=_lm74502("UV_IN_F", "PGND_UV", "VCAP_UV", "GATE_UV", "OV_UV", "SRC_UV"), value=LM74502)
_cap("C12", "4.1", 0.47e-6, 25.0, "VCAP_UV", "UV_IN_F")
_res("R6", "4.1", 113e3, "UV_IN_F", "OV_UV")
_res("R7", "4.1", 10e3, "OV_UV", "PGND_UV")
_cap("C13", "4.1", 10e-9, 50.0, "OV_UV", "PGND_UV")
_part("Q3", "4.1", "nmos", pins={"D": "UV_IN_F", "S": "SRC_UV", "G": "GATE_UV"}, value=NTMFS)
_part("Q4", "4.1", "nmos", pins={"D": "UV_12V", "S": "SRC_UV", "G": "GATE_UV"}, value=NTMFS)
_part("D17", "4.1", "diode", pins={"A": "GATE_UV", "K": "DVDT_UV_D"}, value=D1N4148)
_res("R8", "4.1", 1e3, "DVDT_UV_D", "DVDT_UV")
_cap("C14", "4.1", 220e-9, 50.0, "DVDT_UV", "PGND_UV")
_res("R39", "4.1", 10e6, "DVDT_UV", "PGND_UV")
for _r in ("C15", "C16", "C17"):
    _ecap(_r, "4.1", 1000e-6, 35.0, "UV_12V", "PGND_UV")
_cap("C18", "4.1", 4.7e-6, 50.0, "UV_12V", "PGND_UV")
_part("J7", "4.1", "barrel_jack", pins={"centre": "UV_12V", "sleeve": "UV_SW", "switch": None},
      value=("TEXT", ["JACKL"]), label="UV OUT 12V")                             # JACK-L: rev 3.2, §17.1
_part("Q5", "4.1", "nmos", pins={"D": "UV_SW", "S": "PGND_UV", "G": "UV_GATE"}, value=NTMFS)
_res("R9", "4.1", 10.0, "UV_DRV_OUT", "UV_GATE")
_res("R10", "4.1", 10e3, "UV_GATE", "PGND_UV")
_part("D4", "4.1", "diode", pins={"A": "UV_SW", "K": "UV_12V"}, value=SB560)
_part("LED2", "4.1", "led", pins={"A": "LED2_A", "K": "PGND_UV"}, value=("TEXT", ["VIOLET", "BLUE", "PURPLE"]),
      label="UV PWR")
_res("R11", "4.1", 4.7e3, "UV_12V", "LED2_A")
_tp("TP6", "4.1", "UV_12V")
_tp("TP8", "4.1", "UV_GATE")
_tp("TP11", "4.1", "UV_SW")

# --- §4.4 switch and gate driver
_part("U7", "4.4", "ic", value=("TEXT", ["UCC27524"]), pins={
    "ENA": "V8_REG", "INA": "UV_DRV", "GND": GND, "INB": "FR_DRV", "OUTB": "FR_DRV_OUT",
    "VDD": "V8_REG", "OUTA": "UV_DRV_OUT", "ENB": "V8_REG"})
_cap("C24", "4.4", 1e-6, (25.0, 50.0), "V8_REG", GND)     # 25 V in §4.4, 50 V line in §15b (§17.1)
_cap("C25", "4.4", 100e-9, 50.0, "V8_REG", GND)
_res("R17", "4.4", 1e3, "UV_PWM", "UV_DRV")
_res("R18", "4.4", 10e3, "UV_DRV", GND)
_res("R19", "4.4", 1e3, "FRIDGE_PWM", "FR_DRV")
_res("R20", "4.4", 10e3, "FR_DRV", GND)
_part("NT1", "4.4", "net_tie", pair=("PGND_UV", GND))
_part("NT2", "4.4", "net_tie", pair=("PGND_FR", GND))

# --- §5.1 fridge path
_part("J3", "5.1", "barrel_jack", pins={"centre": "FR_IN", "sleeve": "PGND_FR", "switch": None},
      value=("TEXT", ["JACKC", "JACKL"]), label="FRIDGE 24V IN")                 # part OPEN (§14.1)
_part("F3", "5.1", "fuse", pair=("FR_IN", "FR_IN_F"), value=MFR185)
_part("D3", "5.1", "tvs_bidirectional", pair=("FR_IN_F", "PGND_FR"), value=SMBJ)
_cap("C19", "5.1", 1e-6, 50.0, "FR_IN_F", "PGND_FR")
_part("U10", "5.1", "ic", pins=_lm74502("FR_IN_F", "PGND_FR", "VCAP_FR", "GATE_FR", "OV_FR", "SRC_FR"), value=LM74502)
_cap("C20", "5.1", 0.47e-6, 25.0, "VCAP_FR", "FR_IN_F")
_res("R12", "5.1", 255e3, "FR_IN_F", "OV_FR")
_res("R13", "5.1", 10e3, "OV_FR", "PGND_FR")
_cap("C21", "5.1", 10e-9, 50.0, "OV_FR", "PGND_FR")
_part("Q6", "5.1", "nmos", pins={"D": "FR_IN_F", "S": "SRC_FR", "G": "GATE_FR"}, value=NTMFS)
_part("Q7", "5.1", "nmos", pins={"D": "FR_24V", "S": "SRC_FR", "G": "GATE_FR"}, value=NTMFS)
_part("D18", "5.1", "diode", pins={"A": "GATE_FR", "K": "DVDT_FR_D"}, value=D1N4148)
_res("R40", "5.1", 1e3, "DVDT_FR_D", "DVDT_FR")
_cap("C33", "5.1", 33e-9, 50.0, "DVDT_FR", "PGND_FR")
_res("R41", "5.1", 10e6, "DVDT_FR", "PGND_FR")
_ecap("C22", "5.1", 220e-6, 50.0, "FR_24V", "PGND_FR")
_cap("C23", "5.1", 1e-6, 50.0, "FR_24V", "PGND_FR")
_part("F4", "5.1", "fuse", pair=("FR_24V", "FR_OUT_P"), value=MFR185)
_part("J12", "5.1", "barrel_jack", pins={"centre": "FR_OUT_P", "sleeve": "FR_SW", "switch": None},
      value=("TEXT", ["PJ031DH"]), label="FRIDGE OUT 24V")                       # PJ-031DH: rev 3.2, §17.1
_part("Q8", "5.1", "nmos", pins={"D": "FR_SW", "S": "PGND_FR", "G": "FR_GATE"}, value=NTMFS)
_res("R14", "5.1", 10.0, "FR_DRV_OUT", "FR_GATE")
_res("R15", "5.1", 10e3, "FR_GATE", "PGND_FR")
_part("D8", "5.1", "diode", pins={"A": "FR_SW", "K": "FR_24V"}, value=SB560)
_part("LED3", "5.1", "led", pins={"A": "LED3_A", "K": "PGND_FR"}, value=("TEXT", ["WHITE", "YELLOW"]),
      label="FRIDGE PWR")
_res("R16", "5.1", 10e3, "FR_24V", "LED3_A")
_tp("TP7", "5.1", "FR_24V")
_tp("TP9", "5.1", "FR_GATE")

# --- §7.2 sound board header pins
_SFX = {"VIN": P5SFX, "GND_1": GND, "BUS": None, "PB": None, "TX": "SFX_TX_3V3", "RX": "SFX_RX",
        "UG": "SFX_UG_3V3", "VOL+": "SFX_VOLUP_3V3", "VOL-": "SFX_VOLDN_3V3", "CS": None, "GND_2": GND,
        "R": None, "L": None, "GND_3": GND,
        "RST": "SFX_RST_3V3", "T0": "SFX_T0_3V3", "T1": "SFX_T1_3V3", "T2": "SFX_T2_3V3",
        "ACT": "SFX_ACT_3V3", "GND_4": GND}
for _n in range(3, 11):
    _SFX["T%d" % _n] = None
_part("U2", "7.2", "module", pins=_SFX, value=("TEXT", ["2217", "AUDIOFX"]))
_part("JP1", "7.2", "jumper2", pair=("SFX_UG_3V3", GND))

# --- §7.3 "pull low only" diodes, anode on the sound board side
for _ref, _line in (("D9", "RST"), ("D10", "UG"), ("D11", "VOLUP"), ("D12", "VOLDN"),
                    ("D13", "T0"), ("D14", "T1"), ("D15", "T2")):
    _part(_ref, "7.3", "diode", pins={"A": "SFX_%s_3V3" % _line, "K": "SFX_%s" % _line}, value=D1N4148)

# --- §7.4 TX and ACT through U6
_part("U6", "7.4", "ic", value=AHCT, pins=_ahct(P5MEGA, "SFX_TX_3V3", "SFX_TX_B", "SFX_ACT_3V3", "SFX_ACT_B",
                                                GND, None, GND, None))
_cap("C27", "7.4", 100e-9, 50.0, P5MEGA, GND)
_res("R27", "7.4", 470e3, "SFX_TX_3V3", GND)
_res("R28", "7.4", 470e3, "SFX_ACT_3V3", GND)
_res("R29", "7.4", 1e3, "SFX_TX_B", "SFX_TX")
_res("R30", "7.4", 1e3, "SFX_ACT_B", "SFX_ACT")

# --- §7.5 speaker
_part("J10", "7.5", "connector", pins={"1": "SPK_P", "2": "SPK_N"}, label="FROM AMP")
_part("J11", "7.5", "connector", pins={"1": "SPK_P", "2": "SPK_N"}, label="SPEAKER")

# --- §8 buttons
_part("J4", "8", "connector", pins={"1": P5, "2": "LIGHT_DATA", "3": GND, "4": "BTN_EXT"}, label="BUTTON")
_res("R31", "8", 10e3, "BTN_EXT", P5MEGA)
_res("R32", "8", 4.7e3, "BTN_EXT", "BTN_IN")
_cap("C28", "8", 100e-9, 50.0, "BTN_IN", GND)
_part("D5", "8", "diode", pins={"A": "BTN_IN", "K": P5MEGA}, value=BAT85)
_part("J8", "8", "connector", pins={"1": "STAFF_EXT", "2": GND}, label="STAFF BTN")
_part("SW1", "8", "tactile_switch", pair=("STAFF_EXT", GND))
_res("R33", "8", 10e3, "STAFF_EXT", P5MEGA)
_res("R34", "8", 4.7e3, "STAFF_EXT", "STAFF_BTN")
_cap("C29", "8", 100e-9, 50.0, "STAFF_BTN", GND)
_part("D6", "8", "diode", pins={"A": "STAFF_BTN", "K": P5MEGA}, value=BAT85)
_part("SW3", "8", "tactile_switch", pair=("VOL_UP", GND), label="VOL+")
_res("R35", "8", 10e3, "VOL_UP", P5MEGA)
_cap("C30", "8", 100e-9, 50.0, "VOL_UP", GND)
_part("SW4", "8", "tactile_switch", pair=("VOL_DN", GND), label="VOL-")
_res("R36", "8", 10e3, "VOL_DN", P5MEGA)
_cap("C31", "8", 100e-9, 50.0, "VOL_DN", GND)
_part("SW2", "8", "dip_switch", positions=dict(("%d" % _n, ("DIP%d" % _n, GND)) for _n in range(1, 5)))

# --- §8.1 rings and the button light
_part("U4", "8.1", "ic", value=AHCT, pins=_ahct(P5, "RING1_DATA", "RING1_BUF", "RING2_DATA", "RING2_BUF",
                                               "RING3_DATA", "RING3_BUF", GND, None))
_cap("C26", "8.1", 100e-9, 50.0, P5, GND)
_res("R21", "8.1", 10e3, "RING1_DATA", GND)
_res("R22", "8.1", 10e3, "RING2_DATA", GND)
_res("R23", "8.1", 10e3, "RING3_DATA", GND)
_res("R24", "8.1", 330.0, "RING1_BUF", "RING1_OUT")
_res("R25", "8.1", 330.0, "RING2_BUF", "RING2_OUT")
_res("R26", "8.1", 330.0, "RING3_BUF", "LIGHT_DATA")
_part("J5", "8.1", "connector", pins={"1": P5, "2": "RING1_OUT", "3": GND}, label="RING 1 OUTSIDE")
_part("J6", "8.1", "connector", pins={"1": P5, "2": "RING2_OUT", "3": GND}, label="RING 2 INSIDE")


# --- §9.1 the shield's male headers into the Mega
def _hdr(ref, keys, nets):
    unknown = set(nets) - set(keys)
    if unknown:
        raise ValueError("%s: %s not in its key list" % (ref, sorted(unknown)))
    _part(ref, "9.1", "mega_header", pins=collections.OrderedDict((k, nets.get(k)) for k in keys))


_hdr("J13", ["SCL", "SDA", "AREF", "GND", "D13", "D12", "D11", "D10", "D9", "D8"], {"GND": GND})
_hdr("J14", ["D7", "D6", "D5", "D4", "D3", "D2", "D1", "D0"],
     {"D7": "FRIDGE_PWM", "D6": "UV_PWM", "D3": "STAFF_BTN", "D2": "BTN_IN"})
_hdr("J15", ["D%d" % _n for _n in range(14, 22)],
     {"D16": "SPARE_D16", "D17": "SPARE_D17", "D18": "SFX_RX", "D19": "SFX_TX",
      "D20": "SPARE_D20", "D21": "SPARE_D21"})
_hdr("J16", ["NC", "IOREF", "RESET", "3V3", "5V", "GND_6", "GND_7", "VIN"],
     {"5V": P5MEGA, "GND_6": GND, "GND_7": GND, "VIN": "VIN_MEGA"})
_hdr("J17", ["A%d" % _n for _n in range(0, 8)], {"A0": "SFX_ACT", "A1": "VIN_SENSE", "A2": "SPARE_A2"})
_hdr("J18", ["A%d" % _n for _n in range(8, 16)], {})
_J19 = {"5V_1": P5MEGA, "5V_2": P5MEGA, "D22": "RING1_DATA", "D23": "RING2_DATA", "D24": "RING3_DATA",
        "D25": "VOL_UP", "D26": "VOL_DN", "D27": "SFX_RST", "D28": "SFX_UG", "D29": "SFX_VOLUP",
        "D30": "SFX_VOLDN", "D31": "SFX_T0", "D32": "SFX_T1", "D33": "SFX_T2",
        "D35": "DIP1", "D36": "DIP2", "D37": "DIP3", "D38": "DIP4",
        "D44": "SPARE_D44", "D45": "SPARE_D45", "GND_35": GND, "GND_36": GND}
_hdr("J19", ["5V_1", "5V_2"] + ["D%d" % _n for _n in range(22, 54)] + ["GND_35", "GND_36"], _J19)
_res("R3", "9.1", 100e3, "VIN_PROT", "VIN_SENSE")
_res("R4", "9.1", 22e3, "VIN_SENSE", GND)
_cap("C10", "9.1", 100e-9, 50.0, "VIN_SENSE", GND)

# --- §9.2 J9 spare header (not fitted)
_part("J9", "9.2", "connector", fitted=False, pins={
    "1": P5MEGA, "2": GND, "3": "SPARE_D20", "4": "SPARE_D21", "5": "SPARE_D16", "6": "SPARE_D17",
    "7": "SPARE_D44", "8": "SPARE_D45", "9": "SPARE_A2", "10": GND})

# --- §9.3 test points not given above, holes
_tp("TP10", "9.3", GND)
for _n in range(1, 13):
    _part("H%d" % _n, "9.3", "hole", pins={})

BOARD_WORDS = ("MAGICMILLIPOD", "B6")      # decisions.md title: "MagicMillipod carrier board, revision B.6"
TWO_TERMINAL_KINDS = ("resistor", "capacitor", "fuse", "fuse_holder", "tvs_bidirectional", "net_tie",
                      "jumper2", "tactile_switch")

# My own count of pins per net, made separately while reading decisions.md.
PIN_COUNT = {
    "VIN_SETUP": 2, "VIN_SETUP_F": 8, "VCAP_S": 2, "GATE_S": 4, "OV_S": 4, "SRC_S": 3, "VIN_PROT": 10,
    "DVDT_S_D": 2, "DVDT_S": 3, "V8_REG": 9, "VIN_MEGA": 3, P5: 9, P5SFX: 5, P5MEGA: 13, "LED1_A": 2,
    "UV_IN": 3, "UV_IN_F": 9, "VCAP_UV": 2, "GATE_UV": 4, "OV_UV": 4, "SRC_UV": 3, "DVDT_UV_D": 2,
    "DVDT_UV": 3, "UV_12V": 9, "UV_SW": 4, "UV_GATE": 4, "UV_DRV_OUT": 2, "LED2_A": 2, "PGND_UV": 16,
    "UV_DRV": 3, "UV_PWM": 2, "FR_DRV": 3, "FRIDGE_PWM": 2, "FR_DRV_OUT": 2,
    "FR_IN": 2, "FR_IN_F": 8, "VCAP_FR": 2, "GATE_FR": 4, "OV_FR": 4, "SRC_FR": 3, "DVDT_FR_D": 2,
    "DVDT_FR": 3, "FR_24V": 7, "FR_OUT_P": 2, "FR_SW": 3, "FR_GATE": 4, "LED3_A": 2, "PGND_FR": 14,
    "SFX_TX_3V3": 3, "SFX_RX": 2, "SFX_UG_3V3": 3, "SFX_VOLUP_3V3": 2, "SFX_VOLDN_3V3": 2,
    "SFX_RST_3V3": 2, "SFX_T0_3V3": 2, "SFX_T1_3V3": 2, "SFX_T2_3V3": 2, "SFX_ACT_3V3": 3,
    "SFX_RST": 2, "SFX_UG": 2, "SFX_VOLUP": 2, "SFX_VOLDN": 2, "SFX_T0": 2, "SFX_T1": 2, "SFX_T2": 2,
    "SFX_TX_B": 2, "SFX_TX": 2, "SFX_ACT_B": 2, "SFX_ACT": 2, "SPK_P": 2, "SPK_N": 2,
    "BTN_EXT": 3, "BTN_IN": 4, "STAFF_EXT": 4, "STAFF_BTN": 4, "VOL_UP": 4, "VOL_DN": 4,
    "DIP1": 2, "DIP2": 2, "DIP3": 2, "DIP4": 2, "LIGHT_DATA": 2,
    "RING1_DATA": 3, "RING2_DATA": 3, "RING3_DATA": 3, "RING1_BUF": 2, "RING2_BUF": 2, "RING3_BUF": 2,
    "RING1_OUT": 2, "RING2_OUT": 2, "VIN_SENSE": 4,
    "SPARE_D16": 2, "SPARE_D17": 2, "SPARE_D20": 2, "SPARE_D21": 2, "SPARE_D44": 2, "SPARE_D45": 2,
    "SPARE_A2": 2,
    GND: 79,
}

# How many of each kind decisions.md lists (my own count, compared with the tables).
KIND_COUNT = {"resistor": 42, "capacitor": 25, "capacitor_polarised": 10, "diode": 15, "tvs_bidirectional": 3,
              "led": 3, "nmos": 8, "ic": 7, "regulator": 2, "module": 1, "barrel_jack": 5, "connector": 7,
              "mega_header": 7, "fuse": 4, "fuse_holder": 1, "net_tie": 2, "jumper2": 1, "testpoint": 11,
              "tactile_switch": 3, "dip_switch": 1, "hole": 12}

# PINS.md, transcribed separately from decisions.md §9.1 (used by layer B and self-checked against §9.1).
PINS_MD = {
    "D0": None, "D1": None, "D2": "BTN_IN", "D3": "STAFF_BTN", "D6": "UV_PWM", "D7": "FRIDGE_PWM", "D13": None,
    "D18": "SFX_RX", "D19": "SFX_TX", "D22": "RING1_DATA", "D23": "RING2_DATA", "D24": "RING3_DATA",
    "D25": "VOL_UP", "D26": "VOL_DN", "D27": "SFX_RST", "D28": "SFX_UG", "D29": "SFX_VOLUP",
    "D30": "SFX_VOLDN", "D31": "SFX_T0", "D32": "SFX_T1", "D33": "SFX_T2",
    "D35": "DIP1", "D36": "DIP2", "D37": "DIP3", "D38": "DIP4", "A0": "SFX_ACT", "A1": "VIN_SENSE",
    "VIN": "VIN_MEGA", "5V": P5MEGA, "3V3": None, "GND": GND, "IOREF": None, "RESET": None, "AREF": None,
    "NC": None,
}
PINS_MD_SPARES = ("D16", "D17", "D20", "D21", "D44", "D45", "A2")    # "SPARE_*", to the spare header J9
# PINS.md: "all other pins | NC". The pull-low sound board lines, by PINS.md:
SFX_PULL_LOW = (("RST", "D27"), ("UG", "D28"), ("VOL+", "D29"), ("VOL-", "D30"),
                ("T0", "D31"), ("T1", "D32"), ("T2", "D33"))
SFX_BUFFERED = (("TX", "D19"), ("ACT", "A0"))
RING_PINS = (("D22", "J5", "2"), ("D23", "J6", "2"), ("D24", "J4", "2"))


def pins_md_net(name):
    """What PINS.md puts on a Mega pin: a net name, 'SPARE_*' or None."""
    if name in PINS_MD:
        return PINS_MD[name]
    if name in PINS_MD_SPARES:
        return "SPARE_*"
    return None


def expected_pins(e):
    """key -> net for one EXPECT entry, with pair and DIP positions spelled out."""
    pins = dict(e["pins"] or {})
    if e["pair"]:
        pins["1"], pins["2"] = e["pair"]
    for n, (a, z) in (e["positions"] or {}).items():
        pins[n + "A"], pins[n + "B"] = a, z
    return pins


def expected_refs_per_net():
    nets = collections.defaultdict(collections.Counter)
    for ref, e in EXPECT.items():
        for _pin, n in expected_pins(e).items():
            if n:
                nets[n][ref] += 1
    return nets


DOC_NETS = set(expected_refs_per_net())


# =============================================================================
# A board built from the tables above (for the S checks and mutants.py --synthetic)
# =============================================================================

def _fmt_ohms(x):
    for scale, suffix in ((1e6, "M"), (1e3, "k")):
        if x >= scale:
            return "%g%s" % (x / scale, suffix)
    return "%g ohm" % x


def _fmt_farads(x):
    for scale, suffix in ((1e-6, "uF"), (1e-9, "nF")):
        if x >= scale * 0.999:
            return "%g%s" % (x / scale, suffix)
    return "%gpF" % (x / 1e-12)


def synthetic_netlist():
    """The netlist exactly as the tables above describe it."""
    parts = {}
    for ref, e in EXPECT.items():
        v = e["value"]
        if v is None:
            text = ""
        elif v[0] == "R":
            text = _fmt_ohms(v[1])
        elif v[0] == "C":
            volts = v[2][0] if isinstance(v[2], tuple) else v[2]
            text = _fmt_farads(v[1]) + (" %gV" % volts if volts else "")
        else:
            text = v[1][0]
        if e["kind"] == "jumper2":
            text = "2-pad solder jumper, open by default"
        parts[ref] = dict(kind=e["kind"], value=text, fitted=e["fitted"], label=e["label"],
                          pins=expected_pins(e))
    return {"board": "MagicMillipod carrier board, revision B.6", "parts": parts}


# =============================================================================
# S: self-checks of this file. They never read the netlist.
# =============================================================================

class S_SelfCheck(unittest.TestCase):

    def test_s01_resistance_reader(self):
        good = {"10k": 10e3, "10K": 10e3, "10 kΩ": 10e3, "10.0k 1 % 100 ppm 0805": 10e3, "4k7": 4700.0,
                "4.7k 0.25 W": 4700.0, "113k": 113e3, "255k": 255e3, "470k": 470e3, "22k 1 %": 22e3,
                "1k": 1e3, "330 Ω": 330.0, "330R": 330.0, "330": 330.0, "10 Ω 0.25 W": 10.0, "10 ohm": 10.0,
                "10M": 10e6, "100k 1 %": 100e3}
        for text, ohms in good.items():
            self.assertTrue(close(parse_resistance(text), ohms), "%r -> %r" % (text, parse_resistance(text)))
        for text in ("", "abc", "100nF", "R", None):
            self.assertIsNone(parse_resistance(text), repr(text))

    def test_s02_capacitance_and_voltage_reader(self):
        good = {"1 µF 50 V X7R 1206": 1e-6, "0.47 µF 25 V X7R 0805": 0.47e-6, "10 nF 50 V": 10e-9,
                "100 µF 35 V electrolytic": 100e-6, "1000uF 35V": 1000e-6, "4.7 µF 50 V X7R 1210": 4.7e-6,
                "22 nF": 22e-9, "220 nF 50 V X7R": 220e-9, "220uF 16V": 220e-6, "100nF": 100e-9}
        for text, farads in good.items():
            self.assertTrue(close(parse_capacitance(text), farads), "%r -> %r" % (text, parse_capacitance(text)))
        volts = {"1 µF 50 V X7R 1206": 50.0, "0.47 µF 25 V": 25.0, "1000uF 35V": 35.0,
                 "Panasonic EEU-FR1V102 1000uF 35V": 35.0}
        for text, v in volts.items():
            self.assertEqual(parse_voltage(text), v, text)
        for text in ("3V3", "100 nF", "OKI-78SR-5/1.5-W36-C"):
            self.assertIsNone(parse_voltage(text), text)
        self.assertEqual(label_key("VOL−"), label_key("VOL -"))
        self.assertNotEqual(label_key("VOL+"), label_key("VOL-"))
        self.assertEqual(jumper_state({"value": "2-pad solder jumper, OPEN by default"}), "open")
        self.assertEqual(jumper_state({"value": "solder jumper", "default": "closed"}), "closed")
        self.assertIsNone(jumper_state({"value": "solder jumper"}))

    def test_s03_tables_agree_with_a_separate_pin_count(self):
        counted = dict((n, sum(c.values())) for n, c in expected_refs_per_net().items())
        self.assertEqual(counted, PIN_COUNT)

    def test_s04_tables_cover_every_section_and_part(self):
        self.assertEqual(sorted(set(e["section"] for e in EXPECT.values())),
                         ["2.1", "3.1", "4.1", "4.4", "5.1", "7.2", "7.3", "7.4", "7.5", "8", "8.1",
                          "9.1", "9.2", "9.3"])
        kinds = collections.Counter(e["kind"] for e in EXPECT.values())
        self.assertEqual(dict(kinds), KIND_COUNT)
        self.assertEqual(len(EXPECT), 170)
        for prefix, top in (("R", 42), ("C", 35), ("D", 18), ("Q", 8), ("TP", 11), ("H", 12), ("LED", 3)):
            refs = sorted(int(r[len(prefix):]) for r in EXPECT if re.match(r"^%s\d+$" % prefix, r))
            self.assertEqual(refs, list(range(1, top + 1)), prefix)
        self.assertEqual(sorted(int(r[1:]) for r in EXPECT if re.match(r"^U\d+$", r)), list(range(2, 12)))
        self.assertEqual(sorted(int(r[1:]) for r in EXPECT if re.match(r"^J\d+$", r)), list(range(1, 20)))

    def test_s05_mega_map_two_transcriptions_agree(self):
        """decisions.md §9.1 (layer A) and PINS.md (layer B) give the same net on every Mega pin."""
        seen = collections.Counter()
        for ref in ("J13", "J14", "J15", "J16", "J17", "J18", "J19"):
            for key, net in EXPECT[ref]["pins"].items():
                name = mega_name(key)
                seen[name] += 1
                want = pins_md_net(name)
                with self.subTest(pin=key):
                    if want == "SPARE_*":
                        self.assertTrue(net and net.startswith("SPARE_"), "%s: %r" % (key, net))
                    else:
                        self.assertEqual(net, want, "%s.%s" % (ref, key))
        for name in list(PINS_MD) + list(PINS_MD_SPARES):
            self.assertGreaterEqual(seen[name], 1, "PINS.md pin %s is on no header" % name)
        self.assertEqual(seen["5V"], 3)
        self.assertEqual(seen["GND"], 5)
        self.assertEqual(len([n for n in seen if re.match(r"^D\d+$", n)]), 54)
        self.assertEqual(len([n for n in seen if re.match(r"^A\d+$", n)]), 16)

    def test_s06_window_arithmetic_reproduces_decisions_md(self):
        w = ov_window(113e3, 10e3)       # §2.2 / §4.2: 13.98 / 16.82 / 12.75 V
        self.assertAlmostEqual(w["trip_min"], 13.98, places=2)
        self.assertAlmostEqual(w["trip_max"], 16.82, places=2)
        self.assertAlmostEqual(w["release_min"], 12.75, places=2)
        w = ov_window(255e3, 10e3)       # §5.2: 30.08 / 36.28 / 27.45 V
        self.assertAlmostEqual(w["trip_min"], 30.08, places=2)
        self.assertAlmostEqual(w["trip_max"], 36.28, places=2)
        self.assertAlmostEqual(w["release_min"], 27.45, places=2)
        self.assertLess(ov_window(100e3, 10e3)["trip_min"], S9_CLAMP)     # §2.2: why 113k and not 100k
        self.assertLess(ov_window(243e3, 10e3)["release_min"], S24_MAX)    # §5.2: why 255k and not 243k
        # §2.1 / §4.2 / §5.1 inrush at the highest I_GATE: 0.75 A, 1.05 A, 0.52 A
        self.assertAlmostEqual(I_GATE_MAX * (145e-6 + 23.1e-6 + MEGA_VIN_CAP) / 22e-9, 0.753, places=2)
        self.assertAlmostEqual(I_GATE_MAX * 3004.7e-6 / 220e-9, 1.052, places=2)
        self.assertAlmostEqual(I_GATE_MAX * 221e-6 / 33e-9, 0.516, places=2)

    def test_s07_synthetic_board_passes_every_A_and_B_check(self):
        """The tables, turned into a netlist, must pass every check: proves layer B agrees with
        decisions.md and that no check is broken."""
        saved = _override
        set_netlist(synthetic_netlist())
        try:
            failures = run_layers(sys.modules[__name__])
        finally:
            set_netlist(saved)
        self.assertEqual(failures, [], "\n".join(failures))

    def test_s08_layer_B_is_not_vacuous_on_the_synthetic_board(self):
        """The graph is full and the searches reach what they should (positive controls)."""
        b = Board(synthetic_netlist())
        els = elements(b)
        counts = collections.Counter(e.type for e in els)
        self.assertEqual(counts["R"], 42)
        self.assertEqual(counts["CAP"], 25)
        self.assertEqual(counts["ECAP"], 10)
        self.assertEqual(counts["BODY"], 8)
        self.assertEqual(counts["DIODE"], 18)
        self.assertEqual(counts["REG"], 3)
        self.assertEqual(counts["TIE"], 2)
        self.assertEqual(counts["SWITCH"], 7)
        for name, jack in INPUT_JACKS:
            g = guard(b, jack)
            self.assertTrue(g.out)
        p = powered(b)
        for net in (P5, P5SFX, "V8_REG", "VIN_MEGA", "UV_12V", "FR_24V", "FR_OUT_P"):
            self.assertIn(net, p)


def run_layers(module):
    """Run every A and B check of this module on the current netlist; return failure lines."""
    loader = unittest.defaultTestLoader
    suite = unittest.TestSuite()
    for name in sorted(dir(module)):
        obj = getattr(module, name)
        if isinstance(obj, type) and issubclass(obj, unittest.TestCase) and name[:1] in "AB" and name[1:2].isdigit():
            suite.addTests(loader.loadTestsFromTestCase(obj))
    result = unittest.TestResult()
    suite.run(result)
    return ["%s: %s" % (t.id().split(".")[-1], tr.strip().splitlines()[-1][:300])
            for t, tr in result.failures + result.errors]


# =============================================================================
# Base class
# =============================================================================

class WiringCase(unittest.TestCase):
    maxDiff = None

    @property
    def b(self):
        return board()

    def ohms(self, ref):
        r = parse_resistance(self.b.value(ref))
        if r is None:
            self.fail("%s: cannot read a resistance from value %r" % (ref, self.b.value(ref)))
        return r

    def farads(self, ref):
        c = parse_capacitance(self.b.value(ref))
        if c is None:
            self.fail("%s: cannot read a capacitance from value %r" % (ref, self.b.value(ref)))
        return c

    def rating(self, ref):
        v = parse_voltage(self.b.value(ref))
        if v is None:
            self.fail("%s: its value %r states no voltage rating" % (ref, self.b.value(ref)))
        return v

    def no_path(self, seen, target, text):
        if target in seen:
            self.fail("%s: %s" % (text, route(seen, target)))


# =============================================================================
# LAYER A: table checks
# =============================================================================

class A1_FileAndParts(WiringCase):

    def test_a01_top_level_shape_and_board_name(self):
        data = raw_netlist()
        self.assertIsInstance(data.get("board"), str, '"board" must be text')
        for word in BOARD_WORDS:
            self.assertIn(word, squash(data["board"]),
                          'board %r should name the MagicMillipod carrier, revision B.6' % data["board"])
        self.assertIsInstance(data.get("parts"), dict, '"parts" must be an object')

    def test_a02_every_part_has_kind_value_fitted_pins(self):
        for ref, p in sorted(self.b.parts.items()):
            with self.subTest(part=ref):
                self.assertIsInstance(p, dict)
                self.assertIsInstance(p.get("kind"), str, "kind must be text")
                self.assertTrue(p.get("value") is None or isinstance(p.get("value"), str), "value must be text")
                self.assertIsInstance(p.get("fitted"), bool, "fitted must be true or false")
                pins = p.get("pins")
                self.assertTrue(isinstance(pins, dict) or (pins is None and p.get("kind") == "hole"),
                                "pins must be an object")
                for pin, n in (pins or {}).items():
                    self.assertTrue(n is None or (isinstance(n, str) and n.strip() == n and n),
                                    "pin %s: net must be a non-empty name or null, got %r" % (pin, n))

    def test_a03_no_part_missing(self):
        self.assertEqual([r for r in EXPECT if not self.b.has(r)], [],
                         "parts in decisions.md but not in the netlist")

    def test_a04_no_unexpected_part(self):
        self.assertEqual(sorted(r for r in self.b.parts if r not in EXPECT), [],
                         "parts in the netlist that decisions.md does not list")

    def test_a05_kinds(self):
        for ref, e in EXPECT.items():
            if self.b.has(ref):
                with self.subTest(part=ref):
                    self.assertEqual(self.b.kind(ref), e["kind"])

    def test_a06_fitted_flags(self):
        for ref, e in EXPECT.items():
            if not self.b.has(ref) or e["kind"] in ("hole", "jumper2", "net_tie", "testpoint"):
                continue
            with self.subTest(part=ref):
                self.assertIs(self.b.part(ref).get("fitted"), e["fitted"],
                              "J9 (spare header) is 'not fitted' (§9.2); every other part is fitted")

    def test_a07_resistor_values(self):
        for ref, e in EXPECT.items():
            if e["kind"] == "resistor" and self.b.has(ref):
                with self.subTest(part=ref):
                    got = parse_resistance(self.b.value(ref))
                    self.assertIsNotNone(got, "cannot read a resistance from %r" % self.b.value(ref))
                    self.assertTrue(close(got, e["value"][1]),
                                    "%s is %r, decisions.md §%s says %g ohm" % (ref, self.b.value(ref),
                                                                              e["section"], e["value"][1]))

    def test_a08_capacitor_values_and_ratings(self):
        for ref, e in EXPECT.items():
            if not (e["value"] and e["value"][0] == "C" and self.b.has(ref)):
                continue
            with self.subTest(part=ref):
                text = self.b.value(ref)
                got = parse_capacitance(text)
                self.assertIsNotNone(got, "cannot read a capacitance from %r" % text)
                self.assertTrue(close(got, e["value"][1]),
                                "%s is %r, decisions.md §%s says %g uF" % (ref, text, e["section"], e["value"][1] * 1e6))
                allowed = e["value"][2] if isinstance(e["value"][2], tuple) else (e["value"][2],)
                self.assertIn(parse_voltage(text), allowed,
                              "%s value %r must state the %s V rating of decisions.md §%s"
                              % (ref, text, " or ".join("%g" % v for v in allowed), e["section"]))

    def test_a09_part_numbers(self):
        for ref, e in EXPECT.items():
            if not (e["value"] and e["value"][0] == "TEXT" and self.b.has(ref)):
                continue
            with self.subTest(part=ref):
                text = squash(self.b.value(ref))
                self.assertTrue(any(w in text for w in e["value"][1]),
                                "%s value %r should name %s (decisions.md §%s)"
                                % (ref, self.b.value(ref), " or ".join(e["value"][1]), e["section"]))

    def _labels(self, kinds):
        for ref, e in EXPECT.items():
            if e["label"] and e["kind"] in kinds and self.b.has(ref):
                with self.subTest(part=ref):
                    self.assertEqual(label_key(self.b.label(ref)), label_key(e["label"]),
                                     "%s label %r (value %r); decisions.md §%s says %r"
                                     % (ref, self.b.label(ref), self.b.value(ref), e["section"], e["label"]))

    def test_a10_labels_of_jacks_and_connectors(self):
        """§2.1, §4.1, §5.1: 'Label "SETUP 9V"' and so on; §7.5, §8, §8.1: the quoted names
        of the terminal blocks ("BUTTON", "FROM AMP", ...)."""
        self._labels(("barrel_jack", "connector"))

    def test_a25_labels_of_leds_and_switches(self):
        """§3.1 LED1 "5V", §4.1 LED2 "UV PWR", §5.1 LED3 "FRIDGE PWR", §8 SW3 "VOL+" and SW4
        "VOL−": written in decisions.md the same way as the connectors' quoted names."""
        self._labels(("led", "tactile_switch"))

    def test_a11_pin_keys_as_pinkeys_md_spells_them(self):
        for ref, e in EXPECT.items():
            if not self.b.has(ref):
                continue
            with self.subTest(part=ref):
                self.assertEqual(sorted(map(str, self.b.pins(ref))), sorted(expected_pins(e)))

    def test_a12_jp1_is_not_closed_by_default(self):
        # §7.2: JP1 "OPEN by default". The schema has no field for it, so this only
        # refuses a JP1 that says it is closed (in a "default" field or its value).
        self.assertNotEqual(jumper_state(self.b.part("JP1")), "closed",
                            "JP1 (SFX_UG_3V3 to GND) is OPEN by default (§7.2)")

    def test_a13_holes_have_no_pins(self):
        for n in range(1, 13):
            with self.subTest(part="H%d" % n):
                self.assertEqual(self.b.pins("H%d" % n), {})


class A2_PinTables(WiringCase):

    def _sections(self, *sections):
        for ref, e in EXPECT.items():
            if e["section"] not in sections or not self.b.has(ref):
                continue
            if e["pair"]:
                with self.subTest(part=ref):
                    got = {self.b.net(ref, "1"), self.b.net(ref, "2")}
                    self.assertEqual(got, set(e["pair"]), "%s should join %s and %s (§%s)"
                                     % (ref, e["pair"][0], e["pair"][1], e["section"]))
            for n, (a, z) in sorted((e["positions"] or {}).items()):
                with self.subTest(part=ref, position=n):
                    got = {self.b.net(ref, n + "A"), self.b.net(ref, n + "B")}
                    self.assertEqual(got, {a, z}, "%s position %s should join %s and %s" % (ref, n, a, z))
            for pin, want in sorted((e["pins"] or {}).items()):
                with self.subTest(part=ref, pin=pin):
                    self.assertEqual(self.b.net(ref, pin), want, "%s pin %s should be %s (§%s)"
                                     % (ref, pin, want or "not connected (null)", e["section"]))

    def test_a14_section_2_1_setup_input(self):
        self._sections("2.1")

    def test_a15_section_3_1_five_volt_rails(self):
        self._sections("3.1")

    def test_a16_section_4_1_uv_path(self):
        self._sections("4.1")

    def test_a17_section_4_4_gate_driver_and_net_ties(self):
        self._sections("4.4")

    def test_a18_section_5_1_fridge_path(self):
        self._sections("5.1")

    def test_a19_section_7_sound_board_and_speaker(self):
        self._sections("7.2", "7.3", "7.4", "7.5")

    def test_a20_section_8_buttons_rings(self):
        self._sections("8", "8.1")

    def test_a21_section_9_mega_headers_spare_test_points(self):
        self._sections("9.1", "9.2", "9.3")

    def test_a22_net_names_are_the_documented_ones(self):
        got = set(self.b.nets())
        self.assertEqual(sorted(got - DOC_NETS), [], "net names that decisions.md does not use")
        self.assertEqual(sorted(DOC_NETS - got), [], "nets in decisions.md that nothing is connected to")

    def test_a23_every_net_has_exactly_the_documented_parts(self):
        want = expected_refs_per_net()
        got = collections.defaultdict(collections.Counter)
        for net, members in self.b.nets().items():
            for ref, _pin in members:
                got[net][ref] += 1
        for net in sorted(set(want) | set(got)):
            with self.subTest(net=net):
                missing = sorted((want[net] - got[net]).elements())
                extra = sorted((got[net] - want[net]).elements())
                self.assertEqual((missing, extra), ([], []),
                                 "net %s: missing %s, should not be there %s" % (net, missing, extra))

    def test_a24_pin_1_is_the_first_named_net(self):
        """PINKEYS.md: on a two-terminal part, "X to Y" gives 1 = X and 2 = Y; DIP nA is the
        first-named net; the fuse holder's clip 1 takes F2's blade 1."""
        for ref, e in EXPECT.items():
            if not self.b.has(ref):
                continue
            if e["pair"]:
                with self.subTest(part=ref):
                    self.assertEqual((self.b.net(ref, "1"), self.b.net(ref, "2")), tuple(e["pair"]))
            for n, (a, z) in sorted((e["positions"] or {}).items()):
                with self.subTest(part=ref, position=n):
                    self.assertEqual((self.b.net(ref, n + "A"), self.b.net(ref, n + "B")), (a, z))
        with self.subTest(part="XF2"):
            self.assertEqual((self.b.net("XF2", "1"), self.b.net("XF2", "2")),
                             (self.b.net("F2", "1"), self.b.net("F2", "2")),
                             "XF2 holds F2 (§4.1): each clip on the net of the blade it takes")


# =============================================================================
# LAYER B: reasoning checks
# =============================================================================

class B1_InputGuards(WiringCase):
    """§1 row 3, §2.1, §4.1, §5.1: on each input, a fuse, then a TVS, then an LM74502
    with two back-to-back N-MOSFETs (common source, LM74502 Figure 9-1)."""

    def test_b01_fuse_in_series_from_the_jack_centre(self):
        """§2.1 F1, §4.1 F2 (in holder XF2), §5.1 F3: the jack centre goes to one fuse and
        nothing else, so every current from the plug passes the fuse."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                self.assertNotIn(fused, returns(b), "%s: the fused line %s is a return" % (fuse, fused))
                for h in b.of_kind("fuse_holder"):
                    clips = set(ends(b, h))
                    if clips & {centre, fused}:
                        self.assertEqual(clips, {centre, fused},
                                         "%s holds %s (§4.1): its clips must be on %s and %s, they are on %s"
                                         % (h, fuse, centre, fused, sorted(clips, key=str)))

    def test_b02_tvs_from_the_fused_line_to_the_return(self):
        """§2.1 D1, §4.1 D2, §5.1 D3: one TVS from the FUSED line to the input's own return,
        none ahead of the fuse."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                tvs = [r for r in b.of_kind("tvs_bidirectional") if fused in ends(b, r)]
                self.assertEqual(len(tvs), 1, "%s fused line %s: expected one TVS, found %s" % (name, fused, tvs))
                self.assertEqual(set(ends(b, tvs[0])), {fused, ret},
                                 "%s must sit from %s to the return %s" % (tvs[0], fused, ret))
                ahead = [r for r in b.of_kind("tvs_bidirectional") if centre in ends(b, r)]
                self.assertEqual(ahead, [], "a TVS ahead of %s would have no fuse in front of it" % fuse)

    def test_b03_back_to_back_pair_with_joined_sources_and_gates(self):
        """§2.1: 'The two FETs are common-source: sources joined at SRC, gates joined at GATE.'
        The input FET's drain is on the fused line; the output FET's drain feeds the board."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                qin, qout, src, gate, out = guard_pair(b, fused)
                self.assertNotIn(out, returns(b) | {centre}, "%s's drain is on %s" % (qout, out))
                ctrl = guard_ctrl(b, fused)
                rest = [m for m in b.solid(src) if m not in ((qin, "S"), (qout, "S"), (ctrl, "SRC"))]
                self.assertEqual(rest, [], "nothing but the controller's SRC pin may hang between the two "
                                           "FETs (%s); found %s" % (src, show(rest)))

    def test_b04_pair_blocks_both_ways_with_the_controller_off(self):
        """§2.1: 'With the gate off, Q1's body diode blocks forward current and Q2's body diode
        blocks reverse current. The pair blocks both ways.' With only body diodes conducting,
        nothing passes from the fused line to the far side, or back."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                stop = returns(b)
                plain = set(search(build(b, {"FUSE": "both", "TIE": "both"}), [fused], stop=stop))
                on = search(build(b, GUARD_ON), [fused], stop=stop)
                one_hop = set()
                for e in elements(b):
                    if e.type == "CHANNEL" and fused in (e.a, e.b):
                        one_hop.add(e.b if e.a == fused else e.a)
                far = sorted(set(on) - plain - one_hop)
                self.assertTrue(far, "%s: with the FETs on, nothing lies beyond the guard (positive control)" % name)
                body = build(b, BODY_ONLY)
                seen = search(body, [fused], stop=stop)
                for net in far:
                    self.no_path(seen, net, "%s guard off, current passes forward" % name)
                    self.no_path(search(body, [net], stop=stop), fused,
                                 "%s guard off, current passes backward from %s" % (name, net))

    def test_b05_controller_pins(self):
        """§2.1 U8, §4.1 U9, §5.1 U10: VS and EN/UVLO on the fused line, GND on the input's own
        return, NC open, GATE and SRC on the pair, VCAP capacitor to VS (>= 10 x the gates)."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                ctrl = guard_ctrl(b, fused)
                qin, qout, src, gate, out = guard_pair(b, fused)
                self.assertEqual(b.net(ctrl, "EN/UVLO"), fused, "%s EN/UVLO" % ctrl)
                self.assertEqual(b.net(ctrl, "GND"), ret, "%s GND must be this input's return" % ctrl)
                self.assertIsNone(b.net(ctrl, "NC"), "%s pin 3 is N.C." % ctrl)
                self.assertEqual(b.net(ctrl, "GATE"), gate, "%s GATE must drive the pair's gates" % ctrl)
                self.assertEqual(b.net(ctrl, "SRC"), src, "%s SRC must sit on the pair's sources" % ctrl)
                vcap = b.need(ctrl, "VCAP")
                rest = b.solid(vcap, ctrl)
                self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "capacitor"
                                and other_end(b, rest[0][0], vcap) == fused,
                                "%s VCAP (%s) needs one capacitor to VS (%s) and nothing else; it has %s"
                                % (ctrl, vcap, fused, show(rest)))
                c = rest[0][0]
                self.assertGreaterEqual(self.farads(c), VCAP_MIN * 0.999, "%s: VCAP rule (§2.1)" % c)
                self.assertGreaterEqual(self.rating(c), GATE_PUMP, "%s sees the charge pump" % c)

    def test_b06_over_voltage_divider_from_the_fused_input_and_its_window(self):
        """§2.2, §4.2, §5.2, §13: the OV divider hangs from the fused input; worked out with
        1.35 % spread, SETUP and UV pass 12.24 V (and the 9 V adapter's 12.6 V clamp, and the
        0.15 V load dump), switch back on after a trip, and block 21.6 V (UV_12V <= 16.9 V);
        FRIDGE passes 26.4 V and releases above it."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                centre, ret, fuse, fused = fused_line(b, jack)
                ctrl = guard_ctrl(b, fused)
                ov, top, bot, cap = ov_divider(b, ctrl, fused, ret)
                w = ov_window(self.ohms(top), self.ohms(bot))
                txt = "%s window from %s/%s: trip %.2f-%.2f V, release >= %.2f V" % (
                    name, top, bot, w["trip_min"], w["trip_max"], w["release_min"])
                if name in ("SETUP", "UV"):
                    self.assertGreater(w["release_min"], S12_MAX, txt + ": must switch back on at 12.24 V")
                    self.assertLess(w["trip_max"], BLOCK_MIN, txt + ": must block 21.6 V")
                    floor = S9_CLAMP if name == "SETUP" else S12_MAX + LOAD_DUMP
                    self.assertGreater(w["trip_min"], floor, txt + ": must not trip at %.2f V" % floor)
                    if name == "UV":
                        self.assertLessEqual(w["trip_max"], UV_RAIL_MAX, txt + ": UV_12V <= 16.9 V (§13)")
                else:
                    self.assertGreater(w["trip_min"], S24_MAX, txt + ": must pass 26.4 V")
                    self.assertGreater(w["release_min"], S24_MAX, txt + ": must switch back on at 26.4 V")

    def test_b07_dvdt_network_hangs_off_the_gate_through_a_diode(self):
        """§2.1: 'TI's Figure 8-2 inrush circuit (RG plus Cdvdt from the gate to ground) with
        one diode added' (anode at the gate, so a reversed plug cannot pull the gate up through
        it), and a bleed that empties Cdvdt in a few seconds without loading the pump."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                g = guard(b, jack)
                d, rg, node, cd, rb = dvdt_network(b, g)
                bleed = self.ohms(rb)
                self.assertGreaterEqual(bleed, 1e6, "%s %s: a small bleed loads the LM74502's pump (§14.3)" % (name, rb))
                self.assertLessEqual(bleed * self.farads(cd), DVDT_EMPTY_MAX,
                                     "%s: %s x %s must empty within a few seconds" % (name, rb, cd))

    def test_b08_first_plug_in_inrush(self):
        """§2.1, §4.2, §5.1, §13: Cdvdt = I_GATE x C_OUT / I_INRUSH. At the highest I_GATE
        (77 uA) the first plug-in stays under 1 A (SETUP, FRIDGE) and 1.5 A (UV). C_OUT is
        every capacitor on the guard's output, plus (SETUP) what sits behind the 8 V
        regulator and about 47 uF in the Mega."""
        b = self.b
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                g = guard(b, jack)
                d, rg, node, cd, rb = dvdt_network(b, g)
                rets = returns(b)
                caps = caps_between(b, g.out, rets)
                for reg in ics_with(b, "IN", "OUT"):
                    if b.net(reg, "IN") == g.out:
                        caps += caps_between(b, b.need(reg, "OUT"), rets)
                        caps.append(("the Mega", MEGA_VIN_CAP))
                bad = [r for r, c in caps if c is None]
                self.assertEqual(bad, [], "cannot read the value of %s" % bad)
                c_out = sum(c for _r, c in caps)
                self.assertGreater(c_out, 0, "%s: no capacitor on the guard's output %s" % (name, g.out))
                amps = I_GATE_MAX * c_out / self.farads(cd)
                self.assertLessEqual(amps, INRUSH_MAX[name],
                                     "%s inrush 77 uA x %.0f uF / %s = %.2f A, over %.1f A"
                                     % (name, c_out * 1e6, cd, amps, INRUSH_MAX[name]))


class B2_OutputSwitches(WiringCase):
    """§4.1, §5.1, §5.3: low-side switches. Each light's minus is a switched net, never ground."""

    def test_b09_light_minus_goes_only_to_its_switch_and_freewheel_diode(self):
        """§4.1 J7 'sleeve = UV_SW (the switched minus, NOT ground)', §5.1 J12 likewise:
        the sleeve net carries only the switch FET's drain and the freewheel diode's anode."""
        b = self.b
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                lt = light(b, ojack)
                self.assertNotIn(lt["sleeve"], returns(b), "%s sleeve is on a return" % ojack)

    def test_b10_switch_is_low_side_on_its_own_supply_return(self):
        """§3.3 item 3, §4.1 Q5, §5.1 Q8: the switch's source is the light supply's own return
        (the input jack's sleeve), which is not GND."""
        b = self.b
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                lt = light(b, ojack)
                ret = b.need(ijack, "sleeve")
                self.assertEqual(b.need(lt["q"], "S"), ret,
                                 "%s's source must be %s's sleeve (%s)" % (lt["q"], ijack, ret))
                self.assertNotEqual(ret, GND, "the %s return must not be GND (§3.3)" % lname)

    def test_b11_freewheel_cathode_on_the_plus_rail_on_the_right_side_of_the_fuse(self):
        """§4.1 D4: cathode = UV_12V, the jack centre. §5.1, §5.3 D8: 'Cathode on FR_24V,
        upstream of F4' (so a reversed supply on J12 passes F4): on the guard's output, and
        it reaches J12's centre only through a fuse."""
        b = self.b
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                lt = light(b, ojack)
                g = guard(b, ijack)
                k = b.need(lt["d"], "K")
                self.assertEqual(k, g.out, "%s's cathode must be on the %s guard's output %s" % (lt["d"], lname, g.out))
                if lname == "UV":
                    self.assertEqual(k, lt["centre"], "D4's cathode must be on J7's centre (§4.1)")
                else:
                    self.assertNotEqual(k, lt["centre"], "%s's cathode is downstream of the output fuse (§5.3)" % lt["d"])
                    seen = search(build(b, {"TIE": "both", "R": below(1.0), "JUMPER": "both"}), [k])
                    self.no_path(seen, lt["centre"], "%s reaches %s's centre without a fuse" % (lt["d"], ojack))

    def test_b12_light_plus_comes_from_its_guard(self):
        """§4.1: J7 centre = UV_12V (the UV guard's output). §5.1: J12 centre = FR_OUT_P, which
        is FR_24V (the fridge guard's output) through F4 only."""
        b = self.b
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                g = guard(b, ijack)
                centre = b.need(ojack, "centre")
                if lname == "UV":
                    self.assertEqual(centre, g.out, "J7's centre must be the UV guard's output")
                else:
                    rest = b.solid(centre, ojack)
                    self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "fuse",
                                    "J12's centre (%s) must go to one fuse and nothing else; it goes to %s"
                                    % (centre, show(rest)))
                    self.assertEqual(other_end(b, rest[0][0], centre), g.out,
                                     "%s must come from the fridge guard's output %s" % (rest[0][0], g.out))

    def test_b13_light_rails_feed_nothing_else(self):
        """§4.1: 'UV_12V feeds only C15-C18, D4, R11 and J7. Nothing else is powered from it.'
        §5.1: FR_24V feeds C22, C23, F4, D8 and R16 (LED3)."""
        b = self.b
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                g = guard(b, ijack)
                lt = light(b, ojack)
                rets = returns(b)
                odd, resistors = [], []
                for r, p in b.solid(g.out):
                    k = b.kind(r)
                    if (r, p) in ((g.qout, "D"), (lt["d"], "K")):
                        continue
                    if k in ("capacitor", "capacitor_polarised") and other_end(b, r, g.out) in rets:
                        continue
                    if k == "resistor":
                        resistors.append(r)
                        continue
                    if lname == "UV" and (r, p) == (ojack, "centre"):
                        continue
                    if lname == "FRIDGE" and k == "fuse" and other_end(b, r, g.out) == lt["centre"]:
                        continue
                    odd.append((r, p))
                self.assertEqual(odd, [], "%s rail %s also feeds %s" % (lname, g.out, show(odd)))
                self.assertLessEqual(len(resistors), 1, "%s rail %s feeds several resistors: %s" % (lname, g.out, resistors))

    def test_b14_supply_reversed_into_j12_passes_f4(self):
        """§5.3, §11 row 24: a reversed supply on J12 drives current through D8 and F4, so F4
        trips. With F4 in place the clamp path exists; with every fuse taken out there is none."""
        b = self.b
        sleeve, centre = b.need("J12", "sleeve"), b.need("J12", "centre")
        rules = {"DIODE": "fwd", "FUSE": "both", "TIE": "both", "R": below(1.0)}
        self.assertIn(centre, search(build(b, rules), [sleeve]),
                      "no clamp path from J12's sleeve to its centre (positive control)")
        nofuse = build(b, rules, skip=b.of_kind("fuse"))
        self.no_path(search(nofuse, [sleeve]), centre, "a reversed supply on J12 bypasses F4")


class B3_GateDrive(WiringCase):
    """§4.4, §12: the gates and the UCC27524A."""

    def test_b15_no_mosfet_gate_floats(self):
        """§4.4 R10, §5.1 R15: each switch gate has a pull-down to its OWN source net (§12:
        'R10 and R15 hold both gates low'). §4.4: the guard FETs are held at SRC by their
        LM74502 (GATE to SRC 0.4-2 ohm when off)."""
        b = self.b
        for q in b.of_kind("nmos"):
            with self.subTest(fet=q):
                g, s = b.need(q, "G"), b.need(q, "S")
                res = [r for r in b.of_kind("resistor") if set(ends(b, r)) == {g, s}
                       and (parse_resistance(b.value(r)) or 1e12) <= 100e3]
                ctl = [c for c in controllers(b) if b.net(c, "GATE") == g and b.net(c, "SRC") == s]
                self.assertTrue(res or ctl, "%s's gate (%s) has no pull-down to its source (%s) and no "
                                            "LM74502 holding it" % (q, g, s))

    def test_b16_driver_fed_from_the_8v_regulator_and_enabled(self):
        """§4.4 rev 2: 'VDD, ENA and ENB move from VIN_PROT to V8_REG', the 8 V regulator's
        output, itself fed from the SETUP guard. GND on GND (the star for NT1 and NT2)."""
        b = self.b
        u7, reg = driver(b), ldo(b)
        vdd = b.need(u7, "VDD")
        self.assertEqual(vdd, b.need(reg, "OUT"), "%s VDD must come from %s's output" % (u7, reg))
        self.assertEqual(b.net(u7, "ENA"), vdd, "%s ENA must be held high from VDD" % u7)
        self.assertEqual(b.net(u7, "ENB"), vdd, "%s ENB must be held high from VDD" % u7)
        self.assertEqual(b.need(reg, "IN"), guard(b, "J1").out, "%s must be fed from the SETUP guard" % reg)
        self.assertEqual(b.need(u7, "GND"), GND, "%s GND" % u7)

    def test_b17_timer_pins_drive_the_right_light(self):
        """PINS.md D6 UV_PWM, D7 FRIDGE_PWM; §4.4: D6 -> 1k -> INA (10k pull-down) -> OUTA ->
        10 ohm -> the gate of the FET switching J7's minus; D7 the same way to J12. Polarity:
        HIGH gives INA = 5 x 10/11 = 4.55 V, above 2.3 V; an undriven pin reads 0 V."""
        b = self.b
        u7 = driver(b)
        gnd = b.need(u7, "GND")
        heads = mega_refs(b)
        for lname, ojack, ijack, pin, inp, outp in LIGHTS:
            with self.subTest(light=lname):
                m = mega_net(b, pin)
                self.assertIsNotNone(m, "Mega %s is not connected" % pin)
                rest = b.solid(m, *heads)
                self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "resistor",
                                "Mega %s (%s) must go to one series resistor only; it goes to %s" % (pin, m, show(rest)))
                rs = rest[0][0]
                n_in = other_end(b, rs, m)
                self.assertEqual(n_in, b.net(u7, inp), "Mega %s reaches %s, not %s's %s" % (pin, n_in, u7, inp))
                rest_in = b.solid(n_in, rs, u7)
                pds = [r for r, p in rest_in if b.kind(r) == "resistor" and other_end(b, r, n_in) == gnd]
                self.assertTrue(len(rest_in) == 1 and len(pds) == 1,
                                "%s (%s) needs one pull-down to GND and nothing else; it has %s" % (inp, n_in, show(rest_in)))
                r_s, r_pd = self.ohms(rs), self.ohms(pds[0])
                v_hi = MEGA_VCC * r_pd / (r_s + r_pd)
                self.assertGreaterEqual(v_hi, U7_VIH + 1.0, "%s HIGH gives only %.2f V at %s" % (pin, v_hi, inp))
                self.assertLessEqual(MEGA_VCC / (r_s + r_pd), MEGA_PIN_MAX_A, "Mega %s loaded too hard" % pin)
                self.assertLessEqual(r_pd, 100e3, "%s pull-down too weak to hold the light off" % inp)
                n_out = b.need(u7, outp)
                rest_out = b.solid(n_out, u7)
                self.assertTrue(len(rest_out) == 1 and b.kind(rest_out[0][0]) == "resistor",
                                "%s (%s) must go to one gate resistor only; it goes to %s" % (outp, n_out, show(rest_out)))
                rg = rest_out[0][0]
                ohms = self.ohms(rg)
                self.assertTrue(1.0 <= ohms <= 100.0, "%s is %g ohm; a gate resistor of about 10 ohm (§4.4)" % (rg, ohms))
                lt = light(b, ojack)
                self.assertEqual(b.need(lt["q"], "G"), other_end(b, rg, n_out),
                                 "%s drives %s, but the %s switch %s's gate is %s"
                                 % (outp, other_end(b, rg, n_out), lname, lt["q"], b.need(lt["q"], "G")))


class B4_Rails(WiringCase):
    """§2.1, §2.3, §2.4, §3.1, §12, PINS.md power pins."""

    def test_b18_vin_mega_is_fed_only_through_d7_from_the_8v_regulator(self):
        """§2.1: 'VIN_MEGA goes only to the Mega's VIN pin'; D7 anode = V8_REG, cathode = VIN_MEGA."""
        b = self.b
        vin = mega_net(b, "VIN")
        self.assertIsNotNone(vin, "the Mega's VIN pin is not connected")
        rest = b.solid(vin, *mega_refs(b))
        self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "diode" and rest[0][1] == "K",
                        "the Mega's VIN (%s) must see one diode's cathode and nothing else; it sees %s" % (vin, show(rest)))
        self.assertEqual(b.need(rest[0][0], "A"), b.need(ldo(b), "OUT"),
                         "%s's anode must be on the 8 V regulator's output" % rest[0][0])

    def test_b19_mega_5v_is_never_joined_to_our_5v_rails(self):
        """§3.1, PINS.md: '+5V_MEGA is never joined to +5V or +5V_SFX'."""
        b = self.b
        m5 = mega_power_net(b, "5V")
        ours = [b.need(r, "VOUT") for r in b.of_kind("regulator")]
        self.assertTrue(ours, "no 5 V regulator found")
        self.assertNotIn(m5, ours, "the Mega's 5V pin is on a regulator output")
        seen = search(build(b, DC_ANY), [m5], stop=returns(b))
        self.assertGreater(len(seen), 1, "nothing hangs on the Mega's 5V (positive control)")
        for net in ours:
            self.no_path(seen, net, "the Mega's 5V reaches our rail %s" % net)

    def test_b20_each_5v_rail_has_its_own_regulator_and_loads(self):
        """§3.1: '+5V feeds U4 (the ring buffer) and J4, J5 and J6 pin 1. +5V_SFX feeds only
        the sound board's Vin pin.' Two regulators, so LED current never reaches the audio
        (§3.3); output capacitance within Murata's 3300 uF."""
        b = self.b
        u2 = sound_module(b)
        sfx = b.need(u2, "VIN")
        regs = regs_feeding(b, sfx)
        self.assertEqual(len(regs), 1, "the sound board's Vin (%s) must come from one regulator; from %s" % (sfx, regs))
        rets = returns(b)
        odd = [(r, p) for r, p in b.solid(sfx, regs[0], u2)
               if not (b.kind(r) in ("capacitor", "capacitor_polarised") and other_end(b, r, sfx) in rets)]
        self.assertEqual(odd, [], "the sound board's rail %s also feeds %s" % (sfx, show(odd)))
        ringbuf = one([r for r in buffers(b) if mega_net(b, "D22") in b.pins(r).values()], "ring buffer")
        ring = b.need(ringbuf, "VCC")
        rregs = regs_feeding(b, ring)
        self.assertEqual(len(rregs), 1, "the ring buffer's VCC (%s) must come from one regulator; from %s" % (ring, rregs))
        self.assertNotEqual(rregs[0], regs[0], "the rings and the sound board share regulator %s" % regs[0])
        for conn in ("J4", "J5", "J6"):
            self.assertEqual(b.net(conn, "1"), ring, "%s pin 1 must be on the ring rail %s" % (conn, ring))
        for reg in rregs + regs:
            out = b.need(reg, "VOUT")
            total = sum(c or 0.0 for _r, c in caps_between(b, out, rets))
            self.assertLessEqual(total, OKI_CAP_MAX, "%s output capacitance %.0f uF" % (reg, total * 1e6))
            self.assertEqual(b.need(reg, "GND"), GND, "%s GND" % reg)

    def test_b21_regulators_are_fed_from_the_setup_guard_only(self):
        """§2.1: 'VIN_PROT feeds U3, U5 (section 3) and U11.' Nothing on the UV or fridge side
        powers logic."""
        b = self.b
        out = guard(b, "J1").out
        for reg in b.of_kind("regulator"):
            self.assertEqual(b.net(reg, "VIN"), out, "%s must be fed from the SETUP guard output %s" % (reg, out))
        self.assertEqual(b.net(ldo(b), "IN"), out, "the 8 V regulator must be fed from %s" % out)
        light_side = search(build(b, POWER_FORWARD), [b.need("J2", "centre"), b.need("J3", "centre")],
                            stop=returns(b))
        supplies = [(r, "VIN") for r in b.of_kind("regulator")] + [(ldo(b), "IN"), (driver(b), "VDD")]
        supplies += [(r, "VCC") for r in buffers(b)] + [(sound_module(b), "VIN")]
        for r, p in supplies:
            self.no_path(light_side, b.net(r, p), "%s %s is powered from a light input" % (r, p))

    def test_b22_v8_reg_bleed_and_output_capacitor(self):
        """§2.4: R42 holds V8_REG under U7's 3.7 V start threshold against D7's 2.9 mA leakage,
        within 0.25 W at 8.4 V. §2.1: at least 10 uF on the 8 V regulator's output."""
        b = self.b
        v8 = b.need(ldo(b), "OUT")
        bleeds = [r for r in b.of_kind("resistor") if set(ends(b, r)) == {v8, GND}]
        self.assertEqual(len(bleeds), 1, "one bleed from %s to GND, found %s" % (v8, bleeds))
        ohms = self.ohms(bleeds[0])
        self.assertLessEqual(ohms * D7_LEAK, U7_UVLO_MIN, "%s too large: %.2f V" % (bleeds[0], ohms * D7_LEAK))
        self.assertLessEqual(LDO_OUT_MAX ** 2 / ohms, RES_W, "%s dissipates too much" % bleeds[0])
        ecaps = [(r, c) for r, c in caps_between(b, v8, returns(b)) if b.kind(r) == "capacitor_polarised"]
        self.assertGreaterEqual(sum(c or 0 for _r, c in ecaps), LDO_OUT_CAP_MIN * 0.999,
                                "the 8 V regulator needs at least 10 uF on its output; found %s" % ecaps)

    def test_b23_nothing_fed_into_the_megas_own_jack_reaches_our_rails(self):
        """§2.4, §11 rows 26-29: with the Mega's own DC jack in use, D7 blocks VIN_MEGA from
        V8_REG, U11 and VIN_PROT. (Positive control: V8_REG does reach VIN_MEGA forward.)"""
        b = self.b
        vin, v8, prot = mega_net(b, "VIN"), b.need(ldo(b), "OUT"), guard(b, "J1").out
        rules = build(b, POWER_FORWARD)
        seen = search(rules, [vin], stop=returns(b))
        self.no_path(seen, v8, "VIN_MEGA back-feeds the 8 V rail")
        self.no_path(seen, prot, "VIN_MEGA back-feeds the SETUP guard output")
        self.assertIn(vin, search(rules, [v8], stop=returns(b)), "V8_REG does not feed VIN_MEGA (positive control)")

    def test_b24_usb_only_nothing_back_powers_our_rails(self):
        """§12 'USB only: back-powering through data lines: None.' From the Mega's 5V and every
        Mega signal pin driven HIGH, through anything under 10k and diodes forward, none of our
        rails is reached."""
        b = self.b
        rets = returns(b)
        starts = [mega_power_net(b, "5V")] + [b.net(r, k) for r, k, nm in mega_pins(b)
                                              if nm not in ("5V", "GND", "VIN") and b.net(r, k)]
        seen = search(build(b, USB_PUSH), starts, stop=rets)
        targets = [b.need(r, "VOUT") for r in b.of_kind("regulator")] + [b.need(ldo(b), "OUT"), guard(b, "J1").out]
        for t in targets:
            self.no_path(seen, t, "USB only: a Mega pin back-powers %s" % t)


class B5_Grounds(WiringCase):
    """§3.3: star ground; the light currents never enter GND."""

    def test_b25_input_jacks_centres_sleeves_and_switch_contacts(self):
        """§2.1 J1 'sleeve = GND, switch contact NC'; §3.3: 'The SETUP minus (J1 sleeve) is the
        GND star'; §4.1 J2 sleeve PGND_UV, §5.1 J3 sleeve PGND_FR, separate from GND."""
        b = self.b
        self.assertEqual(b.net("J1", "sleeve"), GND, "J1's sleeve is the GND star")
        rets = []
        for name, jack in INPUT_JACKS + (("UV OUT", "J7"), ("FRIDGE OUT", "J12")):
            with self.subTest(jack=jack):
                c, s = b.need(jack, "centre"), b.need(jack, "sleeve")
                self.assertNotEqual(c, s, "%s centre and sleeve on one net" % jack)
                self.assertIsNone(b.net(jack, "switch"), "%s's switch contact must be unconnected" % jack)
                if jack in ("J2", "J3"):
                    self.assertNotEqual(s, GND, "%s's sleeve (light supply return) must not be GND" % jack)
                    rets.append(s)
        self.assertEqual(len(set(rets)), 2, "the UV and fridge returns must be separate nets: %s" % rets)

    def test_b26_light_returns_meet_gnd_only_through_their_net_ties(self):
        """§3.3 item 3: 'Each meets GND at exactly one point: net ties NT1 and NT2.' With the ties
        taken out, GND and the two light returns are three separate islands; each tie
        restores exactly one join."""
        b = self.b
        ties = b.of_kind("net_tie")
        rets = [b.need("J2", "sleeve"), b.need("J3", "sleeve")]
        seen = search(build(b, DC_ANY, skip=ties), [GND])
        for r in rets:
            self.no_path(seen, r, "a light return meets GND other than through a net tie")
        self.assertEqual(len(ties), 2, "two net ties expected (§4.4), found %s" % ties)
        for t in ties:
            with self.subTest(tie=t):
                seen = search(build(b, DC_ANY, skip=[x for x in ties if x != t]), [GND])
                joined = [r for r in rets if r in seen]
                self.assertEqual(len(joined), 1, "%s joins GND to %s" % (t, joined or "nothing"))

    def test_b27_light_loops_close_without_gnd(self):
        """§3.3: 'The 8 A loop is J2 -> Q3/Q4 -> J7 -> strip -> Q5 -> PGND_UV -> J2. It never
        crosses NT1.' The same for the fridge: J3 -> F3 -> Q6/Q7 -> F4 -> J12 -> Q8 -> J3."""
        b = self.b
        ties = b.of_kind("net_tie")
        for lname, ojack, ijack, _p, _i, _o in LIGHTS:
            with self.subTest(light=lname):
                plus = search(build(b, GUARD_ON, skip=ties), [b.need(ijack, "centre")], stop={GND})
                self.assertIn(b.need(ojack, "centre"), plus,
                              "%s's centre does not reach %s's centre through fuses and FETs" % (ijack, ojack))
                minus = search(build(b, {"CHANNEL": "both"}, skip=ties), [b.need(ojack, "sleeve")], stop={GND})
                ret = b.need(ijack, "sleeve")
                self.assertIn(ret, minus, "%s's sleeve does not return to %s's sleeve through the switch" % (ojack, ijack))
                self.assertNotIn(GND, [ret], "%s loop passes through GND" % lname)

    def test_b28_net_ties_at_the_driver_ground(self):
        """§4.4: NT1 PGND_UV to GND and NT2 PGND_FR to GND, both at U7's GND pin (the star)."""
        b = self.b
        u7gnd = b.need(driver(b), "GND")
        rets = {b.need("J2", "sleeve"), b.need("J3", "sleeve")}
        got = set()
        for t in b.of_kind("net_tie"):
            with self.subTest(tie=t):
                n = set(ends(b, t))
                self.assertIn(u7gnd, n, "%s must have one side on the driver's GND (%s)" % (t, u7gnd))
                other = (n - {u7gnd})
                self.assertTrue(other and other <= rets, "%s's other side must be a light return, is %s" % (t, other))
                got |= other
        self.assertEqual(got, rets, "each light return needs its own net tie")


class B6_SoundBoard(WiringCase):
    """§7: the 3.3 V sound board on a 5 V Mega."""

    def test_b29_no_5v_reaches_a_3v3_side_sound_board_pin(self):
        """§7.3, §13 'Sound board pins <= 3.6 V whatever the Mega does': from every powered net
        and every Mega pin (a wrong sketch can drive any of them HIGH), through every resistor,
        switch and jumper and through diodes forward only, no 3.3 V-side pin is reached. RX is
        allowed on D18 (§7.2, the board's own diode shifts it) and VIN on its 5 V rail."""
        b = self.b
        u2 = sound_module(b)
        rets = returns(b)
        sources = (set(powered(b)) | set(b.net(r, k) for r, k, nm in mega_pins(b) if b.net(r, k))) - rets
        targets = [(p, b.net(u2, p)) for p in sorted(b.pins(u2))
                   if p not in ("VIN", "RX") and not p.startswith("GND") and b.net(u2, p)]
        self.assertTrue(targets, "no sound board signal pin is connected")
        seen = search(build(b, HIGH_PUSH), sorted(sources), stop=rets)
        for p, net in targets:
            with self.subTest(pin=p):
                self.no_path(seen, net, "5 V reaches the sound board's %s" % p)
        loose = search(build(b, dict(HIGH_PUSH, DIODE="both")), sorted(sources), stop=rets)
        for p, mpin in SFX_PULL_LOW:
            self.assertIn(b.net(u2, p), loose, "positive control: %s is not reached even with the diodes "
                                               "conducting both ways" % p)

    def test_b30_pull_low_only_lines(self):
        """§7.3: each 'pull low only' line is one 1N4148, anode on the sound board pin, cathode
        on the PINS.md Mega pin (BAT85 rejected for leakage). §7.2 JP1: open, so as built
        nothing holds UG low."""
        b = self.b
        u2 = sound_module(b)
        as_built = build(b, {"R": below(100e3), "FUSE": "both", "TIE": "both", "SWITCH": None})
        for p, mpin in SFX_PULL_LOW:
            with self.subTest(pin=p):
                t = b.need(u2, p)
                rest = b.solid(t, u2)
                diodes = [r for r, q in rest if b.kind(r) == "diode" and q == "A"]
                others = [(r, q) for r, q in rest if r not in diodes and not (
                    b.kind(r) == "jumper2" and other_end(b, r, t) == GND)]
                self.assertTrue(len(diodes) == 1 and not others,
                                "%s (%s) must see one diode's anode (and, for UG, the jumper to GND); it sees %s"
                                % (p, t, show(rest)))
                d = diodes[0]
                self.assertEqual(b.net(d, "K"), mega_net(b, mpin), "%s's cathode must be on Mega %s" % (d, mpin))
                self.assertIn("1N4148", squash(b.value(d)), "%s must be a 1N4148 (§7.3)" % d)
                self.no_path(search(as_built, [t]), GND, "as built, %s is held low" % p)

    def test_b31_tx_and_act_through_the_mega_powered_buffer(self):
        """§7.4: TX and ACT go into a 74AHCT125 on the Mega's own 5V, each input held by a
        resistor to GND (undriven ACT >= 2.0 V + margin against the 100k pull-up; unplugged
        1 uA x R <= 0.8 V - margin; margin 0.25 V ASSUMED), output through >= 1k to D19 / A0."""
        b = self.b
        u2 = sound_module(b)
        m5 = mega_power_net(b, "5V")
        for p, mpin in SFX_BUFFERED:
            with self.subTest(pin=p):
                t = b.need(u2, p)
                rest = b.solid(t, u2)
                ins = [(r, q) for r, q in rest if r in buffers(b) and q.endswith("A")]
                pds = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, t) == GND]
                self.assertTrue(len(rest) == 2 and len(ins) == 1 and len(pds) == 1,
                                "%s (%s) must see one buffer input and one resistor to GND; it sees %s" % (p, t, show(rest)))
                buf, a = ins[0]
                self.assertEqual(b.need(buf, "VCC"), m5, "%s must run from the Mega's 5V (§7.4)" % buf)
                r = self.ohms(pds[0])
                self.assertGreaterEqual(SFX_IOVDD * r / (r + SFX_PULLUP), AHCT_VIH + HOLD_MARGIN,
                                        "%s: an undriven %s would not read HIGH" % (pds[0], p))
                self.assertLessEqual(AHCT_II * r, AHCT_VIL - HOLD_MARGIN + 1e-9,
                                     "%s: with the sound board unplugged the input floats up" % pds[0])
                ch = [c for c in AHCT_CHANNELS if c[0] == a][0]
                self.assertIn(b.net(buf, ch[2]), grounds(b), "%s %s must be enabled (tied to GND)" % (buf, ch[2]))
                y = b.need(buf, ch[1])
                rest_y = b.solid(y, buf)
                self.assertTrue(len(rest_y) == 1 and b.kind(rest_y[0][0]) == "resistor",
                                "%s %s (%s) must go to one series resistor only; it goes to %s" % (buf, ch[1], y, show(rest_y)))
                rs = rest_y[0][0]
                self.assertEqual(other_end(b, rs, y), mega_net(b, mpin), "%s must reach Mega %s" % (rs, mpin))
                self.assertTrue(SFX_SERIES_MIN <= self.ohms(rs) <= 10e3, "%s: about 1k (§7.4)" % rs)

    def test_b32_speaker_pair_floats_and_touches_only_j10_j11(self):
        """§7.5: 'never connect SPK_P or SPK_N to GND'; 'SPK_P and SPK_N touch only J10 and J11'."""
        b = self.b
        for pin in ("1", "2"):
            with self.subTest(pin=pin):
                n = b.need("J10", pin)
                self.assertEqual(b.net("J11", pin), n, "J10 and J11 pin %s must be one net" % pin)
                self.assertEqual(sorted(b.members(n)), [("J10", pin), ("J11", pin)],
                                 "speaker net %s also touches %s" % (n, show(b.members(n))))
        self.assertNotEqual(b.net("J10", "1"), b.net("J10", "2"), "the speaker pair is shorted")


class B7_MegaHeaders(WiringCase):
    """PINS.md, checked against the copper of the shield's headers."""

    def test_b33_header_pins_match_pins_md(self):
        """PINS.md (and §9.1): every Mega pin on the shield's headers carries the net PINS.md
        gives it, the spares go to SPARE_* nets, 'all other pins: NC', and every pin PINS.md
        names sits on exactly one header position."""
        b = self.b
        for ref, key, name in mega_pins(b):
            with self.subTest(pin="%s.%s" % (ref, key)):
                want, got = pins_md_net(name), b.net(ref, key)
                if want == "SPARE_*":
                    self.assertTrue(got and got.startswith("SPARE_"), "Mega %s is a spare (to J9), got %r" % (name, got))
                else:
                    self.assertEqual(got, want, "PINS.md puts %s on Mega %s" % (want or "nothing", name))
        names = collections.Counter(nm for _r, _k, nm in mega_pins(b))
        for name in list(PINS_MD) + list(PINS_MD_SPARES):
            self.assertEqual(names[name] >= 1, True, "Mega pin %s is on no header" % name)
        dup = [n for n, c in names.items() if c > 1 and n not in ("5V", "GND")]
        self.assertEqual(dup, [], "Mega pins on more than one header position: %s" % dup)

    def test_b34_mega_power_pins(self):
        """PINS.md power pins: every GND on GND, every 5V on one net (the Mega's own 5V), VIN on
        its own net, 3V3, IOREF, RESET, AREF and NC unconnected."""
        b = self.b
        gnds = set(b.net(r, k) for r, k, nm in mega_pins(b) if nm == "GND")
        self.assertEqual(gnds, {GND}, "Mega GND pins on %s" % gnds)
        m5 = mega_power_net(b, "5V")
        self.assertNotIn(m5, (GND, mega_net(b, "VIN")), "the Mega's 5V is on %s" % m5)
        for name in ("3V3", "IOREF", "RESET", "AREF", "NC"):
            self.assertIsNone(mega_net(b, name), "Mega %s must not be connected" % name)

    def test_b35_mega_signal_pins_are_separate_and_carry_no_supply(self):
        """PINS.md, §9.1: each Mega signal pin has a net of its own (PINS.md gives each pin one
        job), and none of them sits on a net a supply can lift or on a return."""
        b = self.b
        p, rets = powered(b), returns(b)
        seen = {}
        for ref, key, name in mega_pins(b):
            n = b.net(ref, key)
            if n is None or name in ("5V", "GND", "VIN"):
                continue
            with self.subTest(pin=name):
                self.assertNotIn(n, seen, "Mega %s and %s share net %s" % (name, seen.get(n), n))
                seen[n] = name
                self.assertFalse(n in p or n in rets, "Mega %s is on a supply or return net (%s)" % (name, n))

    def test_b36_vin_sense_divider(self):
        """§9.1: A1 = VIN_PROT x 22/122, filtered by 100 nF. The slow-ramp maximum (the SETUP trip
        maximum) stays under 5 V; a 12 V adapter reads over 2.0 V and a 9 V adapter under it."""
        b = self.b
        a1 = mega_net(b, "A1")
        self.assertIsNotNone(a1, "A1 is not connected")
        prot = guard(b, "J1").out
        rest = b.solid(a1, *mega_refs(b))
        tops = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, a1) == prot]
        bots = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, a1) == GND]
        caps = [r for r, q in rest if b.kind(r) == "capacitor" and other_end(b, r, a1) == GND]
        self.assertTrue(len(rest) == 3 and len(tops) == 1 and len(bots) == 1 and len(caps) == 1,
                        "A1 (%s) needs a resistor from %s, one to GND and a capacitor to GND; it has %s" % (a1, prot, show(rest)))
        rt, rb = self.ohms(tops[0]), self.ohms(bots[0])
        k = rb / (rt + rb)
        g = guard(b, "J1")
        ov, top, bot, cap = ov_divider(b, g.ctrl, g.fused, g.ret)
        trip = ov_window(self.ohms(top), self.ohms(bot))["trip_max"]
        self.assertLess(trip * k, MEGA_VCC, "A1 reaches %.2f V at the %.2f V trip maximum" % (trip * k, trip))
        self.assertGreater(S12_NOM * k * (1 - SPLIT_TOL), VIN_SENSE_SPLIT, "a 12 V adapter must read over 2.0 V")
        self.assertLess(S9_MAX * k * (1 + SPLIT_TOL), VIN_SENSE_SPLIT, "a 9 V adapter must read under 2.0 V")

    def test_b37_spare_pins_reach_only_the_spare_header(self):
        """§9.2: J9 carries the spares, the Mega's 5V (pin 1) and GND (pins 2, 10)."""
        b = self.b
        for name in PINS_MD_SPARES:
            with self.subTest(pin=name):
                n = mega_net(b, name)
                self.assertIsNotNone(n, "spare %s is not connected" % name)
                rest = b.solid(n, *mega_refs(b))
                self.assertTrue(len(rest) == 1 and rest[0][0] == "J9", "spare %s (%s) goes to %s" % (name, n, show(rest)))
        self.assertEqual(b.net("J9", "1"), mega_power_net(b, "5V"), "J9 pin 1 is the Mega's 5V")
        self.assertEqual({b.net("J9", "2"), b.net("J9", "10")}, {GND}, "J9 pins 2 and 10 are GND")


class B8_Buttons(WiringCase):
    """§8: buttons on a 5 V Mega, with 12 V and 24 V nearby."""

    CABLE = (("visitor", "J4", "4", "D2"), ("staff", "J8", "1", "D3"))

    def test_b38_cable_buttons_pullup_series_resistor_filter_and_clamp(self):
        """§8: 10k pull-up to the Mega's 5V on the cable side, 4.7k series, 100 nF and a BAT85
        clamp (cathode on the Mega's 5V) at the pin; SW1 on the staff cable side. With 24 V on
        the wire the clamp takes <= 5 mA and holds the pin <= VCC + 0.4 V (§13); a press reads
        well under VIL; both resistors stay within 0.25 W."""
        b = self.b
        m5 = mega_power_net(b, "5V")
        for what, conn, cpin, mpin in self.CABLE:
            with self.subTest(button=what):
                ext = b.need(conn, cpin)
                pin = mega_net(b, mpin)
                rest = b.solid(ext, conn)
                pus = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, ext) == m5]
                ser = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, ext) == pin]
                sws = [r for r, q in rest if b.kind(r) == "tactile_switch" and other_end(b, r, ext) == GND]
                want_sw = 1 if what == "staff" else 0
                self.assertTrue(len(pus) == 1 and len(ser) == 1 and len(sws) == want_sw
                                and len(rest) == 2 + want_sw,
                                "%s pin %s (%s) needs a pull-up to the Mega's 5V, a series resistor to Mega %s%s; "
                                "it has %s" % (conn, cpin, ext, mpin, " and SW1 to GND" if want_sw else "", show(rest)))
                prest = b.solid(pin, ser[0], *mega_refs(b))
                caps = [r for r, q in prest if b.kind(r) == "capacitor" and other_end(b, r, pin) == GND]
                clamps = [r for r, q in prest if b.kind(r) == "diode" and q == "A" and b.net(r, "K") == m5]
                self.assertTrue(len(prest) == 2 and len(caps) == 1 and len(clamps) == 1,
                                "Mega %s (%s) needs a capacitor to GND and a clamp to the Mega's 5V; it has %s"
                                % (mpin, pin, show(prest)))
                self.assertIn("BAT85", squash(b.value(clamps[0])), "%s must be a BAT85 (§8)" % clamps[0])
                rs, rpu = self.ohms(ser[0]), self.ohms(pus[0])
                i_clamp = (BUTTON_FAULT_V - MEGA_VCC - BAT85_VF_10MA) / rs
                self.assertLessEqual(i_clamp, CLAMP_I_MAX, "24 V pushes %.1f mA into %s" % (i_clamp * 1e3, clamps[0]))
                self.assertLessEqual(BAT85_VF_10MA, CLAMP_V_OVER, "clamp drop")
                self.assertLessEqual(CLAMP_LEAK * rs, LOW_MAX, "a press reads %.2f V" % (CLAMP_LEAK * rs))
                self.assertLessEqual((BUTTON_FAULT_V - MEGA_VCC) ** 2 / rpu, RES_W, "%s overheats at 24 V" % pus[0])
                self.assertLessEqual((BUTTON_FAULT_V - MEGA_VCC) ** 2 / rs, RES_W, "%s overheats at 24 V" % ser[0])

    def test_b39_on_board_buttons_and_dip_switch(self):
        """§8: VOL+ and VOL- have a 10k pull-up to the Mega's 5V, 100 nF and a switch to GND
        (no cable, so no series resistor or clamp); the DIP positions go straight to GND and
        use the Mega's internal pull-ups."""
        b = self.b
        m5 = mega_power_net(b, "5V")
        for mpin in ("D25", "D26"):
            with self.subTest(pin=mpin):
                n = mega_net(b, mpin)
                rest = b.solid(n, *mega_refs(b))
                pus = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, n) == m5]
                caps = [r for r, q in rest if b.kind(r) == "capacitor" and other_end(b, r, n) == GND]
                sws = [r for r, q in rest if b.kind(r) == "tactile_switch" and other_end(b, r, n) == GND]
                self.assertTrue(len(rest) == 3 and len(pus) == 1 and len(caps) == 1 and len(sws) == 1,
                                "Mega %s (%s) needs a pull-up, a capacitor and a switch to GND; it has %s" % (mpin, n, show(rest)))
                self.assertLessEqual(self.ohms(pus[0]), 50e3, "%s pull-up" % pus[0])
        for mpin in ("D35", "D36", "D37", "D38"):
            with self.subTest(pin=mpin):
                n = mega_net(b, mpin)
                rest = b.solid(n, *mega_refs(b))
                self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "dip_switch",
                                "Mega %s (%s) must go to one DIP position only; it goes to %s" % (mpin, n, show(rest)))
                r, q = rest[0]
                other = b.net(r, q[:-1] + ("B" if q.endswith("A") else "A"))
                self.assertEqual(other, GND, "%s position %s must switch to GND, not %s" % (r, q[:-1], other))

    def test_b40_button_pin_beside_ground(self):
        """§1: J4 keeps B.5's pin order (button pin next to ground), so a slipped wire can only
        'press the button'; J8 is button and ground."""
        b = self.b
        self.assertEqual(b.net("J4", "3"), GND, "J4 pin 3 (beside the button pin 4) must be GND")
        self.assertEqual(b.net("J8", "2"), GND, "J8 pin 2 must be GND")


class B9_RingsPolarityAndSanity(WiringCase):

    def test_b41_ring_data_through_the_5v_buffer(self):
        """§8.1, §12, PINS.md request 3: D22-D24 go straight to the 74AHCT125 on our +5V (not the
        Mega's 5V, so USB alone cannot back-power the rings), each with a 10k pull-down; each
        buffer output goes through a series resistor at the cable's source (tau = R x 215 pF
        < 0.2 us) to the ring connector's data pin; the connectors' pin 1 is the buffer's rail."""
        b = self.b
        buf = one([r for r in buffers(b) if mega_net(b, "D22") in b.pins(r).values()], "ring buffer")
        vcc = b.need(buf, "VCC")
        self.assertNotEqual(vcc, mega_power_net(b, "5V"), "%s must not run from the Mega's 5V" % buf)
        self.assertEqual(len(regs_feeding(b, vcc)), 1, "%s's VCC (%s) must be a regulator output" % (buf, vcc))
        for mpin, conn, cpin in RING_PINS:
            with self.subTest(pin=mpin):
                m = mega_net(b, mpin)
                rest = b.solid(m, *mega_refs(b))
                ins = [(r, q) for r, q in rest if r == buf and q.endswith("A")]
                pds = [r for r, q in rest if b.kind(r) == "resistor" and other_end(b, r, m) == GND]
                self.assertTrue(len(rest) == 2 and len(ins) == 1 and len(pds) == 1,
                                "Mega %s (%s) needs the buffer input and a pull-down; it has %s" % (mpin, m, show(rest)))
                self.assertLessEqual(self.ohms(pds[0]), RING_PULLDOWN_MAX, "%s pull-down" % pds[0])
                ch = [c for c in AHCT_CHANNELS if c[0] == ins[0][1]][0]
                self.assertIn(b.net(buf, ch[2]), grounds(b), "%s %s must be enabled" % (buf, ch[2]))
                y = b.need(buf, ch[1])
                rest_y = b.solid(y, buf)
                self.assertTrue(len(rest_y) == 1 and b.kind(rest_y[0][0]) == "resistor",
                                "%s %s (%s) needs one series resistor; it has %s" % (buf, ch[1], y, show(rest_y)))
                rs = rest_y[0][0]
                self.assertLessEqual(self.ohms(rs) * RING_CABLE_C, RING_TAU_MAX, "%s too large" % rs)
                self.assertGreaterEqual(self.ohms(rs), 100.0, "%s too small to be a source resistor" % rs)
                out = other_end(b, rs, y)
                self.assertEqual(out, b.net(conn, cpin), "%s must reach %s pin %s" % (rs, conn, cpin))
                self.assertEqual(sorted(b.solid(out)), sorted([(rs, "1" if b.net(rs, "1") == out else "2"), (conn, cpin)]),
                                 "ring data net %s touches %s" % (out, show(b.solid(out))))
        for conn in ("J4", "J5", "J6"):
            self.assertEqual(b.net(conn, "1"), vcc, "%s pin 1 must be the buffer's rail" % conn)
        for conn in ("J5", "J6"):
            self.assertEqual(b.net(conn, "3"), GND, "%s pin 3 must be GND" % conn)

    def test_b42_capacitor_polarity_and_ratings(self):
        """§2.1, §3.1, §4.1, §5.1, §13: every electrolytic has its minus on a return and its plus
        on a rail, and every capacitor from a rail to a return is rated for the rail's worst
        voltage: SETUP output 16.82 V (trip maximum), UV_12V 26.4 V (§11 rows 19, 41), the inputs
        and the fridge 26.4 V, 8 V rail 8.4 V, 5 V rails 5.2 V."""
        b = self.b
        rets, w = returns(b), worst_volts(b)
        for r in b.of_kind("capacitor", "capacitor_polarised"):
            n1, n2 = ends(b, r)
            with self.subTest(part=r):
                if b.kind(r) == "capacitor_polarised":
                    self.assertIn(n2, rets, "%s's minus (%s) must be on a return" % (r, n2))
                    self.assertNotIn(n1, rets, "%s's plus (%s) is on a return: reversed" % (r, n1))
                rail = n1 if n2 in rets else (n2 if n1 in rets else None)
                if rail is None or rail not in w:
                    continue
                self.assertGreaterEqual(self.rating(r), w[rail], "%s on %s (up to %.2f V)" % (r, rail, w[rail]))

    def test_b43_reversed_plug_on_each_input_reaches_nothing_behind_its_guard(self):
        """§2.4, §11 rows 2, 4, 6, 8, 10, 12, 14, 17: with a plug reversed, current flows from
        the returns through body diodes, diodes, small resistors and reverse-fed loads; it must
        not reach the jack's centre. Positive control: with the guard's output FET conducting,
        it does (so the FET is what blocks)."""
        b = self.b
        rets = sorted(returns(b))
        for name, jack in INPUT_JACKS:
            with self.subTest(input=name):
                g = guard(b, jack)
                seen = search(build(b, REVERSE_WITH_LOADS), rets)
                self.no_path(seen, g.centre, "%s reversed: current flows" % name)
                leak = search(build(b, REVERSE_WITH_LOADS, only=[g.qout]), rets)
                self.assertIn(g.centre, leak, "%s: positive control failed (the output FET %s is not what blocks)"
                              % (name, g.qout))

    def test_b44_indicator_leds(self):
        """§3.1 LED1, §4.1 LED2, §5.1 LED3: each LED is fed through one resistor from a rail and
        returns to that rail's own return; current under 10 mA and resistor within 0.25 W at the
        rail's worst voltage (§4.1 R11: 24 V pushed into UV OUT, 4.7 mA, 100 mW)."""
        b = self.b
        w = worst_volts(b)
        for led in b.of_kind("led"):
            with self.subTest(led=led):
                a = b.need(led, "A")
                rest = b.solid(a, led)
                self.assertTrue(len(rest) == 1 and b.kind(rest[0][0]) == "resistor",
                                "%s's anode (%s) needs one resistor only; it has %s" % (led, a, show(rest)))
                r = rest[0][0]
                rail = other_end(b, r, a)
                self.assertIn(rail, w, "%s is fed from %s, which is not a rail" % (led, rail))
                minus = set(b.need(c, "2") for c in b.of_kind("capacitor_polarised") if b.net(c, "1") == rail)
                want = minus if minus else {GND}
                self.assertIn(b.need(led, "K"), want, "%s must return to %s's own return %s" % (led, rail, sorted(want)))
                amps = (w[rail] - LED_VF) / self.ohms(r)
                self.assertLessEqual(amps, LED_I_MAX, "%s: %.1f mA" % (led, amps * 1e3))
                self.assertLessEqual(amps ** 2 * self.ohms(r), RES_W, "%s overheats" % r)

    def test_b45_ic_inputs_and_supplies_never_float(self):
        """§7.4, §8.1: the buffers' enables tied to GND and unused inputs grounded; §4.4: the
        driver's enables, inputs and supply connected; the LM74502s connected except pin 3."""
        b = self.b
        for buf in buffers(b):
            for k in ("VCC", "GND", "1A", "2A", "3A", "4A", "OE_1", "OE_4", "OE_10", "OE_13"):
                with self.subTest(pin="%s.%s" % (buf, k)):
                    b.need(buf, k)
            self.assertEqual(b.need(buf, "GND"), GND)
        u7 = driver(b)
        for k in ("ENA", "ENB", "INA", "INB", "VDD", "GND", "OUTA", "OUTB"):
            with self.subTest(pin="%s.%s" % (u7, k)):
                b.need(u7, k)
        for c in controllers(b):
            for k in LM_KEYS:
                if k != "NC":
                    with self.subTest(pin="%s.%s" % (c, k)):
                        b.need(c, k)

    def test_b46_net_sanity(self):
        """Sanity check, not from a decisions.md section: no net with a single pin; every MOSFET,
        diode, LED and regulator pin connected."""
        b = self.b
        lonely = sorted(n for n, m in b.nets().items() if len(m) < 2)
        self.assertEqual(lonely, [], "nets with only one pin: %s" % ", ".join("%s (%s)" % (n, show(b.members(n))) for n in lonely))
        for r in b.of_kind("nmos", "diode", "led", "regulator"):
            for k in b.pins(r):
                with self.subTest(pin="%s.%s" % (r, k)):
                    b.need(r, k)


# =============================================================================
# What the file prints before the checks
# =============================================================================

def print_declarations():
    w = sys.stderr.write
    w("Figures used by layer B (decisions.md section, or ASSUMED):\n")
    w("  supplies: S24 at most 26.4 V (s11, +10 % assumed there); S12 at most 12.24 V; the 9 V adapter's clamp 12.6 V (s2.2)\n")
    w("  LM74502 OV: rise %.3f-%.3f V, fall >= %.3f V, leakage 110 nA; dividers 1 %% + 100 ppm/K x 35 K = 1.35 %% (s2.2)\n"
      % (OV_RISE[0], OV_RISE[1], OV_FALL_MIN))
    w("  inrush: I_GATE 77 uA; the Mega's own input capacitor about 47 uF (s2.1, 'not stated'); limits 1 / 1.5 / 1 A (s13)\n")
    w("  U7: VIH 2.3 V, start threshold >= 3.7 V; D7 leakage 2.9 mA at 60 C (s2.4, s4.4)\n")
    w("  buttons: 24 V on the wire, BAT85 <= 0.40 V at 10 mA, leakage 20 uA warm (s8); clamp <= 5 mA (s13)\n")
    w("  sound board: 100k pull-up to 3.3 V; AHCT VIH 2.0 V, VIL 0.8 V, 1 uA input leakage (s7.4)\n")
    w("  ASSUMED: the Mega's own 5 V at most 5.5 V; a Mega pin loaded to at most 20 mA; an indicator LED at most 10 mA;\n")
    w("           a 0.25 V margin kept on the U6 input holders; a button's LOW under 0.5 V\n")
    w("Allowed on purpose:\n")
    w("  RX straight on D18 and VIN on its own 5 V rail (s7.2); the DIP switch with no pull-up on the board (s8);\n")
    w("  J18 with every pin unconnected (s9.1); the barrel jacks' switch keys present and null (PINKEYS.md)\n")
    w("  J2, J3 part OPEN: GlobTek JACK-C or JACK-L (J2 also PJ-063AH); F2 7.5 A or 10 A; C24 25 V or 50 V (s17.1)\n\n")


def layer_counts():
    counts = collections.Counter()
    for name, obj in sorted(globals().items()):
        if isinstance(obj, type) and issubclass(obj, unittest.TestCase) and name[:1] in "ABS" \
                and (name[1:2].isdigit() or name[1:2] == "_"):
            counts[name[0]] += len([m for m in dir(obj) if m.startswith("test_")])
    return counts["A"], counts["B"], counts["S"]


if __name__ == "__main__":
    if not os.path.isfile(netlist_path()):
        sys.stderr.write("\nNETLIST FILE MISSING: %s\nNothing was checked. Write the wiring list there, or set "
                         "the NETLIST environment variable to its path.\n\n" % netlist_path())
        sys.exit(2)
    try:
        Board(raw_netlist())
    except NetlistProblem as exc:
        sys.stderr.write("\n%s\nNothing was checked.\n\n" % exc)
        sys.exit(2)
    sys.stderr.write("Checking %s\n" % netlist_path())
    a, bb, s = layer_counts()
    sys.stderr.write("Layer A (tables): %d checks. Layer B (reasoning): %d checks. Self-checks: %d.\n\n" % (a, bb, s))
    print_declarations()
    unittest.main()
