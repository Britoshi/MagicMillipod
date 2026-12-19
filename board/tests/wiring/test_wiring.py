#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent wiring checks for the MagicMillipod carrier board, revision B.5.

Written from design/decisions.md alone, WITHOUT looking at the wiring list it
checks (design/netlist.json), so that a slip in the wiring list is not copied
into its own test.

Run (Python 3 standard library only):

    python3 -I tests/wiring/test_wiring.py            # checks design/netlist.json
    NETLIST=/some/other.json python3 -I tests/wiring/test_wiring.py

Three groups of test classes, told apart by the first letter of the class name:

  S...  self-checks of this file (value parser, its own tables). Never read the netlist.
  A...  LAYER A, table checks: decisions.md section 2 repeated pin by pin.
  B...  LAYER B, reasoning checks: electrical properties worked out from a
        small graph model of the netlist. They do not look pins up in the
        section 2 tables; they follow the copper.

mutants.py (same folder) proves the checks bite: it breaks the netlist in
memory, one fault at a time, and shows which check caught each fault.
"""
import collections
import itertools
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_NETLIST = os.path.join(ROOT, "design", "netlist.json")

GND = "GND"
V3 = "+3V3"
V5 = "+5V"
V12 = "+12V"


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
    """Used by mutants.py: check this dict instead of the file. None = back to the file."""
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
                "NETLIST FILE MISSING: %s\n"
                "Nothing was checked. Write the wiring list there, or point the "
                "NETLIST environment variable at it." % path)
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


class Board(object):
    """Thin, forgiving view of the netlist. Every lookup failure is a NetlistProblem."""

    def __init__(self, data):
        if not isinstance(data, dict):
            raise NetlistProblem("the netlist's top level is not a JSON object")
        parts = data.get("parts")
        if not isinstance(parts, dict):
            raise NetlistProblem('the netlist has no "parts" object')
        self.data = data
        self.parts = parts
        self._nets = None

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

    def pins(self, ref):
        pins = self.part(ref).get("pins")
        if pins is None:
            return {}
        if not isinstance(pins, dict):
            raise NetlistProblem('part %s: "pins" is not a JSON object' % ref)
        return pins

    def net(self, ref, pin):
        """Net on a pin (None when the pin is explicitly not connected)."""
        pins = self.pins(ref)
        if pin not in pins:
            raise NetlistProblem("part %s has no pin %r (it has: %s)"
                                 % (ref, pin, ", ".join(sorted(map(str, pins))) or "none"))
        n = pins[pin]
        if n is not None and not isinstance(n, str):
            raise NetlistProblem("part %s pin %s: net is neither text nor null" % (ref, pin))
        return n

    def need(self, ref, pin):
        """Net on a pin that must be connected."""
        n = self.net(ref, pin)
        if n is None:
            raise NetlistProblem("%s pin %s is not connected (null)" % (ref, pin))
        return n

    def on_board(self, ref):
        """False for a part marked "fitted": false, which is then electrically absent.

        Connectors, solder-jumper pads, test points and holes are copper or
        holes in the board itself, so they count whether or not anything is
        soldered there (J9 is "not fitted" but its pads are still wired)."""
        p = self.parts.get(ref)
        if not isinstance(p, dict):
            return False
        return p.get("fitted") is not False or p.get("kind") in ALWAYS_THERE or is_link(ref, p)

    def links(self):
        """Wire links (W1): two holes joined by a wire only when someone fits it."""
        return sorted(r for r, p in self.parts.items() if isinstance(p, dict) and is_link(r, p))

    def of_kind(self, *kinds):
        """Parts of these kinds that are actually on the board (see on_board)."""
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

    def kinds_on(self, net):
        return [(ref, pin, self.kind(ref)) for ref, pin in self.members(net)]


ALWAYS_THERE = ("connector", "jumper2", "jumper3", "testpoint", "hole")

# decisions.md 2.6 calls W1 a "wire link"; the wiring list may call its kind
# "link" or "jumper". A 2-pad jumper whose reference starts with W is taken
# as a wire link as well, so a different spelling of the kind does not change
# what the reasoning checks see.
LINK_KINDS = ("link", "jumper", "wire_link", "wirelink", "wire")


def is_link(ref, part):
    kind = part.get("kind")
    return kind in LINK_KINDS or (kind == "jumper2" and str(ref).upper().startswith("W"))


def link_closed(part):
    """Is this wire link (or 2-pad jumper) closed on a board built the default way?

    Open when the part is marked "fitted": false, or when its "default" says
    open / not fitted / empty. Closed when "default" says closed / bridged /
    fitted. With no "default" at all it is closed exactly when it is fitted."""
    if part.get("fitted") is False:
        return False
    word = re.sub(r"[^A-Z]", "", str(part.get("default") or "").upper())
    if not word:
        return part.get("fitted") is True
    if "OPEN" in word or "NOT" in word or "UNFIT" in word or "EMPTY" in word or word in ("OFF", "NONE", "NO"):
        return False
    if "CLOSE" in word or "BRIDG" in word or "FIT" in word or "SHORT" in word or "LINK" in word or word in ("ON", "YES"):
        return True
    return None     # unreadable: the checks say so


def show(members):
    return ", ".join("%s.%s" % (r, p) for r, p in sorted(members)) or "nothing"


# =============================================================================
# Reading values out of free text
# =============================================================================

_R_RE = re.compile(
    r"^(\d+(?:\.\d+)?)\s*(meg|Meg|MEG|[kKmMrR])?(\d+)?\s*"
    r"(?:[oO][hH][mM][sS]?|Ω|Ω)?(?![A-Za-z0-9])")
_R_SCALE = {None: 1.0, "r": 1.0, "R": 1.0, "k": 1e3, "K": 1e3,
            "M": 1e6, "meg": 1e6, "Meg": 1e6, "MEG": 1e6, "m": 1e-3}


def parse_resistance(text):
    """'10k', '10K', '10 kΩ', '4k7', '330R', '330 ohm', '330' -> ohms. None if unreadable."""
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
    """'100 nF', '0.1uF', '100n', '470 uF 35V', '1000µF', '4u7' -> farads. None if unreadable."""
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


def all_voltages(text):
    """Every 'NN V' in the text, in order."""
    return [float(v) for v in _V_RE.findall(str(text or "").replace(",", "."))]


_ZENER_PARTS = {"1N5242": 12.0, "1N4742": 12.0, "1N759": 12.0, "1N963": 12.0, "1N6002": 12.0}


def parse_zener(text):
    """Zener voltage from '12V zener 0.5W', 'BZX55C12', 'BZX79-C12', '1N5242B'."""
    v = parse_voltage(text)
    if v is not None:
        return v
    up = str(text or "").upper()
    m = re.search(r"BZ[XVT]\d+[A-Z]?-?[BC](\d+)(?:V(\d+))?", up)
    if m:
        return float(m.group(1) + ("." + m.group(2) if m.group(2) else ""))
    for name, volts in _ZENER_PARTS.items():
        if name in up:
            return volts
    return None


def squash(text):
    """Upper-case with everything but letters and digits removed: '74AHCT-125 N' -> '74AHCT125N'."""
    return re.sub(r"[^A-Z0-9]", "", str(text or "").upper())


def label_key(text):
    return " ".join(str(text or "").upper().split())


def close(a, b, tol=0.011):
    return a is not None and b is not None and abs(a - b) <= tol * abs(b)


def jumper3_side(default):
    """Which side a 3-pad jumper's 'default' text means: 'A', 'B', or None if unclear.

    decisions.md does not fix the wording, so the sensible spellings are accepted:
    'B', 'b', 'C-B', 'B-C', 'MIX', 'mix side', 'AUD_MIX', 'bridged to B' ... and
    'A', 'A-C', 'direct', 'stereo', 'AUD_L', 'AUD_R' for the other side.
    """
    s = str(default or "").upper()
    if "MIX" in s:
        return "B"
    if "DIRECT" in s or "STEREO" in s or "AUD_L" in s or "AUD_R" in s:
        return "A"
    bare = re.sub(r"[^A-Z]", "", s)
    if bare in ("CB", "BC"):
        return "B"
    if bare in ("CA", "AC"):
        return "A"
    letters = set(re.findall(r"(?<![A-Z])[ABC](?![A-Z])", s))
    if "B" in letters and "A" not in letters:
        return "B"
    if "A" in letters and "B" not in letters:
        return "A"
    return None


# =============================================================================
# The graph model used by layer B
# =============================================================================

El = collections.namedtuple("El", "ref label type a b x")

# External things that are plugged into the board and matter when a supply is
# reversed: each is a load from a ground pin to a supply pin of one connector.
EXTERNAL_LOADS = [("J2", "2", "1", "amplifier on J2"),
                  ("J5", "3", "1", "light ring on J5"),
                  ("J6", "3", "1", "light ring on J6"),
                  ("J4", "3", "1", "button light on J4")]


def elements(b):
    """Every two-terminal conduction element in the netlist.

    type   a -> b means
    R      resistor (x = ohms, or None when the value cannot be read)
    FUSE   fuse
    JUMPER solder jumper position (x = True when bridged by default)
    LINK   wire link such as W1 (x = True when fitted by default). Unlike a
           solder jumper it is NOT assumed closed: every search takes it as
           the board is built, unless the search names LINK itself.
    SWITCH tactile switch or one DIP position
    DIODE  diode, zener or LED, a = anode, b = cathode
    BODY   MOSFET body diode, a = its anode, b = its cathode
           (N-channel: source -> drain. P-channel: drain -> source.)
    CHANNEL MOSFET drain-source channel
    CAP    ordinary capacitor
    ECAP   electrolytic, a = minus, b = plus (the direction it conducts when reversed)
    REG    regulator, a = VIN, b = VOUT
    LOAD   something that conducts from a ground pin (a) to a supply pin (b)
           when the supply is the wrong way round: regulator, logic chip, module,
           or a device plugged into a connector
    """
    out = []
    for ref in sorted(b.parts):
        p = b.parts[ref]
        if not isinstance(p, dict) or not isinstance(p.get("pins"), dict) or not b.on_board(ref):
            continue
        k = p.get("kind")
        g = p["pins"].get
        if is_link(ref, p):
            out.append(El(ref, ref + " (wire link)", "LINK", g("1"), g("2"), bool(link_closed(p))))
        elif k == "resistor":
            out.append(El(ref, ref, "R", g("1"), g("2"), parse_resistance(p.get("value"))))
        elif k == "fuse":
            out.append(El(ref, ref, "FUSE", g("1"), g("2"), None))
        elif k == "jumper2":
            closed = str(p.get("default", "")).strip().lower() == "closed"
            out.append(El(ref, ref, "JUMPER", g("1"), g("2"), closed))
        elif k == "jumper3":
            side = jumper3_side(p.get("default"))
            out.append(El(ref, ref + " (A side)", "JUMPER", g("A"), g("C"), side == "A"))
            out.append(El(ref, ref + " (B side)", "JUMPER", g("B"), g("C"), side == "B"))
        elif k == "tactile_switch":
            out.append(El(ref, ref, "SWITCH", g("1"), g("2"), None))
        elif k == "dip_switch":
            for name in sorted(p["pins"]):
                if str(name).endswith("A"):
                    out.append(El(ref, "%s position %s" % (ref, str(name)[:-1]), "SWITCH",
                                  g(name), g(str(name)[:-1] + "B"), None))
        elif k in ("diode", "zener", "led"):
            out.append(El(ref, ref, "DIODE", g("A"), g("K"), k))
        elif k == "pmos":
            out.append(El(ref, ref + " body diode", "BODY", g("D"), g("S"), k))
            out.append(El(ref, ref + " channel", "CHANNEL", g("D"), g("S"), k))
        elif k == "nmos":
            out.append(El(ref, ref + " body diode", "BODY", g("S"), g("D"), k))
            out.append(El(ref, ref + " channel", "CHANNEL", g("D"), g("S"), k))
        elif k == "capacitor":
            out.append(El(ref, ref, "CAP", g("1"), g("2"), None))
        elif k == "capacitor_polarised":
            out.append(El(ref, ref + " (electrolytic, backwards)", "ECAP", g("-"), g("+"), None))
        elif k == "regulator":
            out.append(El(ref, ref, "REG", g("VIN"), g("VOUT"), None))
            out.append(El(ref, ref + " (reverse-fed)", "LOAD", g("GND"), g("VIN"), None))
            out.append(El(ref, ref + " (reverse-fed)", "LOAD", g("GND"), g("VOUT"), None))
        elif k == "ic":
            out.append(El(ref, ref + " (reverse-fed)", "LOAD", g("7"), g("14"), None))
        elif k == "module":
            gnds = [n for n in sorted(p["pins"]) if str(n).startswith("GND")]
            for sup in ("VIN", "VSYS"):
                if gnds and sup in p["pins"]:
                    out.append(El(ref, ref + " (reverse-fed)", "LOAD", g(gnds[0]), g(sup), None))
    for ref, pin_gnd, pin_sup, what in EXTERNAL_LOADS:
        p = b.parts.get(ref)
        if isinstance(p, dict) and isinstance(p.get("pins"), dict):
            out.append(El(ref, what, "LOAD", p["pins"].get(pin_gnd), p["pins"].get(pin_sup), None))
    return [e for e in out if isinstance(e.a, str) and isinstance(e.b, str)]


def AS_BUILT(e):
    """Rule for wire links: conduct only when the link is fitted by default."""
    return "both" if e.x else None


def build(b, rules, skip=()):
    """Adjacency map net -> [(net, label)].

    rules: element type -> 'both' | 'fwd' (a to b) | None, or a function of the
    element returning one of those. Types not named are left open, except a
    wire LINK, which is taken as fitted or not fitted by default.
    """
    adj = collections.defaultdict(list)
    for e in elements(b):
        if e.ref in skip:
            continue
        mode = rules.get(e.type, AS_BUILT if e.type == "LINK" else None)
        if callable(mode):
            mode = mode(e)
        if not mode:
            continue
        adj[e.a].append((e.b, e.label))
        if mode == "both":
            adj[e.b].append((e.a, e.label))
    return adj


def search(adj, starts, stop=()):
    """Breadth-first search. Returns net -> (previous net, label) for every net reached.

    Nets in `stop` are reached but not walked through (a stiff rail does not
    pass a signal on)."""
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
    """Human-readable path to `net` out of a search() result."""
    steps = []
    while seen.get(net) is not None:
        prev, label = seen[net]
        steps.append("-[%s]-> %s" % (label, net))
        net = prev
    return " ".join([net] + steps[::-1])


def below(limit):
    """Rule for resistors: conduct when smaller than `limit` ohms or unreadable (worst case)."""
    return lambda e: "both" if (e.x is None or e.x < limit) else None


# Anything that passes DC, either way round. Used to ask "are these two places
# connected by parts at all".
DC_ANY = {"R": "both", "FUSE": "both", "JUMPER": "both", "SWITCH": "both",
          "DIODE": "both", "CHANNEL": "both", "REG": "both"}

# A wire, or as good as one: no resistor of 1k or more in the way.
UNPROTECTED = {"R": below(1000.0), "FUSE": "both", "JUMPER": "both", "SWITCH": "both"}

# The reverse-plug model the task asked for: diodes, zeners (forward), the LED
# and MOSFET body diodes are one-way; resistors under 1k and the fuse are
# two-way; MOSFET channels are OPEN; jumpers and switches closed (worst case).
REVERSE = {"R": below(1000.0), "FUSE": "both", "JUMPER": "both", "SWITCH": "both",
           "DIODE": "fwd", "BODY": "fwd"}
# The same, plus the parts that conduct (and die) when their rail goes negative.
REVERSE_WITH_LOADS = dict(REVERSE, ECAP="fwd", LOAD="fwd")

# Normal polarity, every MOSFET fully on, every switch and jumper closed.
EVERYTHING_ON = {"R": below(100.0), "FUSE": "both", "JUMPER": "both", "SWITCH": "both",
                 "DIODE": "fwd", "BODY": "fwd", "CHANNEL": "both"}

# Power flowing the way it should.
POWER_FORWARD = {"FUSE": "both", "DIODE": "fwd", "BODY": "fwd", "CHANNEL": "both", "REG": "fwd"}


def resistors_on(b, net):
    """[(ref, ohms, net at the other end)] for every resistor touching `net`."""
    out = []
    for ref in b.of_kind("resistor"):
        pins = b.pins(ref)
        n1, n2 = pins.get("1"), pins.get("2")
        if n1 == net:
            out.append((ref, parse_resistance(b.value(ref)), n2))
        elif n2 == net:
            out.append((ref, parse_resistance(b.value(ref)), n1))
    return out


def bleeders(b, rail):
    """[(ref, ohms)] for every fitted resistor wired straight from `rail` to ground.

    Only a resistor with one end on the rail and the other on GND counts. A
    path that goes on through an LED, a diode, a MOSFET, a chip or a module
    stops conducting below that part's threshold voltage, so it cannot hold a
    dead rail near 0 V; a path to another rail feeds the dead rail instead of
    draining it."""
    return [(ref, ohms) for ref, ohms, other in resistors_on(b, rail) if other == GND]


def uv_branch(b):
    """The UV branch, found by following the copper back from UV OUT (J7).

    Returns a dict:
      lamp_p  net on J7 pin 1, the jack's centre (lamp plus)
      lamp_n  net on J7 pin 2, the jack's sleeve (lamp minus)
      guard   the one P-MOSFET whose source is on lamp_p (Q3)
      behind  that guard's drain net, between the fuse and the guard
      fuse    the one fuse with an end on `behind` (F2)
      inp     the fuse's other end (decisions.md: the 12 V input VIN_RAW)
      switch  the one N-MOSFET whose drain is on lamp_n (Q2)
    A missing or doubled piece is a NetlistProblem, so the calling check fails."""
    lamp_p, lamp_n = b.need("J7", "1"), b.need("J7", "2")
    guards = [q for q in b.of_kind("pmos") if b.net(q, "S") == lamp_p]
    if len(guards) != 1:
        raise NetlistProblem("UV OUT centre pin (J7 pin 1, %s) must come from exactly one P-MOSFET source, found %s"
                             % (lamp_p, guards or "none"))
    behind = b.need(guards[0], "D")
    fuses = [f for f in b.of_kind("fuse") if behind in (b.net(f, "1"), b.net(f, "2"))]
    if len(fuses) != 1:
        raise NetlistProblem("the UV guard %s's drain (%s) must be fed through exactly one fuse, found %s"
                             % (guards[0], behind, fuses or "none"))
    ends = [b.net(fuses[0], "1"), b.net(fuses[0], "2")]
    inp = [n for n in ends if n != behind]
    if len(inp) != 1 or inp[0] is None:
        raise NetlistProblem("the UV fuse %s has both ends on %s, or one end open" % (fuses[0], behind))
    switches = [q for q in b.of_kind("nmos") if b.net(q, "D") == lamp_n]
    if len(switches) != 1:
        raise NetlistProblem("UV OUT sleeve (J7 pin 2, %s) must go to exactly one N-MOSFET drain, found %s"
                             % (lamp_n, switches or "none"))
    return dict(lamp_p=lamp_p, lamp_n=lamp_n, guard=guards[0], behind=behind, fuse=fuses[0], inp=inp[0],
                switch=switches[0])


def gpios(b):
    """[(pin name, net)] for every connected Pico GPIO."""
    return sorted(((pin, n) for pin, n in b.pins("U1").items()
                   if re.match(r"^GP\d+$", str(pin)) and isinstance(n, str)),
                  key=lambda t: int(t[0][2:]))


def clamp_type(text):
    """Which allowed clamp-diode type a value text names ('BAT85 DO-35' -> 'BAT85'), or None."""
    name = squash(text)
    for kind in sorted(CLAMP_DIODES):
        if kind in name:
            return kind
    return None


def clamp_drop(kind, amps):
    """Largest forward drop of an allowed clamp diode at `amps`; None beyond the maker's figures."""
    for limit, volts in CLAMP_DIODES[kind]["vf"]:
        if amps <= limit:
            return volts
    return None


