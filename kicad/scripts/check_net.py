"""Compare a KiCad-exported netlist with design.py nets. Exit 1 on mismatch."""
import sys

from sexp import parse, find, first
from design import nets

root = parse(open(sys.argv[1]).read())[0]
got = {}
for n in find(first(root, 'nets'), 'net'):
    name = first(n, 'name')[1].lstrip('/')
    nodes = sorted((first(x, 'ref')[1], first(x, 'pin')[1]) for x in find(n, 'node'))
    nodes = [x for x in nodes if not x[0].startswith('#')]
    if nodes:
        got[name] = nodes

want = {k: sorted(v) for k, v in nets().items()}
ok = True
for name in sorted(set(want) | set(got)):
    if want.get(name) != got.get(name):
        ok = False
        print('MISMATCH', name, '\n want', want.get(name), '\n got ', got.get(name))
unconnected = [k for k in got if k.startswith('Net-(') or k.startswith('unconnected')]
print('nets:', len(got), 'expected:', len(want), 'unexpected nets:', unconnected)
print('OK' if ok else 'FAIL')
sys.exit(0 if ok else 1)
