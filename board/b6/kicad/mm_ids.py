"""Fixed identifiers shared by make_schematic.py and make_board.py.

KiCad links a footprint on the board to its symbol in the schematic by the symbol's UUID (the footprint's "path").
Both scripts derive that UUID from the reference with the same function, so the link holds every time either file is
rebuilt, and a routed board made from build/unrouted.kicad_pcb stays linked to a regenerated schematic.
"""
import uuid

NS = uuid.UUID('6d6d6d6d-2d6d-4d69-8c6c-6970642d6234')   # this project's own namespace; never change it

ROOT_SHEET = str(uuid.uuid5(NS, 'root-sheet'))


def symbol_uuid(ref, unit=1):
    """UUID of the schematic symbol (one per unit) for part `ref`."""
    return str(uuid.uuid5(NS, 'symbol/%s/%d' % (ref, unit)))


def footprint_path(ref):
    """The board footprint's path: root sheet + the UUID of the symbol's first unit."""
    return '/' + symbol_uuid(ref, 1)


def item_uuid(*parts):
    """UUID for any other schematic item (labels, pins, frames), stable from run to run."""
    return str(uuid.uuid5(NS, '/'.join(str(p) for p in parts)))