def miswire(b, ref, pin, gp, volts):
    """A cable fault puts `volts` on connector pin ref.pin, which leads to Pico pin gp.

    Works out where the Pico pin settles and where the fault current goes:
      series   the series resistor (None when there is none)
      clamp    the clamp diode from the pin to +3V3 (None when there is none)
      pin_v    volts on the Pico pin, at worst
      pin_v_low  the same at best (differs from pin_v only when nothing clamps the pin)
      pin_a    amps into the Pico pin's own protection diode, at worst
      rail_a   amps pushed into the +3V3 rail
      problems plain sentences; empty when the fault is survivable
    """
    ext, pin_net, rail = b.need(ref, pin), b.need("U1", gp), b.need("U1", "3V3")
    out = dict(series=None, clamp=None, pin_v=volts, pin_v_low=volts, pin_a=0.0, rail_a=0.0, problems=[])
    say = out["problems"].append
    what = "%g V on %s pin %s" % (volts, ref, pin)
    ser = [(r, o) for r, o, other in resistors_on(b, ext) if other == pin_net]
    if ext == pin_net or len(ser) != 1 or not ser[0][1] or ser[0][1] <= 0:
        say("%s reaches %s with no single, readable series resistor in the way" % (what, gp))
        return out
    name, ohms = ser[0]
    out["series"] = name
    # Where the pin would settle if nothing clamped it.
    g, i = 1.0 / ohms, volts / ohms
    for other_r, o, other in resistors_on(b, pin_net):
        if other_r == name:
            continue
        level = {GND: 0.0, rail: 3.3}.get(other)
        if level is None or not o or o <= 0:
            say("%s also ties %s to %s" % (other_r, gp, other))
            continue
        g, i = g + 1.0 / o, i + level / o
    open_v = i / g
    # A pull-up on the cable side carries current straight into +3V3 as well.
    side = sum((volts - 3.3) / o for _r, o, other in resistors_on(b, ext) if other == rail and o and o > 0)
    side = max(side, 0.0)
    clamps = [d for d in b.of_kind("diode") if b.net(d, "A") == pin_net and b.net(d, "K") == rail]
    if open_v <= 3.3:
        out["pin_v"], out["rail_a"] = open_v, side          # nothing conducts
    elif clamps:
        out["clamp"] = clamps[0]
        kind = clamp_type(b.value(clamps[0]))
        amps = (volts - 3.3) / ohms                          # upper bound: as if the clamp dropped nothing
        drop = clamp_drop(kind, amps) if kind else None
        if kind is None:
            say("clamp %s is %r, which is not an allowed low-leakage type with known figures (%s)"
                % (clamps[0], b.value(clamps[0]), ", ".join(sorted(CLAMP_DIODES))))
        elif drop is None:
            say("%s pushes %.1f mA through %s, beyond the %s figures (they stop at %g mA)"
                % (what, amps * 1000, clamps[0], kind, CLAMP_DIODES[kind]["vf"][-1][0] * 1000))
        out["pin_v"] = 3.3 + (drop if drop is not None else PAD_DIODE_VF)
        out["rail_a"] = amps + side
    elif open_v <= PICO_FAULT_V_MAX:
        out["pin_v"], out["rail_a"] = open_v, side
    else:
        # No clamp. Either the pin has a protection diode to +3V3, which then
        # takes the current and holds the pin a diode drop above the rail, or
        # it has none (a fault-tolerant pad) and the pin follows the wrong
        # voltage all the way. Voltage is judged on the second case, current
        # on the first.
        out["pin_v"] = open_v
        out["pin_v_low"] = min(open_v, 3.3 + PAD_DIODE_VF)
        out["pin_a"] = max((volts - 3.3 - PAD_DIODE_VF) / ohms, 0.0)
        out["rail_a"] = out["pin_a"] + side
    if clamps or open_v <= PICO_FAULT_V_MAX:
        out["pin_v_low"] = out["pin_v"]
    if out["pin_v"] > PICO_FAULT_V_MAX + 1e-9:
        say("%s puts %s on %s (limit %.1f V)%s"
            % (what, volts_text(out), gp, PICO_FAULT_V_MAX,
               "" if clamps else ": no clamp diode, only whatever protection the pin has of its own"))
    if out["pin_a"] > PIN_FAULT_MAX_A:
        say("%s pushes %.1f mA into %s itself through %s (limit %.0f mA)"
            % (what, out["pin_a"] * 1000, gp, name, PIN_FAULT_MAX_A * 1000))
    if out["rail_a"] >= PICO_3V3_MIN_DRAW_A:
        say("%s pushes %.1f mA into +3V3, more than the %.0f mA the Pico is sure to draw, so the rail would rise"
            % (what, out["rail_a"] * 1000, PICO_3V3_MIN_DRAW_A * 1000))
    return out


def volts_text(res):
    if abs(res["pin_v"] - res["pin_v_low"]) < 0.005:
        return "about %.2f V" % res["pin_v"]
    return "%.2f V (if the pin's own protection diode conducts) to %.2f V (if it has none)" % (res["pin_v_low"], res["pin_v"])


def miswire_line(b, ref, pin, gp, volts):
    """One printable line for the finding, and whether it is a pass."""
    res = miswire(b, ref, pin, gp, volts)
    text = ("%g V on %s pin %s: %s at %s (limit %.1f V), at most %.1f mA into the pin itself (limit %.0f mA), "
            "%.1f mA into +3V3 (limit %.0f mA); series %s, clamp %s: %s"
            % (volts, ref, pin, gp, volts_text(res), PICO_FAULT_V_MAX, res["pin_a"] * 1000, PIN_FAULT_MAX_A * 1000,
               res["rail_a"] * 1000, PICO_3V3_MIN_DRAW_A * 1000, res["series"] or "none", res["clamp"] or "none",
               "PASS" if not res["problems"] else "FAIL"))
    return text, res


def print_findings():
    """What a wrongly wired cable does at each button pin, pass or fail."""
    w = sys.stderr.write
    w("Finding: a mistaken 5 V or 12 V on a button pin (worked out from this wiring list):\n")
    try:
        for ref, pin, gp in (("J4", "4", "GP14"), ("J8", "1", "GP15")):
            for volts in MISWIRE_VOLTS:
                w("  %s\n" % miswire_line(board(), ref, pin, gp, volts)[0])
    except NetlistProblem as exc:
        w("  could not be worked out: %s\n" % exc)
    w("\n")


# The 74x125 pinout, written down here from the part's standard pinout rather
# than copied from the decisions.md table: four buffers, each (enable, input, output).
HC125_CHANNELS = (("1", "2", "3"), ("4", "5", "6"), ("10", "9", "8"), ("13", "12", "11"))
HC125_OE = tuple(c[0] for c in HC125_CHANNELS)
HC125_A = tuple(c[1] for c in HC125_CHANNELS)
HC125_Y = tuple(c[2] for c in HC125_CHANNELS)
HC125_GND, HC125_VCC = "7", "14"

# ---- Limits from decisions.md section 3 --------------------------------------
PICO_LOW_MAX = 0.8         # reads LOW below
PICO_HIGH_MIN = 2.0        # reads HIGH above
PICO_RESET_PULLDOWN = 36e3  # weak pull-down at reset, strongest (worst) end: Pico 50k..80k, Pico 2 36k..113k
FET_P_VGS_MAX = 20.0       # IRF4905
FET_P_VGS_FULL_ON = 10.0   # IRF4905 0.02 ohm is quoted at -10 V gate
FET_N_VGS_MAX = 16.0       # IRLZ44N
FET_N_VGS_FULL_ON = 4.0    # IRLZ44N 0.035 ohm is quoted at 4 V gate
SUPPLY_MAX = 24.0          # the board must survive 24 V
ZENER_WATTS = 0.5
SFX_PULLUP = 100e3         # sound board's own trigger pull-up
AHCT_OUT_MAX_A = 0.025     # 74AHCT output, absolute maximum continuous current
CAP_MARGIN = 1.2           # an electrolytic is rated 20% above the worst voltage it sees
PICO_PULL_MIN = 32e3       # internal pull-up, strongest (worst) end: Pico 50k..80k, Pico 2 32k..86k (section 3)
PICO_FAULT_V_MAX = 3.8     # absolute maximum under a wiring fault: the 3.3 V rail + 0.5 V (section 3)
E9_LEAK_A = 120e-6         # erratum RP2350-E9: a Pico 2 input can source this much (section 3)
E9_PULLDOWN_MAX = 8.2e3    # ... so a pull-down to ground must be this or less (section 3)
LOW_SPARE = 0.25           # a button's LOW, made through its series resistor, must sit this far under 0.8 V
DRIVE_LOAD_MAX_A = 0.001   # a Pico pin driving HIGH into a pull-down must source less than this
MISWIRE_VOLTS = (5.0, 12.0)   # voltages a wrongly wired cable could put on a button pin
PIN_FAULT_MAX_A = 0.002    # "a couple of milliamps": the most a wiring fault may push into a Pico pin itself
REG_IN_CAP = (10e-6, 47e-6)   # regulator datasheet: 10 to 22 uF right at its input
REG_OUT_CAP_MAX = 3300e-6     # regulator datasheet: the most ordinary capacitance it will start into
RESISTOR_TOL = 0.01        # section 2: all resistors are 1%
# Revision B.4, the bleeder on the 5 V rail (section 10).
DEAD_RAIL_V_MAX = 0.5      # section 10: with only USB power the dead 5 V rail must stay at or under this
BLEED_MAX_OHMS = 1000.0    # given by the coordinator: the path from the 5 V rail to ground is this or less
BLEED_LOAD_MAX_A = 0.015   # given by the coordinator: in normal use the bleeder takes less than this ...
RAIL_5V_HIGH = 5.2         # ... with the 5 V rail at its highest

# ---- Clamp diodes allowed on a Pico pin ---------------------------------------------
# A type that is not listed has no figures, so the checks cannot pass it.
#   vf:   largest forward drop at each current. BAT85: Vishay BAT85S datasheet
#         maximums at 25 C, as copied into design/parts_mechanical.md section 6m.
#   leak: reverse leakage ALLOWED FOR in the pressed-button budget. 20 uA is the
#         coordinator's allowance for 60 C. The datasheet itself guarantees only
#         2 uA at 25 V and 25 C; section 6m reads about 0.8 uA typical at 3 V, 60 C.
CLAMP_DIODES = {
    "BAT85": {"leak": 20e-6,
              "vf": ((0.1e-3, 0.24), (1e-3, 0.32), (10e-3, 0.40), (30e-3, 0.50), (100e-3, 0.80))},
}
# ---- ASSUMPTIONS: figures that are in neither decisions.md nor a datasheet ----------
PICO_3V3_MIN_DRAW_A = 0.015   # given by the coordinator: the Pico always draws at least this from +3V3
# Given by the coordinator, not read from a datasheet by the author of these
# checks: the most the diode feeding VSYS (D3) leaks backwards into the dead
# 5 V rail while the Pico runs from its USB socket.
RAIL_LEAK_A = 0.001
# From memory, by the author of these checks. Used only where a pin has NO clamp
# diode, to bound the current into the pin IF the pin has a protection diode to
# its 3.3 V supply. GP0 to GP25 are "fault tolerant" pads and may have none, in
# which case the pin simply follows the wrong voltage. Both cases are worked out.
PAD_DIODE_VF = 0.6

# ---- Declared exceptions (printed when this file is run) ----------------------
# Pico pins that reach an off-board connector with NO series resistor, on purpose.
DIRECT_GPIO_CONNECTOR_PINS = {
    ("J9", "4"): "GP0", ("J9", "5"): "GP1", ("J9", "6"): "GP12",
    ("J9", "7"): "GP13", ("J9", "8"): "GP21", ("J9", "9"): "GP22",  # spare header, not fitted
}
# Switch inputs with no pull-up resistor on the board: the code must turn on the
# Pico's own pull-up for these.
INTERNAL_PULLUP_GPIOS = ("GP6", "GP7", "GP8", "GP9", "GP15")
# Checks that FAIL on the design as decisions.md describes it. They would be
# design findings, not slips in the wiring list. mutants.py accepts exactly
# these. Revision B.3 fixed the one there was (the staff plug), so: none.
KNOWN_DESIGN_FINDINGS = ()
# Nets that are allowed to have only one pin. Counted from decisions.md: none.
INTENDED_SINGLE_PIN_NETS = ()
# Connector pins that are allowed to be left unconnected.
INTENDED_OPEN_CONNECTOR_PINS = (("J1", "3"), ("J7", "3"))   # the switch contacts of the two barrel jacks
# Connectors that must NOT carry ground, and why.
NO_GROUND_CONNECTORS = collections.OrderedDict((
    ("J10", "the bridged speaker pair"),
    ("J11", "the bridged speaker pair"),
    # B.5: UV OUT is a DC jack whose sleeve is the lamp's switched minus (Q2's
    # drain). On ground the lamp would sit across 12 V at full and could not be dimmed.
    ("J7", "UV OUT, whose sleeve is the lamp's switched minus"),
))


def print_declarations():
    w = sys.stderr.write
    w("Declared exceptions used by the checks (from decisions.md):\n")
    w("  nets allowed to have a single pin: %s\n"
      % (", ".join(INTENDED_SINGLE_PIN_NETS) or "(none)"))
    w("  Pico pins allowed straight onto an off-board connector, no series resistor: %s\n"
      % ", ".join("%s on %s.%s" % (gp, r, p)
                  for (r, p), gp in sorted(DIRECT_GPIO_CONNECTOR_PINS.items())))
    w("  switch inputs relying on the Pico's internal pull-up (no resistor on the board): %s\n"
      % ", ".join(INTERNAL_PULLUP_GPIOS))
    w("  connector pins allowed to be unconnected: %s\n"
      % ", ".join("%s.%s" % rp for rp in INTENDED_OPEN_CONNECTOR_PINS))
    w("  connectors that must not carry ground: %s\n" % ", ".join(NO_GROUND_CONNECTORS))
    w("Figures used for the button inputs:\n")
    w("  internal pull-up at its strongest %.0fk, reset pull-down at its strongest %.0fk, input leakage %.0f uA "
      "(decisions.md section 3; parts_mechanical.md sections 7 and 8)\n"
      % (PICO_PULL_MIN / 1000, PICO_RESET_PULLDOWN / 1000, E9_LEAK_A * 1e6))
    for name, d in sorted(CLAMP_DIODES.items()):
        w("  %s clamp diode: drops at most %s (datasheet, parts_mechanical.md 6m); %.0f uA of leakage allowed "
          "for (the coordinator's allowance, above the datasheet's figures)\n"
          % (name, ", ".join("%.2f V at %g mA" % (v, a * 1000) for a, v in d["vf"]), d["leak"] * 1e6))
    w("  ASSUMED, given by the coordinator: the Pico always draws at least %.0f mA from +3V3\n"
      % (PICO_3V3_MIN_DRAW_A * 1000))
    w("  ASSUMED, from memory: IF a Pico pin has a protection diode to +3V3, it drops about %.1f V\n" % PAD_DIODE_VF)
    w("Figures used for the 5 V bleeder: dead rail at most %.1f V (decisions.md section 10); resistors %.0f%% "
      "(section 2)\n" % (DEAD_RAIL_V_MAX, RESISTOR_TOL * 100))
    w("  ASSUMED, given by the coordinator: up to %.0f mA leaks back through the diode feeding VSYS; path to ground "
      "%.0fk or less; load under %.0f mA at %.1f V\n"
      % (RAIL_LEAK_A * 1000, BLEED_MAX_OHMS / 1000, BLEED_LOAD_MAX_A * 1000, RAIL_5V_HIGH))
    w("Checks expected to FAIL because of the design itself, not the wiring list: %s\n\n"
      % (", ".join(KNOWN_DESIGN_FINDINGS) or "(none)"))


# =============================================================================
# LAYER A data: decisions.md section 2, transcribed part by part
# =============================================================================

BOARD_NAME = "MagicMillipod carrier rev B.5"

EXPECT = collections.OrderedDict()


def _part(ref, section, kind, pins=None, pair=None, value=None, **extra):
    """pins = exact pin -> net. pair = the two nets of a part whose pin order is free."""
    EXPECT[ref] = dict(section=section, kind=kind, pins=pins, pair=pair, value=value, **extra)


def _res(ref, section, ohms, net_a, net_b):
    _part(ref, section, "resistor", pair=(net_a, net_b), value=("R", ohms))


