"""Block modules: the convention, the loader and the instantiation.

A block module is a Python file ``design/pcb/blocks/<name>.py`` (proof blocks: ``design/pcb/demo/
blocks/<name>.py``) with

    NAME      str, the block name (= file name)
    REGION    polygon [(x, y), ...] in the block's LOCAL frame; all copper and courtyards stay inside
    PORTS     list of dict(name, net, x, y, layer, dir) in the LOCAL frame, LOCAL net names
              (dir: 'N' 'E' 'S' 'W' = the way the track leaves the block; N = towards -y)
    build(blk)            entry point; blk is an octopcb.Block; returns anything (kept as report)
    parts()               local references of every part the block places (or a list PARTS)
    instances()           optional: list of dict(name, origin, rot, refmap, netmap); default one
                          instance at the board origin, unrotated, no maps (local frame = board frame)
    ALLOW_UNCONNECTED     optional: LOCAL net names the block leaves open on purpose
"""
import importlib.util
import sys
from pathlib import Path

from .ctx import Block

PCB = Path(__file__).resolve().parents[1]                    # design/pcb
BLOCK_DIRS = [PCB / 'blocks', PCB / 'demo' / 'blocks']


def find(name):
    for d in BLOCK_DIRS:
        p = d / f'{name}.py'
        if p.exists():
            return p
    return None


def load(name):
    """Import a block module by name (blocks/ first, then demo/blocks/) and check the convention."""
    p = find(name)
    if p is None:
        raise FileNotFoundError(f'block module "{name}.py" not found in ' + ', '.join(str(d) for d in BLOCK_DIRS))
    if str(PCB) not in sys.path:
        sys.path.insert(0, str(PCB))
    spec = importlib.util.spec_from_file_location(f'octopcb_block_{name}', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    missing = [a for a in ('NAME', 'REGION', 'PORTS', 'build') if not hasattr(mod, a)]
    if missing:
        raise AttributeError(f'{p}: block module lacks {missing}')
    for port in mod.PORTS:
        for k in ('name', 'net', 'x', 'y', 'layer', 'dir'):
            if k not in port:
                raise AttributeError(f'{p}: PORTS entry {port} lacks "{k}"')
    return mod


def parts(mod):
    if hasattr(mod, 'parts'):
        return list(mod.parts())
    if hasattr(mod, 'PARTS'):
        return list(mod.PARTS)
    raise AttributeError(f'{mod.__file__}: block module needs parts() or PARTS')


def instances(mod):
    if hasattr(mod, 'instances'):
        return [dict(i) for i in mod.instances()]
    if hasattr(mod, 'INSTANCES'):
        return [dict(i) for i in mod.INSTANCES]
    return [dict(name=mod.NAME, origin=(0.0, 0.0), rot=0, refmap=None, netmap=None)]


def make(board, mod, inst):
    """The Block context of one instance."""
    return Block(board, inst.get('name', mod.NAME), origin=inst.get('origin', (0.0, 0.0)), rot=inst.get('rot', 0),
                 refmap=inst.get('refmap'), netmap=inst.get('netmap'), region=mod.REGION, ports=mod.PORTS)


def board_refs(mod, inst):
    """Board references of the parts of one instance."""
    m = inst.get('refmap')
    out = []
    for r in parts(mod):
        out.append(r if m is None else (m(r) if callable(m) else m.get(r, r)))
    return out


def run(board, mod, inst=None, **kw):
    """Instantiate and build one instance; returns (Block, result of build)."""
    inst = inst or instances(mod)[0]
    blk = make(board, mod, inst)
    res = mod.build(blk, **kw)
    blk.result = res
    return blk, res
