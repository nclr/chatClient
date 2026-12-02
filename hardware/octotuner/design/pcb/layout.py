"""The OctoTuner board layout: called by  python3 -m octopcb.build layout  on a board that was
just regenerated from the netlist (every part parked below the outline).

Order: mechanics -> planes -> block modules (blocks/<name>.py, every instance) -> integration.
A block module that does not exist yet is skipped with a note, so the blocks can be brought up
independently (use  python3 -m octopcb.build standalone <name>  while working on one block).
"""
from octopcb import blocks, floorplan

# block modules in build order (ARCHITECTURE 7.1 "Owner block"); the integrator appends his own
BLOCKS = ['cell', 'rf', 'usb', 'power']


def build(board, route=True):
    floorplan.outline(board)
    floorplan.mounting_holes(board)
    floorplan.fiducials(board)
    floorplan.planes(board)
    built = {}
    for name in BLOCKS:
        if blocks.find(name) is None:
            board.log.append(f'layout: block module blocks/{name}.py does not exist yet - skipped')
            continue
        mod = blocks.load(name)
        for inst in blocks.instances(mod):
            blk, res = blocks.run(board, mod, inst, **({} if route else {'route': False}))
            built[blk.name] = res
    integrate(board)
    return {'blocks': sorted(built)}


def integrate(board):
    """Integrator: tracks that cross zone borders, from PORTS to PORTS (ARCHITECTURE 7.3).
    Nothing yet."""
    return None