# --- 2.1 power input and rails
_part("J1", "2.1", "connector", pins={"1": "VIN_RAW", "2": GND, "3": None}, label="12V IN")
_part("J1B", "2.1", "connector", pins={"1": "VIN_RAW", "2": GND}, label="12V IN", pitch="5.08")
_part("F1", "2.1", "fuse", pair=("VIN_RAW", "VIN_FUSED"), value=("FUSE", 3.0))
_part("Q1", "2.1", "pmos", pins={"D": "VIN_FUSED", "S": V12, "G": "Q1_GATE"},
      value=("TEXT", ["IRF4905"]))
_res("R23", "2.1", 10e3, "Q1_GATE", GND)
_part("D1", "2.1", "zener", pins={"K": V12, "A": "Q1_GATE"}, value=("ZENER", 12.0))
_part("C1", "2.1", "capacitor_polarised", pins={"+": V12, "-": GND}, value=("C", 470e-6, 35.0))
_part("J2", "2.1", "connector", pins={"1": V12, "2": GND}, label="AMP PWR", pitch="5.08")
_part("U3", "2.1", "regulator", value=("REG5",),
      pins={"PG": None, "EN": None, "VIN": V12, "GND": GND, "VOUT": V5})
_part("C5", "2.1", "capacitor_polarised", pins={"+": V12, "-": GND}, value=("C", 22e-6, 50.0))
_part("C2", "2.1", "capacitor_polarised", pins={"+": V5, "-": GND}, value=("C", 470e-6, 16.0))
_part("D3", "2.1", "diode", pins={"A": V5, "K": "VSYS"}, value=("TEXT", ["1N5819"]))
_part("LED1", "2.1", "led", pins={"A": "LED1_A", "K": GND}, value=("TEXT", ["GREEN"]))
_res("R25", "2.1", 1e3, V5, "LED1_A")
# B.4: bleeder. Keeps the dead 5 V rail near 0 V when only the Pico's USB is powering things.
_res("R29", "2.1", 470.0, V5, GND)
_part("TP1", "2.1", "testpoint", pins={"1": V12})
_part("TP2", "2.1", "testpoint", pins={"1": V5})
_part("TP3", "2.1", "testpoint", pins={"1": V3})
_part("TP4", "2.1", "testpoint", pins={"1": GND})

# --- 2.2 Pico
_PICO = {
    "GP0": "SPARE_GP0", "GP1": "SPARE_GP1",
    "GP2": "T1_PICO", "GP3": "T2_PICO", "GP4": "T0_PICO", "GP5": "RST_PICO",
    "GP6": "DIP1", "GP7": "DIP2", "GP8": "DIP3", "GP9": "DIP4",
    "GP10": None, "GP11": None,
    "GP12": "SPARE_GP12", "GP13": "SPARE_GP13",
    "GP14": "BTN_IN", "GP15": "STAFF_BTN",
    "GP16": "RING3_3V3", "GP17": "UV_3V3", "GP18": "RING1_3V3", "GP19": "RING2_3V3",
    "GP20": "ACT_PICO", "GP21": "SPARE_GP21", "GP22": "SPARE_GP22",
    "GP26": None, "GP27": None, "GP28": None,
    "VBUS": None, "VSYS": "VSYS", "3V3_EN": None, "3V3": V3, "ADC_VREF": None,
    "AGND": GND, "RUN": None,
}
for _n in (3, 8, 13, 18, 23, 28, 38):
    _PICO["GND_%d" % _n] = GND
_part("U1", "2.2", "module", pins=_PICO, value=("TEXT", ["PICO"]))

# --- 2.3 sound board and audio
_SFX = {"VIN": V5, "GND_1": GND, "GND_2": GND, "GND_3": GND, "GND_4": GND, "T0": "T0_SFX", "T1": "T1_SFX", "T2": "T2_SFX",
        "T3": None, "T4": None, "T5": None, "T6": None, "T7": None,
        "RST": "RST_SFX", "ACT": "ACT_SFX", "L": "AUD_L", "R": "AUD_R",
        "UG": None, "TX": None, "RX": None, "CS": None, "BUS": None}
_part("U2", "2.3", "module", pins=_SFX,
      value=("TEXT", ["AUDIOFX", "SOUNDBOARD", "FXMINI", "SFX", "2341"]))
_res("R1", "2.3", 10e3, "T0_PICO", V3)
_res("R2", "2.3", 10e3, "T1_PICO", V3)
_res("R3", "2.3", 10e3, "T2_PICO", V3)
_res("R4", "2.3", 10e3, "RST_PICO", V3)
_res("R19", "2.3", 1e3, "T0_PICO", "T0_SFX")
_res("R20", "2.3", 1e3, "T1_PICO", "T1_SFX")
_res("R21", "2.3", 1e3, "T2_PICO", "T2_SFX")
_res("R22", "2.3", 1e3, "RST_PICO", "RST_SFX")
_part("JP2", "2.3", "jumper2", pair=("ACT_SFX", "ACT_PICO"), default="open")
_res("R5", "2.3", 1e3, "AUD_L", "AUD_MIX")
_res("R6", "2.3", 1e3, "AUD_R", "AUD_MIX")
_part("JP1", "2.3", "jumper3", pins={"C": "AMP_IN_A", "A": "AUD_L", "B": "AUD_MIX"}, default="B")
_part("JP3", "2.3", "jumper3", pins={"C": "AMP_IN_B", "A": "AUD_R", "B": "AUD_MIX"}, default="B")
_part("J3", "2.3", "connector", pins={"1": "AMP_IN_A", "2": GND, "3": "AMP_IN_B"}, label="AMP IN")

# --- 2.4 amplifier and speaker
_part("J10", "2.4", "connector", pins={"1": "SPK_P", "2": "SPK_N"}, label="FROM AMP", pitch="5.08")
_part("J11", "2.4", "connector", pins={"1": "SPK_P", "2": "SPK_N"}, label="SPEAKER", pitch="3.81")

# --- 2.5 level shifter
_part("U4", "2.5", "ic", value=("TEXT", ["74AHCT125"]), pins={
    "14": V5, "7": GND, "1": GND, "4": GND, "10": GND, "13": GND,
    "2": "RING1_3V3", "3": "RING1_5V", "5": "RING2_3V3", "6": "RING2_5V",
    "9": "RING3_3V3", "8": "RING3_5V", "12": "UV_3V3", "11": "UV_5V"})
_res("R14", "2.5", 4.7e3, "RING1_3V3", GND)
_res("R15", "2.5", 4.7e3, "RING2_3V3", GND)
_res("R16", "2.5", 4.7e3, "RING3_3V3", GND)
_res("R17", "2.5", 4.7e3, "UV_3V3", GND)
_res("R10", "2.5", 330.0, "RING1_5V", "RING1_DATA")
_res("R11", "2.5", 330.0, "RING2_5V", "RING2_DATA")
_res("R12", "2.5", 330.0, "RING3_5V", "LIGHT_DATA")
_res("R13", "2.5", 100.0, "UV_5V", "UV_GATE")
_part("C3", "2.5", "capacitor", pair=(V5, GND), value=("C", 100e-9, 50.0))

# --- 2.6 UV light switch (B.5: J7 is the DC jack "UV OUT", W1 is gone, F2 hangs on the 12 V input)
_part("J7", "2.6", "connector", label="UV OUT",
      pins={"1": "UV_LIGHT_P", "2": "UV_LIGHT_N", "3": None})
_part("F2", "2.6", "fuse", pair=("VIN_RAW", "UV_PSU_P"), value=("FUSE", 5.0, "placeholder"))
_part("Q3", "2.6", "pmos", pins={"D": "UV_PSU_P", "S": "UV_LIGHT_P", "G": "Q3_GATE"},
      value=("TEXT", ["IRF4905"]))
_res("R24", "2.6", 10e3, "Q3_GATE", GND)
_part("D2", "2.6", "zener", pins={"K": "UV_LIGHT_P", "A": "Q3_GATE"}, value=("ZENER", 12.0))
_part("Q2", "2.6", "nmos", pins={"D": "UV_LIGHT_N", "S": GND, "G": "UV_GATE"},
      value=("TEXT", ["IRLZ44N"]))
_res("R18", "2.6", 10e3, "UV_GATE", GND)
_part("D4", "2.6", "diode", pins={"K": "UV_LIGHT_P", "A": "UV_LIGHT_N"}, value=("TEXT", ["SB560"]))

# --- 2.7 buttons, switch, lights, spare header
_part("J4", "2.7", "connector", label="BUTTON", pitch="3.81",
      pins={"1": V5, "2": "LIGHT_DATA", "3": GND, "4": "BTN_EXT"})
_res("R26", "2.7", 10e3, "BTN_EXT", V3)
_res("R27", "2.7", 2.2e3, "BTN_EXT", "BTN_IN")
_part("C4", "2.7", "capacitor", pair=("BTN_IN", GND), value=("C", 100e-9, 50.0))
_part("D5", "2.7", "diode", pins={"A": "BTN_IN", "K": V3}, value=("TEXT", ["BAT85"]))
_part("J5", "2.7", "connector", label="RING 1 FRONT", pitch="3.81",
      pins={"1": V5, "2": "RING1_DATA", "3": GND})
_part("J6", "2.7", "connector", label="RING 2 BACK", pitch="3.81",
      pins={"1": V5, "2": "RING2_DATA", "3": GND})
_part("SW1", "2.7", "tactile_switch", pair=("STAFF_BTN", GND))
_part("J8", "2.7", "connector", pins={"1": "STAFF_EXT", "2": GND}, label="STAFF BTN")
_res("R28", "2.7", 2.2e3, "STAFF_EXT", "STAFF_BTN")
_part("D6", "2.7", "diode", pins={"A": "STAFF_BTN", "K": V3}, value=("TEXT", ["BAT85"]))
_part("SW2", "2.7", "dip_switch", pins={
    "1A": "DIP1", "1B": GND, "2A": "DIP2", "2B": GND,
    "3A": "DIP3", "3B": GND, "4A": "DIP4", "4B": GND})
_part("J9", "2.7", "connector", label="SPARE", fitted=False, pins={
    "1": V3, "2": V5, "3": GND, "4": "SPARE_GP0", "5": "SPARE_GP1", "6": "SPARE_GP12",
    "7": "SPARE_GP13", "8": "SPARE_GP21", "9": "SPARE_GP22", "10": GND})

# --- 2.8 mounting holes
for _n in range(1, 9):
    _part("H%d" % _n, "2.8", "hole", pins={})

RETIRED_REFS = ("R7", "R8", "R9")
SENSOR_WORDS = ("SR04", "ULTRASONIC", "HCSR")
SENSOR_NET_TOKENS = ("ECHO", "TRIG", "TRIGGER", "SENSOR", "SR04", "HCSR04", "DIST", "DISTANCE")

DOC_NETS = set()
for _e in EXPECT.values():
    for _n in list((_e["pins"] or {}).values()) + list(_e["pair"] or ()):
        if _n:
            DOC_NETS.add(_n)

# My own count of pins per net, made separately while reading decisions.md.
# The self-check compares it with the tables above.
PIN_COUNT = {
    "VIN_RAW": 4, "VIN_FUSED": 2, V12: 7, "Q1_GATE": 3, V5: 13, "VSYS": 2, "LED1_A": 2, V3: 10,
    "T0_PICO": 3, "T1_PICO": 3, "T2_PICO": 3, "RST_PICO": 3,
    "T0_SFX": 2, "T1_SFX": 2, "T2_SFX": 2, "RST_SFX": 2, "ACT_SFX": 2, "ACT_PICO": 2,
    "AUD_L": 3, "AUD_R": 3, "AUD_MIX": 4, "AMP_IN_A": 2, "AMP_IN_B": 2, "SPK_P": 2, "SPK_N": 2,
    "DIP1": 2, "DIP2": 2, "DIP3": 2, "DIP4": 2, "BTN_IN": 4, "BTN_EXT": 3, "STAFF_BTN": 4, "STAFF_EXT": 2,
    "RING1_3V3": 3, "RING2_3V3": 3, "RING3_3V3": 3, "UV_3V3": 3,
    "RING1_5V": 2, "RING2_5V": 2, "RING3_5V": 2, "UV_5V": 2,
    "RING1_DATA": 2, "RING2_DATA": 2, "LIGHT_DATA": 2, "UV_GATE": 3,
    "UV_PSU_P": 2, "UV_LIGHT_P": 4, "UV_LIGHT_N": 3, "Q3_GATE": 3,
    "SPARE_GP0": 2, "SPARE_GP1": 2, "SPARE_GP12": 2, "SPARE_GP13": 2,
    "SPARE_GP21": 2, "SPARE_GP22": 2,
    GND: 49,
}

PAIR_PINS = ("1", "2")


def expected_refs_per_net():
    """net -> Counter of refs, from the EXPECT tables."""
    nets = collections.defaultdict(collections.Counter)
    for ref, e in EXPECT.items():
        if e["pins"]:
            for pin, n in e["pins"].items():
                if n:
                    nets[n][ref] += 1
        if e["pair"]:
            for n in e["pair"]:
                nets[n][ref] += 1
    return nets


# =============================================================================
# S: self-checks of this file. They never read the netlist.
# =============================================================================

class S_SelfCheck(unittest.TestCase):

    def test_s01_resistance_parser(self):
        good = {"10k": 10e3, "10K": 10e3, "10 kΩ": 10e3, "10kohm": 10e3, "10 kOhm 1%": 10e3,
                "10k0": 10e3, "4k7": 4700.0, "1k": 1e3, "1K0": 1e3, "1.0k": 1e3, "1000": 1e3,
                "330": 330.0, "330R": 330.0, "330 R": 330.0, "330 ohm": 330.0, "330Ω": 330.0,
                "330 Ohms 0.25W": 330.0, "330 resistor": 330.0, "100 ohm": 100.0, "100R": 100.0,
                "0.1k": 100.0, "1M": 1e6, "10k resistor": 10e3, "10,0k": 10e3}
        for text, ohms in good.items():
            self.assertTrue(close(parse_resistance(text), ohms), "%r -> %r" % (text, parse_resistance(text)))
        for text in ("", "abc", "100nF", "R", None):
            self.assertIsNone(parse_resistance(text), repr(text))

    def test_s02_capacitance_and_voltage_parser(self):
        good = {"100 nF": 100e-9, "100nF": 100e-9, "0.1uF": 100e-9, "0.1 µF": 100e-9, "100n": 100e-9,
                "470 uF 35V": 470e-6, "470uF/35V": 470e-6, "1000 uF 10V": 1000e-6,
                "1000μF 10 V electrolytic": 1000e-6, "35V 470u": 470e-6, "4u7": 4.7e-6,
                "1mF": 1e-3, "100NF X7R": 100e-9, "100 nF Y5V 50V": 100e-9}
        for text, farads in good.items():
            self.assertTrue(close(parse_capacitance(text), farads), "%r -> %r" % (text, parse_capacitance(text)))
        self.assertIsNone(parse_capacitance("10k"))
        volts = {"470 uF 35V": 35.0, "470uF/35V": 35.0, "1000 uF 10 V": 10.0, "100 nF Y5V 50V": 50.0,
                 "12V zener, 0.5 W": 12.0, "35VDC": 35.0, "5V 1.5A": 5.0}
        for text, v in volts.items():
            self.assertEqual(parse_voltage(text), v, text)
        for text in ("3V3", "Y5V", "100 nF", "OKI-78SR-5/1.5-W36-C"):
            self.assertIsNone(parse_voltage(text), text)
        for text in ("12V zener 0.5W", "BZX55C12", "BZX79-C12", "1N5242B", "zener 12 V"):
            self.assertEqual(parse_zener(text), 12.0, text)
        self.assertEqual(parse_zener("BZX55C5V1"), 5.1)

    def test_s03_jumper_side_words(self):
        for text in ("B", "b", "C-B", "B-C", "CB", "BC", "MIX", "mix side", "AUD_MIX", "bridged to B",
                     "bridged_B", "B (MIX)"):
            self.assertEqual(jumper3_side(text), "B", text)
        for text in ("A", "A-C", "AC", "direct", "AUD_L"):
            self.assertEqual(jumper3_side(text), "A", text)
        for text in ("", "open", None, "A-B"):
            self.assertIsNone(jumper3_side(text), text)

    def test_s04_tables_agree_with_a_separate_pin_count(self):
        nets = expected_refs_per_net()
        counted = dict((n, sum(c.values())) for n, c in nets.items())
        self.assertEqual(counted, PIN_COUNT)
        self.assertEqual(set(PIN_COUNT), DOC_NETS)

    def test_s05_tables_cover_every_section_and_no_retired_part(self):
        self.assertEqual(sorted(set(e["section"] for e in EXPECT.values())),
                         ["2.1", "2.2", "2.3", "2.4", "2.5", "2.6", "2.7", "2.8"])
        for ref in RETIRED_REFS:
            self.assertNotIn(ref, EXPECT)
        self.assertEqual(len([r for r, e in EXPECT.items() if e["kind"] == "resistor"]), 26)
        # 19 + 1 + 15 + 2 + 10 + 8 + 13 + 8 parts in sections 2.1 to 2.8 (B.5: W1 deleted from 2.6)
        self.assertEqual(len(EXPECT), 76)

    def _toy(self, ohms, clamp=None):
        """A made-up three-part board: plug pin -> resistor -> Pico pin, with or without a clamp."""
        parts = {"U1": dict(kind="module", value="Pico", fitted=True, pins={"GP15": "PIN", "3V3": V3}),
                 "J8": dict(kind="connector", value="", fitted=True, pins={"1": "EXT", "2": GND}),
                 "R1": dict(kind="resistor", value=ohms, fitted=True, pins={"1": "EXT", "2": "PIN"})}
        if clamp:
            parts["D1"] = dict(kind="diode", value=clamp, fitted=True, pins={"A": "PIN", "K": V3})
        return Board({"board": "toy", "parts": parts})

    def test_s06_wrong_voltage_arithmetic_on_made_up_boards(self):
        # The staff plug as it was up to B.2 (1k, no clamp) must fail, and the
        # B.3 network (2.2k and a BAT85) must pass, for the right reasons.
        bare = self._toy("1k")
        self.assertTrue(miswire(bare, "J8", "1", "GP15", 5.0)["problems"], "1k and no clamp must fail at 5 V")
        res = miswire(bare, "J8", "1", "GP15", 12.0)
        self.assertAlmostEqual(res["pin_a"], (12.0 - 3.9) / 1000.0)
        self.assertEqual(len(res["problems"]), 2, res["problems"])       # over-voltage and over-current
        self.assertEqual((res["pin_v_low"], res["pin_v"]), (3.3 + PAD_DIODE_VF, 12.0))   # with and without a pad diode
        good = self._toy("2k2", "BAT85")
        for volts, pin_v in ((5.0, 3.62), (12.0, 3.70)):
            res = miswire(good, "J8", "1", "GP15", volts)
            self.assertEqual(res["problems"], [], "2.2k with a BAT85 clamp must pass at %g V" % volts)
            self.assertAlmostEqual(res["pin_v"], pin_v)
        self.assertAlmostEqual(miswire(good, "J8", "1", "GP15", 12.0)["rail_a"], 8.7 / 2200.0)
        self.assertTrue(miswire(self._toy("2k2", "1N5819"), "J8", "1", "GP15", 12.0)["problems"],
                        "a clamp type with no figures must fail")
        self.assertTrue(miswire(self._toy("220R", "BAT85"), "J8", "1", "GP15", 12.0)["problems"],
                        "40 mA through the clamp drops 0.8 V and is more than the Pico draws")
        self.assertTrue(miswire(self._toy("0R", "BAT85"), "J8", "1", "GP15", 5.0)["problems"],
                        "a 0 ohm series resistor is no series resistor")
        self.assertEqual(miswire(bare, "J8", "1", "GP15", 3.3)["problems"], [], "3.3 V is not a fault")

    def test_s07_wire_link_open_or_closed(self):
        for part, want in ((dict(fitted=False), False), (dict(fitted=True), True),
                           (dict(fitted=True, default="open"), False), (dict(fitted=False, default="open"), False),
                           (dict(fitted=True, default="closed"), True), (dict(fitted=True, default="not fitted"), False),
                           (dict(fitted=True, default="bridged"), True), (dict(default="OPEN"), False),
                           (dict(fitted=False, default="closed"), False), (dict(fitted=True, default="fitted"), True)):
            self.assertIs(link_closed(part), want, part)
        self.assertTrue(is_link("W1", dict(kind="link")) and is_link("W1", dict(kind="jumper"))
                        and is_link("W1", dict(kind="jumper2")))
        self.assertFalse(is_link("JP2", dict(kind="jumper2")) or is_link("R1", dict(kind="resistor")))
        self.assertEqual(clamp_type("BAT85 small-signal Schottky"), "BAT85")
        self.assertIsNone(clamp_type("1N5819"))
        self.assertEqual([clamp_drop("BAT85", a) for a in (0.00005, 0.0005, 0.004, 0.02, 0.05, 0.3)],
                         [0.24, 0.32, 0.40, 0.50, 0.80, None])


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

    def no_path(self, seen, target, text):
        """Fail with the offending route spelled out if a search reached `target`."""
        if target in seen:
            self.fail("%s: %s" % (text, route(seen, target)))


