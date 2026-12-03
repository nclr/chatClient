"""PROOF block (not the real layout): the hub-to-hub P/N twist of ruling B3, drawn with the toolkit
primitive Block.twist() on a piece of the HUBA pair in USB strip A, south-west of the leaf hub U302 of
the proof board (every twist via within 10 mm of U302's pin of the same net, as B3 asks).

The piece is free-standing: the root hub U301 is not on the proof board, so the pair ends open on both
sides (two track_dangling warnings per line are expected).  What it proves: the twist passes DRC with
the project rule file (pair geometry, uncoupled length, "USB90 via count" = 2, clearances, the pour
rule on L1 and L4), its L3 GND island pours inside the +3V3 plane of the strip, and "build stats"
whitelists exactly this (2 vias and <= 4 mm of L4 per line, L4 over L3 GND, vias near the hub).

Frame: board coordinates (one instance at the origin).
"""
from octopcb import geom

NAME = 'twist_demo'
REGION = geom.rect(76.0, 6.8, 85.6, 12.6)
PORTS = []
ALLOW_UNCONNECTED = ['/USB/HUBA_P', '/USB/HUBA_N']      # both ends open on purpose (see above)
HUBA_P, HUBA_N = '/USB/HUBA_P', '/USB/HUBA_N'
Y = 10.0                                                  # centre line of the pair piece (9.0 before ruling V1 moved the hub 1.1 mm south)
X_IN = 85.40                                              # east end of the piece (outside ESCAPE_U302)
X_TWIST = 85.30                                           # the twist starts here, travelling west


def parts():
    return []


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


def build(blk, route=True):
    h = 0.24                                              # USB90: (0.28 + 0.20) / 2
    # lead-in: travelling west, HUBA_P on the left (south) before the twist
    blk.track(HUBA_P, [(X_IN, Y + h), (X_TWIST, Y + h)])
    blk.track(HUBA_N, [(X_IN, Y - h), (X_TWIST, Y - h)])
    end, rep = blk.twist(HUBA_P, HUBA_N, (X_TWIST, Y), (-1.0, 0.0), p_left=True)
    # lead-out: HUBA_P now on the right (north)
    blk.track(HUBA_P, [(end[0], Y - h), (end[0] - 1.0, Y - h)])
    blk.track(HUBA_N, [(end[0], Y + h), (end[0] - 1.0, Y + h)])
    return {'twist': rep}
