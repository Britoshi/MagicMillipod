"""Reads and writes KiCad's s-expression files (schematics, symbol libraries, netlists). Used by make_schematic.py
and sch_check.py."""
import re

TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


class Q(str):
    """A quoted string (written back with quotes)."""


def _unescape(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), s)


def parse(text):
    stack, cur, pos, n = [], [], 0, len(text)
    while pos < n:
        m = TOK.match(text, pos)
        if not m:
            if not text[pos:].strip():
                break
            raise ValueError('cannot read s-expression at %d: %r' % (pos, text[pos:pos + 40]))
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done, cur = cur, stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(Q(_unescape(m.group(3))))
        else:
            cur.append(m.group(4))
    return cur


def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def dump(node, ind=0):
    pad = '\t' * ind
    if not isinstance(node, list):
        return pad + (q(node) if isinstance(node, Q) else str(node))
    if not any(isinstance(c, list) for c in node):
        return pad + '(' + ' '.join(dump(c) for c in node) + ')'
    i = 0
    while i < len(node) and not isinstance(node[i], list):
        i += 1
    lines = [pad + '(' + ' '.join(dump(c) for c in node[:i])]
    lines += [dump(c, ind + 1) for c in node[i:]]
    return '\n'.join(lines) + '\n' + pad + ')'


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None