# =============================================================================
# LAYER A: table checks
# =============================================================================

class A1_FileShape(WiringCase):

    def test_a01_top_level_shape(self):
        data = raw_netlist()
        self.assertIsInstance(data, dict)
        self.assertIsInstance(data.get("board"), str, '"board" must be text')
        self.assertTrue(data["board"].strip(), '"board" is empty')
        self.assertEqual(squash(data["board"]), squash(BOARD_NAME),
                         'the board is named %r in decisions.md' % BOARD_NAME)
        self.assertIsInstance(data.get("parts"), dict, '"parts" must be an object')
        self.assertTrue(data["parts"], '"parts" is empty')

    def test_a02_every_part_has_kind_value_fitted_pins(self):
        for ref, p in sorted(self.b.parts.items()):
            with self.subTest(part=ref):
                self.assertIsInstance(p, dict)
                self.assertIsInstance(p.get("kind"), str, "kind must be text")
                hole = p.get("kind") == "hole"
                if not hole or "value" in p:
                    self.assertIsInstance(p.get("value"), str, "value must be text")
                if not hole or "fitted" in p:
                    self.assertIsInstance(p.get("fitted"), bool, "fitted must be true or false")
                if not hole or p.get("pins") is not None:
                    self.assertIsInstance(p.get("pins"), dict, "pins must be an object")
                for pin, n in (p.get("pins") or {}).items():
                    self.assertTrue(n is None or (isinstance(n, str) and n.strip() == n and n),
                                    "pin %s: net must be a non-empty name or null, got %r" % (pin, n))


class A2_PartsList(WiringCase):

    def test_a03_no_part_missing(self):
        missing = [r for r in EXPECT if not self.b.has(r)]
        self.assertEqual(missing, [], "parts in decisions.md section 2 but not in the netlist")

    def test_a04_no_unexpected_part(self):
        extra = sorted(r for r in self.b.parts if r not in EXPECT)
        self.assertEqual(extra, [], "parts in the netlist that decisions.md section 2 does not list")

    def test_a05_retired_and_sensor_parts_are_gone(self):
        for ref in RETIRED_REFS:
            self.assertFalse(self.b.has(ref), "%s was deleted in revision B and its number retired" % ref)
        for ref, p in sorted(self.b.parts.items()):
            if not isinstance(p, dict):
                continue
            text = squash(" ".join(str(p.get(k, "")) for k in ("kind", "value", "label")))
            for word in SENSOR_WORDS:
                self.assertNotIn(word, text, "%s still mentions the removed distance sensor" % ref)
        for net in sorted(self.b.nets()):
            tokens = set(re.split(r"[^A-Z0-9]+", net.upper()))
            hit = tokens & set(SENSOR_NET_TOKENS)
            self.assertFalse(hit, "net %s looks like it belongs to the removed distance sensor" % net)

    def test_a06_kinds(self):
        for ref, e in EXPECT.items():
            if self.b.has(ref):
                with self.subTest(part=ref):
                    self.assertIn(self.b.kind(ref), e.get("kinds") or (e["kind"],))

    def test_a07_fitted_flags(self):
        for ref, e in EXPECT.items():
            if not self.b.has(ref) or e["kind"] in ("hole", "jumper2", "jumper3", "link"):
                continue   # holes, solder pads and the wire link are not "fitted" parts either way
            with self.subTest(part=ref):
                want = e.get("fitted", True)
                self.assertIs(self.b.part(ref).get("fitted"), want,
                              "J9 is the only part left off the board" if ref != "J9"
                              else "J9 (SPARE) is 'not fitted' in decisions.md")

    def test_a08_resistor_values(self):
        for ref, e in EXPECT.items():
            if e["kind"] == "resistor" and self.b.has(ref):
                with self.subTest(part=ref):
                    got = parse_resistance(self.b.value(ref))
                    self.assertIsNotNone(got, "cannot read a resistance from %r" % self.b.value(ref))
                    self.assertTrue(close(got, e["value"][1]),
                                    "%s is %r, decisions.md says %g ohm" % (ref, self.b.value(ref), e["value"][1]))

    def test_a09_capacitor_values_and_ratings(self):
        for ref, e in EXPECT.items():
            if e["value"] and e["value"][0] == "C" and self.b.has(ref):
                with self.subTest(part=ref):
                    text = self.b.value(ref)
                    got = parse_capacitance(text)
                    self.assertIsNotNone(got, "cannot read a capacitance from %r" % text)
                    self.assertTrue(close(got, e["value"][1]),
                                    "%s is %r, decisions.md says %g uF" % (ref, text, e["value"][1] * 1e6))
                    if e["value"][2] is not None:
                        self.assertEqual(parse_voltage(text), e["value"][2],
                                         "%s value %r must state the %gV rating from decisions.md"
                                         % (ref, text, e["value"][2]))

    def test_a10_semiconductor_fuse_and_module_values(self):
        for ref, e in EXPECT.items():
            spec = e["value"]
            if not spec or spec[0] in ("R", "C") or not self.b.has(ref):
                continue
            with self.subTest(part=ref):
                text = self.b.value(ref)
                if spec[0] == "TEXT":
                    self.assertTrue(any(w in squash(text) for w in spec[1]),
                                    "%s value %r should name %s" % (ref, text, " or ".join(spec[1])))
                elif spec[0] == "ZENER":
                    self.assertEqual(parse_zener(text), spec[1],
                                     "%s value %r should be a %gV zener" % (ref, text, spec[1]))
                elif spec[0] == "FUSE":
                    ok = re.search(r"(?<![\d.])%d(?:\.0+)?\s*A(?![A-Za-z])" % spec[1], text) or \
                        re.search(r"(RXEF|RUEF|RGEF|RHEF|MFR|MFRX)%03d" % (spec[1] * 100), squash(text))
                    if len(spec) > 2:   # decisions.md: "5 A hold as the placeholder", chosen later
                        ok = ok or re.search(r"TBD|TBC|PLACEHOLDER|TOBE(DECIDED|CHOSEN|CONFIRMED)", squash(text))
                    self.assertTrue(ok, "%s value %r should state the %g A hold current" % (ref, text, spec[1]))
                elif spec[0] == "REG5":
                    ok = 5.0 in all_voltages(text) or re.search(r"78[A-Z]{0,2}0?5|D24V22F5", squash(text))
                    self.assertTrue(ok, "%s value %r should be a 5V regulator (OKI-78SR-5/1.5-W36-C "
                                    "or Pololu D24V22F5)" % (ref, text))

    def test_a11_connector_labels_and_pitch(self):
        for ref, e in EXPECT.items():
            if e["kind"] != "connector" or not self.b.has(ref):
                continue
            with self.subTest(part=ref):
                if e.get("label"):
                    self.assertEqual(label_key(self.b.part(ref).get("label")), label_key(e["label"]))
                else:
                    self.assertIn("label", self.b.part(ref), "connectors carry a label field")
                if e.get("pitch"):
                    stated = set(re.findall(r"(?<![\d.])(\d\.\d{1,2})\s*mm", self.b.value(ref)))
                    stated &= {"2.5", "2.54", "3.5", "3.81", "5.0", "5.08"}
                    if stated:
                        self.assertIn(e["pitch"], stated,
                                      "%s value %r: decisions.md says %s mm pitch"
                                      % (ref, self.b.value(ref), e["pitch"]))

    def test_a12_jumper_defaults(self):
        self.assertEqual(str(self.b.part("JP2").get("default", "")).strip().lower(), "open",
                         "JP2 (ACT line) is OPEN by default")
        for ref in ("JP1", "JP3"):
            with self.subTest(part=ref):
                self.assertEqual(jumper3_side(self.b.part(ref).get("default")), "B",
                                 "%s default %r: decisions.md bridges it to the MIX side (B)"
                                 % (ref, self.b.part(ref).get("default")))
        with self.subTest(part="W1"):
            # B.5 deleted the ONE SUPPLY wire link W1 (decisions.md section 12).
            self.assertFalse(self.b.has("W1"), "W1 (ONE SUPPLY) was deleted in revision B.5")
            self.assertEqual(self.b.links(), [], "B.5 has no wire link; found %s" % self.b.links())


class A3_PinTables(WiringCase):

    def _section(self, section):
        for ref, e in EXPECT.items():
            if e["section"] != section:
                continue
            if e["pair"]:
                with self.subTest(part=ref):
                    got = {self.b.net(ref, PAIR_PINS[0]), self.b.net(ref, PAIR_PINS[1])}
                    self.assertEqual(got, set(e["pair"]),
                                     "%s should join %s and %s" % (ref, e["pair"][0], e["pair"][1]))
            for pin, want in sorted((e["pins"] or {}).items()):
                with self.subTest(part=ref, pin=pin):
                    self.assertEqual(self.b.net(ref, pin), want,
                                     "%s pin %s should be %s" % (ref, pin, want or "not connected (null)"))

    def test_a13_pin_names_follow_the_convention(self):
        for ref, e in EXPECT.items():
            if not self.b.has(ref):
                continue
            with self.subTest(part=ref):
                got = set(map(str, self.b.pins(ref)))
                want = set(PAIR_PINS) if e["pair"] else set(e["pins"])
                if ref == "U2":   # more (unused) trigger pins are allowed
                    extra = [p for p in got - want if not re.match(r"^T\d+$", p)]
                    self.assertEqual((sorted(want - got), sorted(extra)), ([], []))
                else:
                    self.assertEqual(sorted(got), sorted(want))

    def test_a14_section_2_1_power_input_and_rails(self):
        self._section("2.1")

    def test_a15_section_2_2_pico(self):
        self._section("2.2")

    def test_a16_section_2_3_sound_board_and_audio(self):
        self._section("2.3")
        for pin, n in sorted(self.b.pins("U2").items()):
            if pin not in _SFX:
                with self.subTest(part="U2", pin=pin):
                    self.assertIsNone(n, "U2 pin %s is not in decisions.md and must be unconnected" % pin)

    def test_a17_section_2_4_amplifier_and_speaker(self):
        self._section("2.4")

    def test_a18_section_2_5_level_shifter(self):
        self._section("2.5")

    def test_a19_section_2_6_uv_switch(self):
        self._section("2.6")

    def test_a20_section_2_7_buttons_switch_lights_spare(self):
        self._section("2.7")

    def test_a21_section_2_8_mounting_holes(self):
        for n in range(1, 9):
            ref = "H%d" % n
            with self.subTest(part=ref):
                self.assertEqual(self.b.kind(ref), "hole")
                self.assertEqual(self.b.pins(ref), {}, "a mounting hole has no pins")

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


# =============================================================================
# LAYER B: reasoning checks
# =============================================================================

class B1_MosfetGates(WiringCase):
    """A MOSFET gate is an insulated plate: left alone it drifts and the FET half-conducts."""

    def _fets(self):
        pm, nm = self.b.of_kind("pmos"), self.b.of_kind("nmos")
        self.assertEqual((len(pm), len(nm)), (2, 1),
                         "expected two P-MOSFETs (the reverse guards) and one N-MOSFET (the UV switch)")
        return pm, nm

    def test_b01_no_mosfet_gate_floats(self):
        # Design intent: the N-channel switch bleeds its gate to its own source
        # (ground), so it is OFF whenever the driver is absent. The P-channel
        # guards pull their gate to GROUND, the supply's return, so a correct
        # supply turns them ON; their gate-source element is the zener (b02).
        pm, nm = self._fets()
        for q in pm + nm:
            with self.subTest(fet=q):
                g, d, s = self.b.need(q, "G"), self.b.need(q, "D"), self.b.need(q, "S")
                self.assertEqual(len({g, d, s}), 3, "%s has two pins on one net: G=%s D=%s S=%s" % (q, g, d, s))
                want = s if self.b.kind(q) == "nmos" else GND
                bleed = [(r, o) for r, o, other in resistors_on(self.b, g) if other == want]
                self.assertEqual(len(bleed), 1,
                                 "%s gate net %s needs exactly one resistor to %s, found %s"
                                 % (q, g, want, [r for r, _ in bleed] or "none"))
                ohms = bleed[0][1]
                self.assertTrue(ohms is not None and 1e3 <= ohms <= 1e6,
                                "%s gate resistor %s is %r" % (q, bleed[0][0], self.b.value(bleed[0][0])))
                off_board = [m for m in self.b.members(g) if self.b.kind(m[0]) == "connector"]
                self.assertEqual(off_board, [], "%s gate net %s runs straight to a connector" % (q, g))

    def test_b02_p_channel_guard_gate_is_clamped_and_safe_at_24v(self):
        pm, _ = self._fets()
        for q in pm:
            with self.subTest(fet=q):
                g, s = self.b.need(q, "G"), self.b.need(q, "S")
                clamps = [z for z in self.b.of_kind("zener")
                          if self.b.net(z, "K") == s and self.b.net(z, "A") == g]
                self.assertEqual(len(clamps), 1,
                                 "%s needs one zener, cathode on its source (%s), anode on its gate (%s)" % (q, s, g))
                vz = parse_zener(self.b.value(clamps[0]))
                self.assertIsNotNone(vz, "cannot read a zener voltage from %r" % self.b.value(clamps[0]))
                self.assertLess(vz, FET_P_VGS_MAX, "the clamp must stay under the gate's 20 V limit")
                self.assertGreaterEqual(vz, FET_P_VGS_FULL_ON,
                                        "a clamp under 10 V stops the IRF4905 turning fully on")
                bleed = [(r, o) for r, o, other in resistors_on(self.b, g) if other == GND]
                others = [r for r, o, other in resistors_on(self.b, g) if other != GND]
                self.assertEqual(others, [], "%s gate has a second resistor (%s) fighting the pull to ground"
                                 % (q, others))
                self.assertEqual(len(bleed), 1)
                self.assertIsNotNone(bleed[0][1])
                watts = (SUPPLY_MAX - vz) / bleed[0][1] * vz
                self.assertLessEqual(watts, ZENER_WATTS / 2,
                                     "at 24 V the zener %s burns %.2f W through %s (it is a 0.5 W part)"
                                     % (clamps[0], watts, bleed[0][0]))
                # nothing else on the gate: an extra part here changes when the guard switches
                self.assertEqual(sorted(r for r, _ in self.b.members(g)), sorted([q, clamps[0], bleed[0][0]]),
                                 "%s gate net %s carries %s" % (q, g, show(self.b.members(g))))

    def test_b03_uv_switch_gate_reaches_full_on_and_falls_off(self):
        _, nm = self._fets()
        outputs = set(self.b.net("U4", y) for y in HC125_Y)
        for q in nm:
            with self.subTest(fet=q):
                g, s = self.b.need(q, "G"), self.b.need(q, "S")
                self.assertEqual(s, GND, "%s is a low-side switch: its source sits on ground" % q)
                rs = resistors_on(self.b, g)
                down = [(r, o) for r, o, other in rs if other == s]
                drive = [(r, o) for r, o, other in rs if other in outputs]
                self.assertEqual((len(down), len(drive)), (1, 1),
                                 "%s gate needs one pull-down and one series resistor from the level shifter" % q)
                self.assertEqual(sorted(r for r, _ in self.b.members(g)), sorted([q, down[0][0], drive[0][0]]),
                                 "%s gate net %s carries %s" % (q, g, show(self.b.members(g))))
                self.assertIsNotNone(down[0][1])
                self.assertIsNotNone(drive[0][1])
                v = 5.0 * down[0][1] / (down[0][1] + drive[0][1])
                self.assertGreaterEqual(v, FET_N_VGS_FULL_ON,
                                        "the %s/%s divider only gives the gate %.2f V" % (drive[0][0], down[0][0], v))
                self.assertLess(v, FET_N_VGS_MAX)


class B2_LevelShifter(WiringCase):
    """74AHCT125: four buffers lifting 3.3 V Pico signals to 5 V."""

    def test_b04_every_input_has_a_pull_down_and_one_pico_pin(self):
        # Without the pull-down an input floats while the Pico boots, and the
        # UV light or the rings can come on by themselves.
        for a in HC125_A:
            with self.subTest(u4_pin=a):
                net = self.b.need("U4", a)
                members = self.b.members(net)
                pico = [m for m in members if m[0] == "U1"]
                self.assertEqual(len(pico), 1, "input net %s must have exactly one Pico pin: %s" % (net, show(members)))
                self.assertTrue(re.match(r"^GP\d+$", pico[0][1]), "%s is not a GPIO" % pico[0][1])
                down = [(r, o) for r, o, other in resistors_on(self.b, net) if other == GND]
                self.assertEqual(len(down), 1, "input net %s needs exactly one pull-down to ground" % net)
                self.assertTrue(down[0][1] is not None and 1e3 <= down[0][1] <= 100e3,
                                "pull-down %s is %r" % (down[0][0], self.b.value(down[0][0])))
                self.assertEqual(sorted(members), sorted([("U4", a), pico[0]] + [m for m in members if m[0] == down[0][0]]),
                                 "input net %s carries something else: %s" % (net, show(members)))

    def test_b05_every_output_enable_is_tied_low(self):
        # Enables are active LOW. One left high or open silently kills a channel.
        for oe in HC125_OE:
            with self.subTest(u4_pin=oe):
                self.assertEqual(self.b.net("U4", oe), GND, "U4 pin %s (output enable) must sit on ground" % oe)

    def test_b06_every_output_reaches_its_load_only_through_its_series_resistor(self):
        seen_loads = []
        for y in HC125_Y:
            with self.subTest(u4_pin=y):
                net = self.b.need("U4", y)
                members = self.b.members(net)
                rs = resistors_on(self.b, net)
                self.assertEqual(len(members), 2, "output net %s must hold U4.%s and one resistor, not %s"
                                 % (net, y, show(members)))
                self.assertEqual(len(rs), 1, "output net %s has no series resistor" % net)
                ref, ohms, load = rs[0]
                self.assertTrue(ohms is not None and 100.0 <= ohms < 1000.0,
                                "series resistor %s is %r" % (ref, self.b.value(ref)))
                self.assertNotIn(load, (GND, V5, V3, V12, None), "series resistor %s ends on a rail" % ref)
                kinds = self.b.kinds_on(load)
                loads = [(r, p) for r, p, k in kinds if k == "connector" or (k == "nmos" and p == "G")]
                self.assertEqual(len(loads), 1, "resistor %s should end on one connector pin or one gate, net %s has %s"
                                 % (ref, load, show(self.b.members(load))))
                self.assertFalse([m for m in self.b.members(load) if m[0] in ("U1", "U4")],
                                 "load net %s also touches the Pico or the level shifter" % load)
                # take the series resistor out: the output must now be cut off from the load
                adj = build(self.b, DC_ANY, skip=(ref,))
                self.no_path(search(adj, [net], stop=(GND, V3, V5)), load,
                             "U4.%s reaches its load around series resistor %s" % (y, ref))
                if self.b.kind(loads[0][0]) == "connector":
                    self.assertLessEqual(5.0 / ohms, AHCT_OUT_MAX_A,
                                         "a shorted cable on %s.%s would pull %.0f mA from U4"
                                         % (loads[0][0], loads[0][1], 5000.0 / ohms))
                seen_loads.append(loads[0])
        self.assertEqual(len(set(seen_loads)), len(seen_loads), "two outputs share one load")

    def test_b07_each_pico_pin_drives_the_right_thing_end_to_end(self):
        # GPIO -> buffer input -> THE SAME buffer's output -> series resistor -> load.
        # Catches channels crossed anywhere along the way, including the 3A/3Y
        # and 4A/4Y pins, which sit the other way round from channels 1 and 2.
        nfets = self.b.of_kind("nmos")
        want = {"GP18": ("J5", "2"), "GP19": ("J6", "2"), "GP16": ("J4", "2"),
                "GP17": (nfets[0] if nfets else "Q2", "G")}
        for gp, target in sorted(want.items()):
            with self.subTest(pico_pin=gp):
                net = self.b.need("U1", gp)
                chans = [c for c in HC125_CHANNELS if self.b.net("U4", c[1]) == net]
                self.assertEqual(len(chans), 1, "%s (%s) should feed exactly one buffer input" % (gp, net))
                out = self.b.need("U4", chans[0][2])
                rs = resistors_on(self.b, out)
                self.assertEqual(len(rs), 1, "buffer output %s needs its one series resistor" % out)
                self.assertIn(target, self.b.members(rs[0][2]),
                              "%s should end at %s.%s but %s ends on %s"
                              % (gp, target[0], target[1], rs[0][0], show(self.b.members(rs[0][2]))))

    def test_b08_supply_decoupling_and_logic_family(self):
        vcc, gnd = self.b.need("U4", HC125_VCC), self.b.need("U4", HC125_GND)
        self.assertEqual((vcc, gnd), (V5, GND),
                         "U4 runs from +5V: a WS2812B needs 3.5 V for HIGH, which a 3.3 V supply cannot give")
        caps = [c for c in self.b.of_kind("capacitor")
                if {self.b.net(c, "1"), self.b.net(c, "2")} == {vcc, gnd}]
        ok = [c for c in caps if parse_capacitance(self.b.value(c)) and 10e-9 <= parse_capacitance(self.b.value(c)) <= 1e-6]
        self.assertTrue(ok, "U4 needs a ceramic capacitor (about 100 nF) straight across its supply pins")
        self.assertIn("HCT125", squash(self.b.value("U4")),
                      "U4 must be an HCT-family part (74AHCT125): its inputs read 2.0 V as HIGH. "
                      "A plain 74AHC125/74HC125 needs 3.5 V, which the 3.3 V Pico cannot give.")


class B3_ThreeVoltThreeSafety(WiringCase):
    """A Pico pin must never be pushed above its 3.3 V rail in normal use, nor above 3.8 V by a wiring fault."""

    def _hot_nets(self):
        hot = {V5, V12, "VIN_RAW", "VIN_FUSED", "VSYS", "UV_PSU_P", "UV_LIGHT_P", "UV_LIGHT_N",
               "SPK_P", "SPK_N"}
        for y in HC125_Y:
            hot.add(self.b.net("U4", y))
        hot.add(self.b.net("U4", HC125_VCC))
        for ref in self.b.of_kind("regulator"):
            hot.update((self.b.net(ref, "VIN"), self.b.net(ref, "VOUT")))
        for q in self.b.of_kind("pmos", "nmos"):
            hot.update((self.b.net(q, "D"), self.b.net(q, "S")))
        hot.add(self.b.net("U2", "VIN"))
        hot.discard(None)
        hot.discard(GND)
        hot.discard(V3)
        return hot

    def test_b09_no_gpio_net_is_joined_to_a_higher_voltage(self):
        # Walk from each Pico pin through every part that passes DC (resistors
        # of any size, jumpers, switches, diodes, MOSFET channels), stopping at
        # the stiff GND and +3V3 rails. If the walk arrives at a 5 V or 12 V
        # net, or at a level-shifter OUTPUT, that pin can be driven above 3.3 V.
        hot = self._hot_nets()
        adj = build(self.b, DC_ANY)
        for gp, net in gpios(self.b):
            with self.subTest(pico_pin=gp):
                seen = search(adj, [net], stop=(GND, V3))
                bad = sorted(n for n in seen if n in hot)
                self.assertEqual(bad, [], "%s can be pushed above 3.3 V: %s" % (gp, route(seen, bad[0]) if bad else ""))

    def test_b10_no_gpio_leaves_the_board_without_a_series_resistor(self):
        # A cable is where static and miswiring come in. Only the declared pins
        # (the unfitted spare header) may go out bare; everything else, the
        # staff-button plug included, needs at least 1k between connector and Pico.
        adj = build(self.b, UNPROTECTED)
        for gp, net in gpios(self.b):
            with self.subTest(pico_pin=gp):
                seen = search(adj, [net], stop=(GND, V3))
                for n in sorted(seen):
                    if n in (GND, V3):
                        continue
                    for ref, pin in self.b.members(n):
                        if self.b.kind(ref) != "connector":
                            continue
                        self.assertEqual(DIRECT_GPIO_CONNECTOR_PINS.get((ref, pin)), gp,
                                         "%s reaches connector pin %s.%s with no series resistor (%s)"
                                         % (gp, ref, pin, route(seen, n)))

    def test_b11_gpio_pull_resistors_are_sane(self):
        for gp, net in gpios(self.b):
            with self.subTest(pico_pin=gp):
                rs = resistors_on(self.b, net)
                up = [(r, o) for r, o, other in rs if other == V3]
                down = [(r, o) for r, o, other in rs if other == GND]
                self.assertFalse(up and down, "%s has a pull-up (%s) fighting a pull-down (%s)"
                                 % (gp, [r for r, _ in up], [r for r, _ in down]))
                self.assertLessEqual(len(up) + len(down), 1, "%s has more than one pull resistor" % gp)
                for r, o in up + down:
                    self.assertTrue(o is not None and o >= 1e3,
                                    "%s on %s is %r: under 1k a Pico pin cannot drive against it" % (r, gp, self.b.value(r)))
                for r, o, other in rs:
                    self.assertNotIn(other, (V5, V12, "VSYS", "VIN_RAW", "VIN_FUSED"),
                                     "%s ties %s to %s" % (r, gp, other))

    def test_b12_each_gpio_has_its_own_net_and_none_sits_on_a_rail(self):
        rails = {GND, V3, V5, V12, "VSYS", "VIN_RAW", "VIN_FUSED"}
        seen = {}
        for gp, net in gpios(self.b):
            with self.subTest(pico_pin=gp):
                self.assertNotIn(net, rails, "%s is wired straight to %s" % (gp, net))
                self.assertNotIn(net, seen, "%s and %s are shorted together on %s" % (gp, seen.get(net), net))
                seen[net] = gp
                others = [m for m in self.b.members(net) if m[0] == "U1" and m[1] != gp]
                self.assertEqual(others, [], "%s shares net %s with %s" % (gp, net, show(others)))

    def test_b13_pico_power_and_control_pins(self):
        # VBUS on the 5 V rail would back-feed a computer's USB port.
        # 3V3_EN or RUN on ground would hold the Pico off or in reset.
        for pin in ("VBUS", "3V3_EN", "RUN", "ADC_VREF"):
            with self.subTest(pin=pin):
                self.assertIsNone(self.b.net("U1", pin), "U1 %s must be left unconnected" % pin)
        with self.subTest(pin="VSYS"):
            vsys = self.b.need("U1", "VSYS")
            members = self.b.members(vsys)
            feed = [d for d in self.b.of_kind("diode") if self.b.net(d, "K") == vsys]
            self.assertEqual(len(feed), 1, "VSYS must be fed through exactly one diode")
            self.assertEqual(sorted(members), sorted([("U1", "VSYS"), (feed[0], "K")]),
                             "VSYS net carries %s" % show(members))
            regs = self.b.of_kind("regulator")
            self.assertEqual(len(regs), 1)
            self.assertEqual(self.b.net(feed[0], "A"), self.b.net(regs[0], "VOUT"),
                             "the VSYS diode's anode belongs on the 5 V regulator output")
        with self.subTest(pin="3V3"):
            # The Pico's own regulator is the only source of +3V3.
            self.assertEqual(self.b.net("U1", "3V3"), V3)
            for ref, pin, kind in self.b.kinds_on(V3):
                if (ref, pin) == ("U1", "3V3"):
                    continue
                if kind == "diode" and pin == "K" and \
                        any(m[0] == "U1" for m in self.b.members(self.b.net(ref, "A") or "")):
                    continue   # an input clamp: anode on a Pico pin, cathode on the Pico's own rail
                self.assertIn(kind, ("resistor", "testpoint", "connector"),
                              "%s.%s (%s) does not belong on +3V3" % (ref, pin, kind))

    def test_b14_every_switch_input_has_a_defined_level_when_open(self):
        for gp, net in gpios(self.b):
            members = self.b.members(net)
            switches = [(r, p) for r, p in members if self.b.kind(r) in ("tactile_switch", "dip_switch")]
            cable = [(r, other) for r, o, other in resistors_on(self.b, net)
                     if other not in (GND, V3) and any(self.b.kind(m[0]) == "connector" for m in self.b.members(other))]
            if not switches and not cable:
                continue
            with self.subTest(pico_pin=gp):
                for ref, pin in switches:
                    other_pin = (pin[:-1] + "B") if self.b.kind(ref) == "dip_switch" else ("2" if pin == "1" else "1")
                    self.assertEqual(self.b.net(ref, other_pin), GND,
                                     "switch %s on %s must close to ground" % (ref, gp))
                up = [r for r, o, other in resistors_on(self.b, net) if other == V3]
                # the pull-up may also sit on the cable side of the series resistor
                up += [r2 for _r, far in cable for r2, _o, other in resistors_on(self.b, far) if other == V3]
                if not up:
                    self.assertIn(gp, INTERNAL_PULLUP_GPIOS,
                                  "%s reads a switch but has no pull-up resistor and is not on the declared "
                                  "internal-pull-up list" % gp)

    def test_b15_visitor_button_input(self):
        # The button network since B.1: J4 pin 4 (BTN_EXT) has the pull-up to +3V3 ON THE CABLE
        # SIDE, then a series resistor to GP14; on the Pico side only a
        # capacitor to ground and the clamp diode. With the pull-up on the cable
        # side, a press takes BTN_EXT to 0 V and nothing on the board holds
        # GP14 up, so the series resistor can be large enough to protect the pin.
        b = self.b
        ext, pin_net = b.need("J4", "4"), b.need("U1", "GP14")
        self.assertNotEqual(ext, pin_net, "J4 pin 4 is wired straight to GP14")
        up = [(r, o) for r, o, other in resistors_on(b, ext) if other == V3]
        ser = [(r, o) for r, o, other in resistors_on(b, ext) if other == pin_net]
        self.assertEqual(len(ser), 1, "J4 pin 4 needs one series resistor to GP14")
        self.assertEqual(len(up), 1, "J4 pin 4 needs one pull-up to +3V3 on the cable side of %s" % ser[0][0])
        self.assertEqual(sorted(r for r, _ in b.members(ext)), sorted(["J4", ser[0][0], up[0][0]]),
                         "the button pin's net carries %s" % show(b.members(ext)))
        caps = [c for c in b.of_kind("capacitor") if {b.net(c, "1"), b.net(c, "2")} == {pin_net, GND}]
        clamps = [d for d in b.of_kind("diode") if pin_net in (b.net(d, "A"), b.net(d, "K"))]
        self.assertEqual(len(caps), 1, "GP14 needs one capacitor to ground, on the Pico side of %s" % ser[0][0])
        self.assertEqual(len(clamps), 1, "GP14 needs its clamp diode")
        # "in parallel with nothing else on BTN_IN": no pull resistor, nothing extra
        self.assertEqual(sorted(r for r, _ in b.members(pin_net)), sorted(["U1", ser[0][0], caps[0], clamps[0]]),
                         "GP14's net carries %s" % show(b.members(pin_net)))
        r_ser, r_up = ser[0][1], up[0][1]
        self.assertTrue(r_ser, "cannot read %s, or it is 0 ohm" % ser[0][0])
        self.assertTrue(r_up, "cannot read %s, or it is 0 ohm" % up[0][0])
        # Pressed: BTN_EXT is at 0 V. The only thing lifting GP14 is the Pico's
        # own pull-up (32k at its strongest), working against the series resistor.
        pressed = 3.3 * r_ser / (r_ser + PICO_PULL_MIN)
        self.assertLess(pressed, PICO_LOW_MAX,
                        "pressed, GP14 sits at %.2f V against the Pico's internal pull-up: not a LOW" % pressed)
        # (b45 repeats this with the Pico 2 input leakage and the clamp's leakage added.)
        # Released: must read HIGH even before the code runs, when the Pico's
        # pin still has its reset pull-DOWN.
        released = 3.3 * PICO_RESET_PULLDOWN / (PICO_RESET_PULLDOWN + r_up + r_ser)
        self.assertGreaterEqual(released, PICO_HIGH_MIN,
                                "released, GP14 only reaches %.2f V against the reset pull-down" % released)
        self.assertGreaterEqual(3.3 / r_up, 0.0001, "under 0.1 mA through the button contact is too little to rely on")
        farads = parse_capacitance(b.value(caps[0]))
        self.assertIsNotNone(farads, "cannot read %s value %r" % (caps[0], b.value(caps[0])))
        tau = (r_up + r_ser) * farads
        self.assertTrue(0.2e-3 <= tau <= 20e-3,
                        "(%s + %s) x %s gives a %.3g s time constant; a press would be missed or smeared"
                        % (up[0][0], ser[0][0], caps[0], tau))

    # ---- revisions B.1 and B.2: cable faults on the two button inputs -------------------

    def _offboard_inputs(self):
        """Connector pins that lead to a Pico pin, straight or through one resistor.

        Returns [(connector, pin, Pico pin, series resistor or None)]. The spare
        header's declared bare pins are left out."""
        found = []
        for gp, net in gpios(self.b):
            for ref, pin in self.b.members(net):
                if self.b.kind(ref) == "connector" and (ref, pin) not in DIRECT_GPIO_CONNECTOR_PINS:
                    found.append((ref, pin, gp, None))
            for r, _o, other in resistors_on(self.b, net):
                if other in (GND, V3, None):
                    continue
                for ref, pin in self.b.members(other):
                    if self.b.kind(ref) == "connector":
                        found.append((ref, pin, gp, r))
        return sorted(found)

    def test_b40_button_pins_have_only_ground_beside_them(self):
        # On a terminal block a stray strand or a slipped screwdriver bridges
        # NEIGHBOURING pins. If ground is the only neighbour of a button pin,
        # the worst a slip can do is "press the button".
        found = self._offboard_inputs()
        with self.subTest(check="which connector pins are button inputs"):
            self.assertEqual([(r, p, gp) for r, p, gp, _ in found], [("J4", "4", "GP14"), ("J8", "1", "GP15")],
                             "the visitor button comes in on J4 pin 4 and the staff plug on J8 pin 1")
        for ref, pin, gp, _ in found:
            with self.subTest(pin="%s.%s" % (ref, pin)):
                pins = self.b.pins(ref)
                self.assertTrue(str(pin).isdigit(), "connector pins are numbered")
                beside = [str(int(pin) + step) for step in (-1, 1) if str(int(pin) + step) in pins]
                self.assertTrue(beside, "%s pin %s has no neighbour at all, so no ground return beside it" % (ref, pin))
                for other in beside:
                    self.assertEqual(pins[other], GND,
                                     "%s pin %s sits beside the button pin %s and carries %s, not ground"
                                     % (ref, other, pin, pins[other]))

    BUTTON_PINS = (("J4", "4", "GP14"), ("J8", "1", "GP15"))

    def test_b41_clamp_diodes_face_the_3v3_rail_and_never_conduct_in_normal_use(self):
        b = self.b
        rail = b.need("U1", "3V3")
        for _ref, _pin, gp in self.BUTTON_PINS:
            with self.subTest(pico_pin=gp):
                pin_net = b.need("U1", gp)
                clamps = [d for d in b.of_kind("diode") if pin_net in (b.net(d, "A"), b.net(d, "K"))]
                self.assertEqual(len(clamps), 1, "%s needs exactly one clamp diode" % gp)
                d = clamps[0]
                self.assertEqual((b.net(d, "A"), b.net(d, "K")), (pin_net, rail),
                                 "%s must have its ANODE on %s and its CATHODE on +3V3. The other way round it "
                                 "feeds 3.3 V into the pin and the button can never pull it low; on any other "
                                 "rail it does not clamp at 3.3 V" % (d, gp))
                # Normal use: everything that can drive the pin's net (through any
                # resistor, jumper or switch) must be at or below +3V3. Then the
                # anode is never above the cathode and the diode never conducts.
                seen = search(build(b, DC_ANY, skip=(d,)), [pin_net], stop=(GND, V3))
                for n in sorted(seen):
                    if n in self._hot_nets():
                        self.fail("%s would conduct in normal use: %s" % (d, route(seen, n)))
        # And the mirror image, for every Pico pin: no diode may feed a pin from a rail.
        fwd = build(b, {"DIODE": "fwd"})
        for source in (V3, V5, V12, "VSYS"):
            seen = search(fwd, [source])
            for gp, net in gpios(b):
                with self.subTest(source=source, pico_pin=gp):
                    self.no_path(seen, net, "a diode feeds %s from %s" % (gp, source))

    def _wrong_voltage(self, ref, pin, gp):
        # 5 V or 12 V wired to a button pin by mistake. The series resistor
        # limits the current, the clamp diode carries it into +3V3 and holds the
        # Pico pin at 3.3 V plus its own drop: under the pin's 3.8 V absolute
        # maximum. The current tipped into +3V3 (clamp, plus any pull-up on the
        # cable side) must stay under what the Pico always draws, or the 3.3 V
        # rail itself would rise.
        for volts in MISWIRE_VOLTS:
            with self.subTest(volts=volts):
                text, res = miswire_line(self.b, ref, pin, gp, volts)
                self.assertIsNotNone(res["clamp"], "%s has no clamp diode from the pin to +3V3. %s" % (gp, text))
                self.assertEqual(res["problems"], [], text)

    def test_b42_wrong_voltage_on_the_visitor_button_pin_cannot_hurt_gp14(self):
        self._wrong_voltage("J4", "4", "GP14")

    def test_b43_wrong_voltage_on_the_staff_plug_cannot_hurt_gp15(self):
        # Failed up to revision B.2 (1k and no clamp). B.3 gave the staff plug
        # the visitor button's protection, so the same limits now apply.
        self._wrong_voltage("J8", "1", "GP15")

    def test_b45_every_low_on_a_pico_input_survives_the_leakage_budget(self):
        # Section 3, erratum RP2350-E9: a Pico 2 input can push out up to
        # 120 uA. Whatever pulls an input LOW has to sink that, plus the
        # internal pull-up at its strongest (3.3 V / 32k = 103 uA), plus the
        # reverse leakage of a clamp diode on the pin, and still leave the pin
        # under 0.8 V with 0.25 V to spare. Through a resistor R the pin sits
        # at (sum of those currents) x R. (Pull-down resistors: see b49.)
        b = self.b
        rail = b.need("U1", "3V3")
        limit = PICO_LOW_MAX - LOW_SPARE
        pico = dict((net, gp) for gp, net in gpios(b))
        direct, through = set(), set()
        # (1) Inputs switched straight to ground: no resistance at all in the way.
        for e in elements(b):
            if e.type != "SWITCH":
                continue
            with self.subTest(switch=e.label):
                ends = {e.a, e.b}
                self.assertIn(GND, ends, "%s must close to ground" % e.label)
                hot = sorted(ends - {GND})
                self.assertTrue(len(hot) == 1 and hot[0] in pico,
                                "%s must sit straight on a Pico pin with no series resistance; it is on %s"
                                % (e.label, hot))
                direct.add(pico[hot[0]])
        # (2) Inputs pulled low through a resistor: the button plugs.
        for gp, net in gpios(b):
            for r, ohms, other in resistors_on(b, net):
                if other in (GND, rail, None) or not any(b.kind(m[0]) == "connector" for m in b.members(other)):
                    continue
                with self.subTest(pico_pin=gp, resistor=r):
                    through.add(gp)
                    self.assertTrue(ohms, "cannot read %s, or it is 0 ohm (no series resistor at all)" % r)
                    amps = E9_LEAK_A + 3.3 / PICO_PULL_MIN
                    for d in b.of_kind("diode", "zener", "led"):
                        if net in (b.net(d, "A"), b.net(d, "K")):
                            kind = clamp_type(b.value(d))
                            self.assertIsNotNone(kind, "%s on %s is %r, not an allowed low-leakage clamp diode (%s). "
                                                 "A power Schottky such as the 1N5819 can leak enough when warm to "
                                                 "hold the pin high while the button is pressed"
                                                 % (d, gp, b.value(d), ", ".join(sorted(CLAMP_DIODES))))
                            amps += CLAMP_DIODES[kind]["leak"]
                    for r2, o2, other2 in resistors_on(b, net):
                        if other2 == rail and o2:
                            amps += 3.3 / o2        # a pull-up on the pin itself must be overcome too
                    level = amps * ohms
                    self.assertLess(level, limit,
                                    "%s is pulled LOW through %s (%g ohm): %.0f uA x %g ohm = %.2f V. It must stay "
                                    "under %.2f V (0.8 V with %.2f V to spare)"
                                    % (gp, r, ohms, amps * 1e6, ohms, level, limit, LOW_SPARE))
        with self.subTest(check="which pins are inputs"):
            self.assertEqual(sorted(through), ["GP14", "GP15"],
                             "the two button plugs reach GP14 and GP15 through one resistor each")
            self.assertEqual(sorted(direct, key=lambda g: int(g[2:])), ["GP6", "GP7", "GP8", "GP9", "GP15"],
                             "SW1 and the four DIP positions switch their pins straight to ground")
    def test_b49_every_pull_down_on_a_pico_pin_is_strong_enough_and_light_enough(self):
        # R14 to R17 hold the rings' and the UV switch's control lines LOW
        # while the Pico is not driving them.
        #   Strong enough: section 3 allows 8.2k at most on a Pico 2 pin, and
        #   the 120 uA the pin can push out must leave the line under 0.8 V
        #   (120 uA x R). At 0.8 V and above the level shifter may read HIGH
        #   and switch the UV light on by itself.
        #   Light enough: driving the line HIGH, the Pico sources 3.3 V / R,
        #   which must stay under 1 mA.
        b = self.b
        found = set()
        for gp, net in gpios(b):
            downs = [(r, o) for r, o, other in resistors_on(b, net) if other == GND]
            for r, ohms in downs:
                with self.subTest(pico_pin=gp, pull_down=r):
                    found.add(gp)
                    self.assertTrue(ohms, "cannot read %s, or it is 0 ohm" % r)
                    self.assertLessEqual(ohms, E9_PULLDOWN_MAX,
                                         "%s pulls %s low through %r: section 3 allows 8.2k at most on a Pico 2 pin"
                                         % (r, gp, b.value(r)))
                    self.assertLess(E9_LEAK_A * ohms, PICO_LOW_MAX,
                                    "%s on %s: 120 uA x %g ohm = %.2f V, which is not under 0.8 V"
                                    % (r, gp, ohms, E9_LEAK_A * ohms))
            if downs and all(o for _r, o in downs):
                with self.subTest(pico_pin=gp, check="load when driving HIGH"):
                    amps = sum(3.3 / o for _r, o in downs)
                    self.assertLess(amps, DRIVE_LOAD_MAX_A,
                                    "%s driving HIGH sources %.2f mA into %s (limit %.0f mA)"
                                    % (gp, amps * 1000, ", ".join(r for r, _o in downs), DRIVE_LOAD_MAX_A * 1000))
        with self.subTest(check="which pins have a pull-down"):
            self.assertEqual(sorted(found), ["GP16", "GP17", "GP18", "GP19"],
                             "the four level-shifter inputs, and only they, are pulled down")


class B4_SoundBoardAndAudio(WiringCase):

    LINES = {"T0": "GP4", "T1": "GP2", "T2": "GP3", "RST": "GP5"}   # note: not in numeric order

    def _line(self, sfx_pin):
        """(series ref, series ohms, pico net, pull-up ref, pull-up ohms) for one control line."""
        sfx_net = self.b.need("U2", sfx_pin)
        rs = resistors_on(self.b, sfx_net)
        self.assertEqual(len(self.b.members(sfx_net)), 2,
                         "sound board %s net %s must hold the pin and one resistor, not %s"
                         % (sfx_pin, sfx_net, show(self.b.members(sfx_net))))
        self.assertEqual(len(rs), 1, "sound board %s has no series resistor" % sfx_pin)
        ser, r_ser, pico_net = rs[0]
        ups = [(r, o) for r, o, other in resistors_on(self.b, pico_net) if other == V3]
        self.assertEqual(len(ups), 1, "%s needs exactly one pull-up to +3V3 on the Pico side" % pico_net)
        return ser, r_ser, pico_net, ups[0][0], ups[0][1]

    def test_b16_each_control_line_is_pullup_plus_one_1k_and_nothing_else(self):
        for sfx_pin, gp in sorted(self.LINES.items()):
            with self.subTest(line=sfx_pin):
                ser, r_ser, pico_net, up, r_up = self._line(sfx_pin)
                self.assertEqual(self.b.net("U1", gp), pico_net,
                                 "sound board %s must come from Pico %s" % (sfx_pin, gp))
                self.assertEqual(sorted(self.b.members(pico_net)),
                                 sorted([("U1", gp)] + [m for m in self.b.members(pico_net) if m[0] in (ser, up)]),
                                 "%s carries something else: %s" % (pico_net, show(self.b.members(pico_net))))
                self.assertEqual(len(self.b.members(pico_net)), 3)
                self.assertTrue(close(r_ser, 1e3), "%s must be 1k, is %r" % (ser, self.b.value(ser)))
                self.assertTrue(close(r_up, 10e3), "%s must be 10k, is %r" % (up, self.b.value(up)))

    def test_b17_control_lines_idle_high_at_pico_reset_and_pull_low_cleanly(self):
        # Triggers are active LOW. While the Pico boots, its pin is an input with
        # a weak pull-DOWN (36k worst case): the board's pull-up must win, or a
        # sound plays (or the sound board resets) at every power-up.
        for sfx_pin in sorted(self.LINES):
            with self.subTest(line=sfx_pin):
                ser, r_ser, pico_net, up, r_up = self._line(sfx_pin)
                self.assertIsNotNone(r_ser)
                self.assertIsNotNone(r_up)
                idle = 3.3 * PICO_RESET_PULLDOWN / (PICO_RESET_PULLDOWN + r_up)
                self.assertGreaterEqual(idle, 0.7 * 3.3,
                                        "at reset %s idles at %.2f V: pull-up %s is too weak" % (pico_net, idle, up))
                low = 3.3 * r_ser / (r_ser + SFX_PULLUP)
                self.assertLessEqual(low, 0.3 * 3.3,
                                     "driven low, the sound board pin only falls to %.2f V through %s" % (low, ser))
                self.assertLessEqual(3.3 / r_up, 0.004, "pull-up %s asks the Pico pin to sink too much" % up)

    def test_b18_act_line_reaches_the_pico_only_through_the_open_jumper(self):
        act = self.b.need("U2", "ACT")
        jumpers = [j for j in self.b.of_kind("jumper2") if act in (self.b.net(j, "1"), self.b.net(j, "2"))]
        self.assertEqual(len(jumpers), 1, "ACT goes to one 2-pad jumper")
        jp = jumpers[0]
        far = [n for n in (self.b.net(jp, "1"), self.b.net(jp, "2")) if n != act]
        self.assertEqual(len(far), 1)
        self.assertEqual(sorted(self.b.members(act)), sorted([("U2", "ACT")] + [m for m in self.b.members(act) if m[0] == jp]))
        self.assertEqual(sorted(r for r, _ in self.b.members(far[0])), sorted(["U1", jp]),
                         "the far side of %s carries %s" % (jp, show(self.b.members(far[0]))))
        self.assertEqual(self.b.net("U1", "GP20"), far[0], "ACT belongs on GP20")
        self.assertEqual(str(self.b.part(jp).get("default", "")).strip().lower(), "open")
        self.assertEqual(self.b.net("U2", "VIN"), V5, "the sound board runs from +5V (3 to 5.5 V part)")

    def test_b19_audio_path_and_mix(self):
        left, right = self.b.need("U2", "L"), self.b.need("U2", "R")
        self.assertNotEqual(left, right, "the two sound board outputs are shorted together")
        rl = resistors_on(self.b, left)
        rr = resistors_on(self.b, right)
        self.assertEqual((len(rl), len(rr)), (1, 1), "each output needs its one mixing resistor")
        self.assertEqual(rl[0][2], rr[0][2], "the two mixing resistors must meet on one net")
        mix = rl[0][2]
        self.assertTrue(close(rl[0][1], 1e3) and close(rr[0][1], 1e3), "mixing resistors are 1k each")
        j3 = [self.b.need("J3", p) for p in ("1", "2", "3")]
        self.assertEqual(j3[1], GND, "J3's middle pin is the audio ground")
        island = {left, right, mix, j3[0], j3[2]}
        self.assertEqual(len(island), 5)
        # the audio nets are joined to nothing but each other
        seen = search(build(self.b, DC_ANY), sorted(island), stop=(GND,))
        self.assertEqual(sorted(set(seen) - island), [], "audio is joined to something else")
        for n in sorted(island):
            for ref, pin, kind in self.b.kinds_on(n):
                self.assertIn(kind, ("module", "resistor", "jumper3", "connector"),
                              "%s.%s does not belong on audio net %s" % (ref, pin, n))
                self.assertIn(ref, ("U2", "J3") if kind in ("module", "connector") else (ref,))
        # what the amplifier sees for each legal jumper setting
        jp = {}
        for ref in self.b.of_kind("jumper3"):
            jp[self.b.need(ref, "C")] = (ref, self.b.need(ref, "A"), self.b.need(ref, "B"))
        self.assertEqual(sorted(jp), sorted([j3[0], j3[2]]), "each amp input comes from one 3-pad jumper")
        for amp_in, direct in ((j3[0], left), (j3[2], right)):
            ref, side_a, side_b = jp[amp_in]
            self.assertEqual((side_a, side_b), (direct, mix),
                             "%s: side A is the direct channel, side B is the mix" % ref)
            self.assertEqual(jumper3_side(self.b.part(ref).get("default")), "B",
                             "%s ships bridged to the MIX side" % ref)


class B5_Speaker(WiringCase):

    def test_b20_speaker_nets_touch_only_j10_and_j11(self):
        # The amplifier output is BRIDGED: both wires swing, neither is ground.
        # Either one touching ground or anything else shorts the amplifier.
        p_in, n_in = self.b.need("J10", "1"), self.b.need("J10", "2")
        p_out, n_out = self.b.need("J11", "1"), self.b.need("J11", "2")
        self.assertEqual((p_in, n_in), (p_out, n_out), "J10 and J11 must be wired straight through, pin for pin")
        self.assertNotEqual(p_in, n_in, "the two speaker wires are shorted together")
        for name in ("SPK_P", "SPK_N"):
            with self.subTest(net=name):
                self.assertEqual(sorted(r for r, _ in self.b.members(name)), ["J10", "J11"],
                                 "%s carries %s" % (name, show(self.b.members(name))))
        for ref in ("J10", "J11"):
            for pin, n in sorted(self.b.pins(ref).items()):
                with self.subTest(part=ref, pin=pin):
                    self.assertIn(n, ("SPK_P", "SPK_N"), "%s.%s is on %s" % (ref, pin, n))
        seen = search(build(self.b, dict(DC_ANY, CAP="both", ECAP="both")), [p_in, n_in])
        self.assertEqual(sorted(seen), sorted([p_in, n_in]), "a part joins the speaker wires to something")


class B6_ReversePlug(WiringCase):
    """decisions.md section 3: the board must survive a reversed plug on the 12 V input.

    Revision B.5 has ONE supply input (the jack J1, with the screw terminal J1B
    in parallel). Two branches leave it, each through its own fuse and its own
    reverse guard: the board and amplifier (F1, Q1) and the UV light (F2, Q3).

    Model: diodes, zeners (forward only), the LED and each MOSFET's body diode
    are one-way links; resistors under 1k and the fuses are two-way links;
    resistors of 1k or more block (they limit the current to harmless
    milliamps); MOSFET channels are OPEN (a correctly wired guard is off when
    the supply is reversed); jumpers and switches count as closed.

    A plug pushed into the wrong socket (12V IN and UV OUT are the same size)
    is not a requirement of section 3; tests/sim works those cases out.
    """

    def _ahead(self):
        """The input net and the far side of each of its fuses: the copper ahead of the two guards."""
        return set(search(build(self.b, {"FUSE": "both"}), [self.b.need("J1", "1")]))

    def test_b21_main_input_reversed_literal_search(self):
        # GND positive, VIN_RAW negative. A path here is a dead short of the
        # 12 V supply through silicon: for example a "protection" diode put
        # straight across the input, or Q1 bypassed together with any
        # diode-like part from ground up to the rail.
        # NOTE: in this literal model nothing on the correct board links GND to
        # the +12V rail, so this search alone does NOT notice Q1 fitted
        # backwards or bridged. b23 and b24 exist for that.
        self.no_path(search(build(self.b, REVERSE), [GND]), "VIN_RAW", "a reversed main plug conducts")

    def test_b22_uv_branch_stays_dead_with_the_plug_reversed(self):
        # GND positive, the input negative. The danger is real here: Q2's body
        # diode (source to drain) and the flyback diode D4 form a ready-made
        # chain from ground to the lamp's plus terminal. Only Q3 stands
        # between that chain and the UV fuse F2, which in B.5 sits straight on
        # the 12 V input. F2 is a two-way link in this model, so it hides
        # nothing: Q3 missing, bridged, or fitted drain-for-source shows up as
        # a path from ground to the input.
        seen = search(build(self.b, REVERSE), [GND])
        for net in sorted(self._ahead()):
            self.no_path(seen, net, "a reversed plug conducts (reaches %s, ahead of the guards)" % net)

    def test_b23_main_input_reversed_with_the_loads_in_the_picture(self):
        # Same search, but now the parts that hang between ground and a supply
        # rail also conduct, as they really do when their rail is dragged
        # negative: the electrolytics, the regulator, the logic chip, the
        # modules and the amplifier. A path means those parts take the reversed
        # supply and die: Q1 fitted drain-for-source (its body diode then
        # points OUT of the rail) or Q1 bridged.
        seen = search(build(self.b, REVERSE_WITH_LOADS), [GND])
        self.no_path(seen, "VIN_RAW", "a reversed main plug feeds the loads backwards")
        for net in sorted(self._ahead()):
            self.no_path(seen, net, "a reversed plug conducts through the board (reaches %s)" % net)

    def test_b24_a_reversed_input_can_drag_nothing_behind_the_guard_negative(self):
        # The other way to ask it: which nets can push current INTO the input
        # terminal when it is the most negative point? Only the input itself
        # and the short pieces between its fuses and their guards.
        adj = build(self.b, REVERSE)
        inp = self.b.need("J1", "1")
        allowed = {inp}
        for f in self.b.of_kind("fuse"):
            ends = {self.b.net(f, "1"), self.b.net(f, "2")}
            if inp in ends:
                allowed |= ends
        exposed = sorted(n for n in self.b.nets() if n not in allowed and inp in search(adj, [n]))
        self.assertEqual(exposed, [], "with the plug reversed these nets are dragged negative: %s" % exposed)

    def test_b25_guards_face_the_right_way_and_power_gets_through(self):
        # Drain toward the plug, source toward the load: the body diode then
        # lets a correct supply through to lift the source, which turns the
        # channel on. B.5: two guards hang on the input through their fuses,
        # one feeding the 12 V rail, one feeding UV OUT's centre pin.
        fwd = build(self.b, {"FUSE": "both"})
        inp = self.b.need("J1", "1")
        near = search(fwd, [inp])
        guards = sorted(q for q in self.b.of_kind("pmos") if self.b.net(q, "D") in near)
        self.assertEqual(len(guards), 2, "two P-MOSFETs must have their DRAIN on the input side (Q1 for the board, "
                         "Q3 for the UV light), found %s" % (guards or "none"))
        want = {self.b.need("J2", "1"): "the 12 V rail (J2 pin 1)", self.b.need("J7", "1"): "UV OUT's centre (J7 pin 1)"}
        got = sorted(self.b.net(q, "S") for q in guards)
        self.assertEqual(got, sorted(want), "the guards' sources must feed %s; they feed %s"
                         % (" and ".join(want.values()), got))
        seen = search(build(self.b, POWER_FORWARD), [inp])
        for ref, pin in (("J2", "1"), ("U3", "VIN"), ("U3", "VOUT"), ("U2", "VIN"), ("U4", "14"),
                         ("U1", "VSYS"), ("J4", "1"), ("J5", "1"), ("J6", "1"), ("J7", "1")):
            with self.subTest(supply_pin="%s.%s" % (ref, pin)):
                self.assertIn(self.b.need(ref, pin), seen, "no power path from the jack to %s.%s" % (ref, pin))


class B7_PowerTree(WiringCase):

    # B.5: the UV branch hangs off the 12 V input, so its supply nets belong to
    # the input's group. b28 and b47 keep the two branches apart.
    GROUPS = (("VIN_RAW", "VIN_FUSED", V12, "UV_PSU_P", "UV_LIGHT_P"), (V5,), ("VSYS",), (V3,))
    ALLOWED = ((V5, "VSYS"),)   # the regulator output feeds the Pico through D3

    def test_b26_no_dead_short_with_every_switch_closed_and_every_mosfet_on(self):
        # Normal polarity. Diodes conduct forward, MOSFET channels and all
        # switches and jumpers are closed, resistors under 100 ohm are wires.
        # A path from a supply to ground is a short that happens in ordinary
        # use: the flyback diode D4 backwards (lamp supply shorted through Q2
        # every time the UV turns on), a switch across a rail, an LED with no
        # resistor.
        adj = build(self.b, EVERYTHING_ON)
        sources = [n for g in self.GROUPS for n in g] + [self.b.net("U4", y) for y in HC125_Y]
        for src in sources:
            if src is None:
                continue
            with self.subTest(source=src):
                self.no_path(search(adj, [src]), GND, "short from %s to ground" % src)

    def test_b27_no_rail_feeds_another_rail_backwards(self):
        # D3 backwards or bridged lets a USB-powered Pico push 5 V back into the
        # regulator output and the rings; +3V3 joined to +5V kills the Pico.
        adj = build(self.b, EVERYTHING_ON)
        for group in self.GROUPS:
            for src in group:
                seen = search(adj, [src], stop=(GND,))
                for other in self.GROUPS:
                    if other is group:
                        continue
                    for dst in other:
                        if (src, dst) in self.ALLOWED:
                            continue
                        with self.subTest(source=src, target=dst):
                            self.no_path(seen, dst, "%s feeds %s" % (src, dst))
        with self.subTest(check="the one allowed link exists"):
            self.assertIn("VSYS", search(adj, [V5]), "+5V must reach VSYS through D3")

    def test_b28_with_the_uv_fuse_out_the_uv_nets_touch_only_ground(self):
        # decisions.md 2.6 (B.5): the UV light is fed from the 12 V input
        # through its own fuse F2; apart from that fuse it shares only ground.
        # So with F2 taken out, the UV nets form an island of their own: the
        # lamp's two nets, the piece between F2 and Q3, and Q3's gate.
        b = self.b
        u = uv_branch(b)
        island = set(search(build(b, DC_ANY, skip=(u["fuse"],)), [u["lamp_p"]], stop=(GND,))) - {GND}
        want = {u["lamp_p"], u["lamp_n"], u["behind"], b.need(u["guard"], "G")}
        self.assertEqual(sorted(island), sorted(want), "the UV power island is joined to other nets")
        for rail in (V12, V5, V3, "VIN_RAW", "VIN_FUSED", "VSYS"):
            self.assertNotIn(rail, island)

    def test_b29_electrolytics_sit_where_the_regulator_needs_them_and_survive_24v(self):
        regs = self.b.of_kind("regulator")
        self.assertEqual(len(regs), 1)
        ecaps = self.b.of_kind("capacitor_polarised")
        self.assertEqual(len(ecaps), 3, "expected three electrolytics (C1, C5, C2)")
        vin, vout = self.b.need(regs[0], "VIN"), self.b.need(regs[0], "VOUT")
        worst = {vin: SUPPLY_MAX, vout: 5.0}
        size = {vin: [], vout: []}
        for c in ecaps:
            with self.subTest(part=c):
                plus = self.b.need(c, "+")
                self.assertIn(plus, worst, "%s is not across the regulator's input or output" % c)
                self.assertEqual(self.b.net(c, "-"), GND, "%s minus belongs on ground" % c)
                rating = parse_voltage(self.b.value(c))
                self.assertIsNotNone(rating, "%s value %r does not state a voltage rating, so 24 V survival "
                                     "cannot be checked" % (c, self.b.value(c)))
                self.assertGreaterEqual(rating, CAP_MARGIN * worst[plus],
                                        "%s is rated %gV but %s can sit at %gV" % (c, rating, plus, worst[plus]))
                farads = parse_capacitance(self.b.value(c))
                self.assertIsNotNone(farads, "cannot read a capacitance from %r" % self.b.value(c))
                size[plus].append(farads)
        with self.subTest(regulator_pin="VIN"):
            # The regulator asks for 10 to 22 uF right at its input; the big
            # capacitor on the same rail is there for the amplifier.
            self.assertTrue([f for f in size[vin] if REG_IN_CAP[0] <= f <= REG_IN_CAP[1]],
                            "no 10 to 22 uF electrolytic at the regulator's input")
            self.assertTrue([f for f in size[vin] if f >= 100e-6], "no bulk capacitor on the 12 V rail")
        with self.subTest(regulator_pin="VOUT"):
            # Too much capacitance on the output and a small switching regulator
            # will not start: it reads the charging current as a short.
            total = sum(size[vout])
            self.assertGreaterEqual(total, 100e-6, "the 5 V rail needs a bulk capacitor for the light rings")
            self.assertLessEqual(total, REG_OUT_CAP_MAX,
                                 "%.0f uF on the regulator output is more than it will start into" % (total * 1e6))

    def test_b30_the_input_goes_through_a_fuse_before_anything_else_one_per_branch(self):
        # B.5: one input, two branches. The input copper carries nothing but
        # the plugs and the two fuses (F1 for the board, F2 for the UV light);
        # each fuse leads straight to its own reverse guard's drain; and the UV
        # fuse sits on the input itself, not on the +12V rail (there the UV
        # current would run through F1 and Q1).
        b = self.b
        vin = b.need("J1", "1")
        self.assertEqual((b.net("J1B", "1"), b.net("J1B", "2")), (vin, b.net("J1", "2")),
                         "J1B is J1 in parallel, pin for pin")
        self.assertEqual(b.net("J1", "2"), GND, "barrel jack sleeve is ground (centre positive)")
        self.assertNotEqual(vin, GND)
        everything = dict(DC_ANY, CAP="both", ECAP="both", LOAD="both")
        fuses = [f for f in b.of_kind("fuse") if vin in (b.net(f, "1"), b.net(f, "2"))]
        self.assertEqual(len(fuses), 2, "the 12 V input must go straight to exactly two fuses (F1 for the board, F2 "
                         "for the UV light), found %s" % (fuses or "none"))
        plugs = [("J1", "1"), ("J1B", "1")]
        self.assertEqual(sorted(b.members(vin)), sorted(plugs + [m for m in b.members(vin) if m[0] in fuses]),
                         "something taps the 12 V input before the fuses: %s" % show(b.members(vin)))
        seen = search(build(b, everything, skip=tuple(fuses)), [vin])
        self.assertEqual(sorted(seen), [vin], "with %s removed the input still reaches %s" % (" and ".join(fuses), sorted(seen)))
        for f in fuses:
            with self.subTest(fuse=f):
                far = [n for n in (b.net(f, "1"), b.net(f, "2")) if n != vin]
                self.assertEqual(len(far), 1, "%s has both ends on the input net" % f)
                guards = [q for q in b.of_kind("pmos") if b.net(q, "D") == far[0]]
                self.assertEqual(sorted(r for r, _ in b.members(far[0])), sorted([f] + guards),
                                 "between fuse and guard there is only the guard's drain: %s" % show(b.members(far[0])))
                self.assertEqual(len(guards), 1, "%s must lead straight to a reverse guard's drain" % f)
        with self.subTest(check="the UV fuse sits on the 12 V input itself"):
            u = uv_branch(b)
            self.assertEqual(u["inp"], vin, "the UV fuse %s is fed from %s, not from the 12 V input %s"
                             % (u["fuse"], u["inp"], vin))

    def test_b44_regulator_is_not_held_off(self):
        # U3 sits on five holes so that a Pololu D24V22F5 also fits. Its EN pin
        # pulled low switches the regulator OFF: no 5 V, nothing works. Its PG
        # pin is an open-drain output; tied to a rail it shorts that rail to
        # ground through the chip whenever the output is not "good".
        regs = self.b.of_kind("regulator")
        self.assertEqual(len(regs), 1)
        en, pg = self.b.net(regs[0], "EN"), self.b.net(regs[0], "PG")
        self.assertIn(en, (None, self.b.net(regs[0], "VIN")),
                      "%s EN is on %s: it must be left open (or tied to VIN), never pulled low" % (regs[0], en))
        self.assertIsNone(pg, "%s PG is on %s: it must be left unconnected" % (regs[0], pg))


    # ---- revision B.5: one supply for everything, UV OUT a plain DC jack --------
    # (B.2 to B.4 had the ONE SUPPLY wire link W1 here; B.5 deleted it.)

    def _supply_paths(self):
        """(input net, lamp plus net, main fuse, main guard, UV fuse, UV guard)."""
        b = self.b
        main, lamp = b.need("J1", "1"), b.need("J7", "1")
        found = []
        for out_net in (b.need("J2", "1"), lamp):
            guards = [q for q in b.of_kind("pmos") if b.net(q, "S") == out_net]
            self.assertEqual(len(guards), 1, "one reverse guard must have its source on %s" % out_net)
            fuses = [f for f in b.of_kind("fuse") if b.net(guards[0], "D") in (b.net(f, "1"), b.net(f, "2"))]
            self.assertEqual(len(fuses), 1, "one fuse must lead to the drain of %s" % guards[0])
            found += [fuses[0], guards[0]]
        return (main, lamp) + tuple(found)

    def test_b46_no_wire_link_and_no_second_supply_input(self):
        # decisions.md section 12: W1 is gone and there is no UV supply input.
        # The only way in is 12V IN (J1, J1B). A connector anywhere ahead of
        # the reverse guards, or a second connector on the lamp's nets, would
        # be a second supply input.
        b = self.b
        with self.subTest(check="no wire link"):
            self.assertEqual(b.links(), [], "B.5 deleted the ONE SUPPLY link W1; found %s" % b.links())
        ahead = set(search(build(b, {"FUSE": "both", "LINK": "both"}), [b.need("J1", "1")]))
        with self.subTest(check="only 12V IN lands ahead of the guards"):
            plugs = sorted((r, p) for n in ahead for r, p in b.members(n) if b.kind(r) == "connector")
            self.assertEqual(plugs, [("J1", "1"), ("J1B", "1")],
                             "connector pins on the copper ahead of the reverse guards (%s): %s; only 12V IN belongs "
                             "there, anything else is a second supply input" % (", ".join(sorted(ahead)), plugs))
        for pin in ("1", "2"):
            with self.subTest(check="UV OUT pin %s is the only connector on its net" % pin):
                net = b.need("J7", pin)
                plugs = sorted((r, p) for r, p in b.members(net) if b.kind(r) == "connector")
                self.assertEqual(plugs, [("J7", pin)], "a second connector shares the lamp's net %s: %s" % (net, plugs))

    def test_b47_the_uv_light_has_its_own_fuse_and_guard_ahead_of_f1_and_q1(self):
        # Plug the right way round. The UV light is fed from the input through
        # F2 and Q3 only: take either out and it goes dark. Its current does
        # not pass F1 or Q1: take either out and it stays lit. The board still
        # hangs on its own fuse.
        main, lamp, f_main, q_main, f_uv, q_uv = self._supply_paths()
        with self.subTest(check="the 12 V input feeds the UV light"):
            self.assertIn(lamp, search(build(self.b, POWER_FORWARD), [main]),
                          "no power path from J1 to UV OUT's centre pin")
        for ref, what in ((f_uv, "its own fuse"), (q_uv, "its own reverse guard")):
            with self.subTest(check="the UV light is fed through %s" % what):
                seen = search(build(self.b, POWER_FORWARD, skip=(ref,)), [main])
                self.no_path(seen, lamp, "with %s taken out the UV light is still fed, so it bypasses %s" % (ref, what))
        for ref in (f_main, q_main):
            with self.subTest(check="the UV light's current does not pass %s" % ref):
                self.assertIn(lamp, search(build(self.b, POWER_FORWARD, skip=(ref,)), [main]),
                              "with %s taken out the UV light loses power, so its current runs through %s" % (ref, ref))
        with self.subTest(check="the board itself still hangs on its own fuse"):
            seen = search(build(self.b, POWER_FORWARD, skip=(f_main,)), [main])
            self.no_path(seen, self.b.need("J2", "1"), "with %s taken out the 12 V rail is still fed" % f_main)

    def test_b48_a_reversed_plug_leaves_both_branches_dead(self):
        # Main plug reversed: ground is positive, the input negative. Both
        # guards must hold, so only the copper AHEAD of them follows the input
        # down: the input net and the piece between each fuse and its guard.
        main, lamp, f_main, q_main, f_uv, q_uv = self._supply_paths()
        b = self.b
        ahead = {main, b.need(q_main, "D"), b.need(q_uv, "D")}
        wired = set(search(build(b, {"FUSE": "both"}), [main]))
        self.assertEqual(sorted(wired), sorted(ahead),
                         "the input is wired straight to more than the two fuses and the two guard drains")
        for rules, name in ((REVERSE, "literal"), (REVERSE_WITH_LOADS, "with the loads")):
            with self.subTest(search=name):
                adj = build(b, rules)
                exposed = sorted(n for n in b.nets() if n not in ahead and main in search(adj, [n]))
                self.assertEqual(exposed, [], "with the plug reversed these nets are dragged negative or conduct: %s"
                                 % exposed)
                for q in (q_main, q_uv):
                    self.assertNotIn(b.need(q, "S"), exposed)

    # ---- revision B.4: the bleeder R29 on the 5 V rail ---------------------------

    def _five_volt_rail(self):
        """(rail net, diode): the regulator's output, and the diode that feeds the Pico's VSYS from it."""
        b = self.b
        regs = b.of_kind("regulator")
        self.assertEqual(len(regs), 1)
        rail = b.need(regs[0], "VOUT")
        vsys = b.need("U1", "VSYS")
        feeders = [d for d in b.of_kind("diode") if b.net(d, "K") == vsys]
        self.assertEqual(len(feeders), 1, "exactly one diode must feed the Pico's VSYS pin, found %s" % feeders)
        self.assertEqual(b.net(feeders[0], "A"), rail,
                         "%s must feed VSYS from the regulator's output %s" % (feeders[0], rail))
        self.assertNotIn(rail, (GND, vsys))
        return rail, feeders[0]

    def test_b50_dead_5v_rail_is_held_near_0v_by_a_resistor_to_ground(self):
        # Pico on its USB socket only, 12 V off: VSYS sits at about 5 V, the
        # regulator is dead and D3 is reverse biased. A Schottky diode leaks
        # backwards (up to 1 mA allowed for here). With nothing to carry that
        # away the dead 5 V rail floats up to about 2 V: enough to half-power
        # the level shifter, whose output then lifts the UV switch's gate while
        # a separate UV supply is on (section 10). B.5 has no separate UV
        # supply, so that case is gone, but R29 stays and still holds the
        # dead rail low.
        # So the rail needs a plain resistor to ground:
        #   1k or less (the coordinator's bound), and
        #   leakage x resistance at or under 0.5 V (section 10). With 1 mA this
        #   second line is the tighter one: it allows 500 ohm, less the 1%.
        # The power LED with its resistor, the chips and the modules do not
        # count: each stops conducting below its own threshold voltage and
        # leaves the rail sitting there.
        b = self.b
        rail, d = self._five_volt_rail()
        found = bleeders(b, rail)
        where = ", ".join("%s to %s" % (r, other) for r, _o, other in resistors_on(b, rail)) or "none"
        self.assertTrue(found, "no resistor is wired straight from %s to ground (resistors on %s: %s). With only "
                        "USB power, what leaks back through %s lifts the dead rail"
                        % (rail, rail, where, d))
        for ref, ohms in found:
            self.assertTrue(ohms, "cannot read a resistance from %s (%r), or it is 0 ohm" % (ref, b.value(ref)))
        ohms = 1.0 / sum(1.0 / o for _r, o in found)
        names = " and ".join(r for r, _o in found)
        with self.subTest(check="1k or less"):
            self.assertLessEqual(ohms, BLEED_MAX_OHMS,
                                 "%s puts %g ohm between %s and ground; it must be 1k or less" % (names, ohms, rail))
        with self.subTest(check="dead rail stays at or under 0.5 V"):
            volts = RAIL_LEAK_A * ohms * (1 + RESISTOR_TOL)
            self.assertLessEqual(volts, DEAD_RAIL_V_MAX,
                                 "%.0f mA leaking back through %s into %g ohm (%s, +%.0f%%) lifts the dead %s rail "
                                 "to %.2f V; the limit is %.1f V"
                                 % (RAIL_LEAK_A * 1000, d, ohms, names, RESISTOR_TOL * 100, rail, volts,
                                    DEAD_RAIL_V_MAX))

    def test_b51_the_bleeder_takes_under_15_ma_from_the_live_5v_rail(self):
        # The same resistor seen in normal use: it is a load on the regulator
        # for as long as the board is on, so it must not be made too small.
        # Worst case: rail at 5.2 V, resistor 1% low. (With no bleeder at all
        # there is no load; that is b50's business, not this check's.)
        b = self.b
        rail, _d = self._five_volt_rail()
        found = bleeders(b, rail)
        for ref, ohms in found:
            self.assertTrue(ohms, "cannot read a resistance from %s (%r), or it is 0 ohm" % (ref, b.value(ref)))
        amps = sum(RAIL_5V_HIGH / (o * (1 - RESISTOR_TOL)) for _r, o in found)
        self.assertLess(amps, BLEED_LOAD_MAX_A,
                        "%s takes %.1f mA from %s at %.1f V; the limit is %.0f mA"
                        % (" and ".join(r for r, _o in found), amps * 1000, rail, RAIL_5V_HIGH,
                           BLEED_LOAD_MAX_A * 1000))


class B8_Polarity(WiringCase):
    """Every polarised part against the DC level of the nets it sits on."""

    # Normal operation at 12 V. UV_LIGHT_N is given at its lowest (lamp on).
    LEVEL = {GND: 0.0, V3: 3.3, V5: 5.0, "VSYS": 4.7, V12: 12.0, "VIN_RAW": 12.0, "VIN_FUSED": 12.0,
             "Q1_GATE": 0.0, "LED1_A": 2.0, "UV_PSU_P": 12.0, "UV_LIGHT_P": 12.0, "UV_LIGHT_N": 0.0,
             "Q3_GATE": 0.0,
             "BTN_IN": 3.3, "STAFF_BTN": 3.3}   # the button inputs at their highest (released)

    def _levels(self, ref, pin_hi, pin_lo):
        hi, lo = self.b.need(ref, pin_hi), self.b.need(ref, pin_lo)
        for n in (hi, lo):
            self.assertIn(n, self.LEVEL, "%s sits on %s, which has no defined DC level" % (ref, n))
        return self.LEVEL[hi], self.LEVEL[lo], hi, lo

    def test_b31_electrolytics_plus_to_the_rail_minus_to_ground(self):
        refs = self.b.of_kind("capacitor_polarised")
        self.assertEqual(len(refs), 3)
        for ref in refs:
            with self.subTest(part=ref):
                v_plus, v_minus, plus, minus = self._levels(ref, "+", "-")
                self.assertEqual(minus, GND, "%s minus belongs on ground" % ref)
                self.assertGreater(v_plus, v_minus, "%s is in backwards: + on %s, - on %s" % (ref, plus, minus))

    def test_b32_diodes_forward_in_the_power_path_reverse_across_the_load(self):
        refs = self.b.of_kind("diode")
        self.assertEqual(len(refs), 4, "expected four plain diodes (D3, D4, D5, D6)")
        drains = set(self.b.net(q, "D") for q in self.b.of_kind("nmos"))
        pico_nets = set(net for _gp, net in gpios(self.b))
        roles = []
        for ref in refs:
            with self.subTest(part=ref):
                v_a, v_k, a, k = self._levels(ref, "A", "K")
                if a in drains or k in drains:
                    # Flyback diode across a switched load: it must sit reverse-
                    # biased, cathode on the load's plus terminal.
                    roles.append("flyback")
                    self.assertIn(a, drains, "%s anode belongs on the switch's drain" % ref)
                    self.assertGreater(v_k, v_a, "%s is in backwards: it would short the lamp supply through the switch" % ref)
                    self.assertEqual(k, self.b.net("J7", "1"), "%s cathode belongs on the lamp's plus terminal "
                                     "(UV OUT centre pin)" % ref)
                    self.assertEqual(a, self.b.net("J7", "2"), "%s anode belongs on the lamp's minus terminal "
                                     "(UV OUT sleeve)" % ref)
                elif a in pico_nets or k in pico_nets:
                    # Clamp on a Pico pin: anode on the pin, cathode on the Pico's
                    # own 3.3 V rail, so it sits at zero or reverse bias.
                    roles.append("clamp")
                    self.assertIn(a, pico_nets, "%s is in backwards: its anode belongs on the Pico pin" % ref)
                    self.assertEqual(k, self.b.net("U1", "3V3"), "%s cathode belongs on +3V3, not %s" % (ref, k))
                    self.assertGreaterEqual(v_k, v_a, "%s would conduct in normal use" % ref)
                else:
                    # Series diode in a power path: anode on the source side.
                    roles.append("series")
                    self.assertGreater(v_a, v_k, "%s is in backwards: A on %s, K on %s" % (ref, a, k))
        self.assertEqual(sorted(roles), ["clamp", "clamp", "flyback", "series"],
                         "one diode feeds VSYS, one is the UV flyback diode, two clamp the button inputs")

    def test_b33_zeners_cathode_to_the_higher_side(self):
        refs = self.b.of_kind("zener")
        self.assertEqual(len(refs), 2, "expected two zeners (D1, D2)")
        for ref in refs:
            with self.subTest(part=ref):
                v_a, v_k, a, k = self._levels(ref, "A", "K")
                self.assertGreater(v_k, v_a, "%s is in backwards: as a plain forward diode it would hold the "
                                   "guard's gate at its source and the guard would never turn on" % ref)

    def test_b34_led_polarity_and_current(self):
        refs = self.b.of_kind("led")
        self.assertEqual(len(refs), 1)
        led = refs[0]
        a, k = self.b.need(led, "A"), self.b.need(led, "K")
        self.assertEqual(k, GND, "LED cathode belongs on ground")
        rs = resistors_on(self.b, a)
        self.assertEqual(len(rs), 1, "the LED needs one series resistor")
        self.assertEqual(sorted(r for r, _ in self.b.members(a)), sorted([led, rs[0][0]]))
        self.assertEqual(rs[0][2], V5, "the power LED hangs off +5V")
        self.assertIsNotNone(rs[0][1])
        amps = (5.0 - 2.0) / rs[0][1]
        self.assertTrue(0.001 <= amps <= 0.020, "LED current would be %.1f mA" % (amps * 1000))


class B9_ConnectorsAndNets(WiringCase):

    def test_b35_every_cable_has_a_ground_return_except_the_speaker_pair_and_uv_out(self):
        for ref in self.b.of_kind("connector"):
            with self.subTest(part=ref):
                grounds = [p for p, n in self.b.pins(ref).items() if n == GND]
                if ref in NO_GROUND_CONNECTORS:
                    self.assertEqual(grounds, [], "%s is %s and must not touch ground (pins on GND: %s)"
                                     % (ref, NO_GROUND_CONNECTORS[ref], sorted(grounds)))
                else:
                    self.assertTrue(grounds, "%s has no ground pin" % ref)

    def test_b36_connector_pins_do_the_job_printed_next_to_them(self):
        # Follows the copper from each connector pin to the part that gives the
        # pin its meaning, so a swapped pair is caught by function, not by name.
        b = self.b
        with self.subTest(connector="J7 UV OUT"):
            # B.5: a DC jack. Centre (pin 1) = lamp plus from the UV guard's
            # source; sleeve (pin 2) = lamp minus, switched by Q2; pin 3 is the
            # jack's switch contact and stays empty.
            self.assertIsNone(b.net("J7", "3"), "J7 pin 3 is the jack's switch contact and stays unconnected")
            centre, sleeve = b.need("J7", "1"), b.need("J7", "2")
            self.assertNotEqual(sleeve, GND, "J7 sleeve (pin 2) is the lamp's switched minus, NOT ground: on ground "
                                "the lamp sits across 12 V at full and cannot be dimmed")
            guard = [q for q in b.of_kind("pmos") if b.net(q, "S") == centre]
            self.assertEqual(len(guard), 1, "J7 centre (pin 1, lamp plus) comes from the UV guard's source")
            fuses = [f for f in b.of_kind("fuse") if b.net(guard[0], "D") in (b.net(f, "1"), b.net(f, "2"))]
            self.assertEqual(len(fuses), 1, "the UV guard's drain is fed through the UV fuse")
            self.assertIn(b.need("J1", "1"), (b.net(fuses[0], "1"), b.net(fuses[0], "2")),
                          "the UV fuse %s is fed from the 12 V input (J1 pin 1)" % fuses[0])
            sw = [q for q in b.of_kind("nmos") if b.net(q, "D") == sleeve]
            self.assertEqual(len(sw), 1, "J7 sleeve (pin 2, lamp minus) goes to the switch's drain")
            self.assertEqual(b.net(sw[0], "S"), GND, "the UV switch %s is a low-side switch" % sw[0])
        with self.subTest(connector="J2 AMP PWR"):
            guard = [q for q in b.of_kind("pmos") if b.net(q, "S") == b.need("J2", "1")]
            self.assertEqual(len(guard), 1, "the amplifier is fed from behind the reverse guard")
            self.assertEqual(b.net("J2", "2"), GND)
            regs = b.of_kind("regulator")
            self.assertEqual(b.net("J2", "1"), b.net(regs[0], "VIN") if regs else None,
                             "amplifier and regulator share the protected 12 V rail")
        with self.subTest(connector="ring connectors"):
            reg_out = b.net(b.of_kind("regulator")[0], "VOUT") if b.of_kind("regulator") else None
            for ref, power, ground, data in (("J5", "1", "3", "2"), ("J6", "1", "3", "2"), ("J4", "1", "3", "2")):
                self.assertEqual(b.net(ref, power), reg_out, "%s pin %s is the ring's 5 V" % (ref, power))
                self.assertEqual(b.net(ref, ground), GND, "%s pin %s is the ring's ground" % (ref, ground))
                self.assertNotIn(b.net(ref, data), (reg_out, GND, None), "%s pin %s is the ring's data" % (ref, data))
        with self.subTest(connector="J8 STAFF BTN"):
            self.assertEqual(b.net("J8", "2"), GND)
            staff = b.need("U1", "GP15")
            links = [r for r, _o, other in resistors_on(b, b.need("J8", "1")) if other == staff]
            self.assertEqual(len(links), 1, "J8 pin 1 reaches GP15 through one series resistor")
            self.assertIn(staff, [b.net(sw, p) for sw in b.of_kind("tactile_switch") for p in ("1", "2")],
                          "the on-board staff button sits on GP15 itself")
        with self.subTest(connector="J9 SPARE"):
            self.assertEqual((b.net("J9", "1"), b.net("J9", "2")), (b.net("U1", "3V3"), V5))
            for (ref, pin), gp in sorted(DIRECT_GPIO_CONNECTOR_PINS.items()):
                if ref == "J9":
                    self.assertEqual(b.net(ref, pin), b.need("U1", gp), "J9 pin %s carries %s" % (pin, gp))
            self.assertIs(b.part("J9").get("fitted"), False, "J9 is not fitted")
        with self.subTest(connector="test points"):
            got = sorted(b.net(tp, "1") for tp in b.of_kind("testpoint"))
            self.assertEqual(got, sorted([V12, V5, V3, GND]), "one test point on each rail")

    def test_b37_every_ground_pin_of_every_module_is_grounded(self):
        for ref in self.b.of_kind("module", "regulator"):
            pins = [p for p in self.b.pins(ref) if "GND" in str(p).upper()]
            with self.subTest(part=ref):
                self.assertTrue(pins, "%s lists no ground pin" % ref)
                for p in sorted(pins):
                    self.assertEqual(self.b.net(ref, p), GND, "%s pin %s must be on GND" % (ref, p))
        with self.subTest(part="U1"):
            self.assertEqual(len([p for p in self.b.pins("U1") if "GND" in str(p).upper()]), 8,
                             "the Pico has seven GND pins and AGND")
        with self.subTest(part="U4"):
            self.assertEqual(self.b.net("U4", HC125_GND), GND)

    def test_b38_no_net_has_only_one_pin(self):
        lonely = sorted(n for n, m in self.b.nets().items()
                        if len(m) < 2 and n not in INTENDED_SINGLE_PIN_NETS)
        self.assertEqual(lonely, [], "nets that go nowhere: %s"
                         % ", ".join("%s (%s)" % (n, show(self.b.members(n))) for n in lonely))

    def test_b39_no_part_is_shorted_out_or_left_half_connected(self):
        two = {"resistor": ("1", "2"), "capacitor": ("1", "2"), "fuse": ("1", "2"),
               "tactile_switch": ("1", "2"), "jumper2": ("1", "2"), "capacitor_polarised": ("+", "-"),
               "diode": ("A", "K"), "zener": ("A", "K"), "led": ("A", "K"),
               "pmos": ("G", "D", "S"), "nmos": ("G", "D", "S"), "jumper3": ("A", "C", "B"),
               "regulator": ("VIN", "GND", "VOUT"), "testpoint": ("1",)}
        for name in LINK_KINDS:
            two[name] = ("1", "2")
        for ref in sorted(self.b.parts):
            kind = self.b.kind(ref)
            with self.subTest(part=ref):
                if kind in two:
                    nets = [self.b.net(ref, p) for p in two[kind]]
                    self.assertNotIn(None, nets, "%s has an unconnected pin" % ref)
                    self.assertEqual(len(set(nets)), len(nets), "%s has two pins on the same net: %s" % (ref, nets))
                elif kind == "dip_switch":
                    for pin, n in sorted(self.b.pins(ref).items()):
                        self.assertIsNotNone(n, "%s pin %s is unconnected" % (ref, pin))
                        if str(pin).endswith("A"):
                            self.assertNotEqual(n, self.b.net(ref, str(pin)[:-1] + "B"),
                                                "%s position %s is shorted" % (ref, str(pin)[:-1]))
                elif kind == "connector":
                    seen = {}
                    for pin, n in sorted(self.b.pins(ref).items()):
                        if n is None:
                            self.assertIn((ref, pin), INTENDED_OPEN_CONNECTOR_PINS, "%s pin %s is unconnected" % (ref, pin))
                        elif n != GND:
                            self.assertNotIn(n, seen, "%s pins %s and %s are both on %s" % (ref, seen.get(n), pin, n))
                            seen[n] = pin


# =============================================================================

def layer_counts():
    """(A, B, S) test-method counts, for the report."""
    counts = collections.Counter()
    for name, obj in sorted(globals().items()):
        if isinstance(obj, type) and issubclass(obj, unittest.TestCase) and name[0] in "ABS" and name[1:2] in "0123456789_":
            counts[name[0]] += len([m for m in dir(obj) if m.startswith("test_")])
    return counts["A"], counts["B"], counts["S"]


if __name__ == "__main__":
    if not os.path.isfile(netlist_path()):
        sys.stderr.write(
            "\nNETLIST FILE MISSING: %s\n"
            "Nothing was checked. Write the wiring list there, or set the NETLIST "
            "environment variable to its path.\n\n" % netlist_path())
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
    print_findings()
    unittest.main()
