"""Board setup, net classes and rule file of the OctoTuner board.

Sources (binding): docs/research/05_jlcpcb_dfm.md section 3.1 (stack-up, constraints, mask/paste, zones),
3.2 (net classes), 3.3 (custom rules: the text of <board>.kicad_dru, changed only by DRU_PATCHES and
DRU_ADDITIONS below, each of which is a ruling of docs/ARCHITECTURE.md sections 10 and 11), 3.5 (via sizes);
docs/ARCHITECTURE.md M2 (RF50 = 0.35 mm), S10 (patterns of the RF sheet), 7.1 (layout vias 0.45/0.20,
power vias 0.60/0.30), L1-L4 and B1 (rule file), B3 (the hub-to-hub twist, checked by stats).

Nothing here is tunable by a block author: change the spec first.
"""
import json
import re
import sys
from pathlib import Path

HW = Path(__file__).resolve().parents[3]                     # .../hardware/octotuner
DESIGN = HW / 'design'
KICAD = HW / 'kicad'
LIB = HW / 'lib'
SPEC05 = HW / 'docs' / 'research' / '05_jlcpcb_dfm.md'
NETLIST = KICAD / 'out' / 'octotuner.net'
PROJECT = 'octotuner'
STOCK_FP = Path('/usr/share/kicad/footprints')

# ------------------------------------------------------------------ layers
CU = ('F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu')                    # L1 .. L4
L1, L2, L3, L4 = CU

# ------------------------------------------------------------------ stack-up (spec 05 section 3.1)
# (layer name, type, thickness mm, material, epsilon_r, loss tangent)
STACKUP = [
    ('F.SilkS', 'Top Silk Screen', None, None, None, None),
    ('F.Paste', 'Top Solder Paste', None, None, None, None),
    ('F.Mask', 'Top Solder Mask', 0.015, 'LPI', 3.8, 0),
    ('F.Cu', 'copper', 0.035, None, None, None),
    ('dielectric 1', 'prepreg', 0.2104, '7628', 4.4, 0.02),
    ('In1.Cu', 'copper', 0.0152, None, None, None),
    ('dielectric 2', 'core', 1.0346, 'FR4', 4.6, 0.02),
    ('In2.Cu', 'copper', 0.0152, None, None, None),
    ('dielectric 3', 'prepreg', 0.2104, '7628', 4.4, 0.02),
    ('B.Cu', 'copper', 0.035, None, None, None),
    ('B.Mask', 'Bottom Solder Mask', 0.015, 'LPI', 3.8, 0),
    ('B.Paste', 'Bottom Solder Paste', None, None, None, None),
    ('B.SilkS', 'Bottom Silk Screen', None, None, None, None),
]
BOARD_THICKNESS = round(sum(t for _, _, t, _, _, _ in STACKUP if t), 4)      # 1.586 mm with mask
COPPER_FINISH = 'ENIG'
MASK_EXPANSION = 0.025          # per side
MASK_MIN_WEB = 0.10
PASTE_CLEARANCE = 0.0
PASTE_RATIO = 0.0

# ------------------------------------------------------------------ constraints (spec 05 section 3.1)
RULES = {
    'max_error': 0.005,
    'min_clearance': 0.1,
    'min_connection': 0.1,
    'min_copper_edge_clearance': 0.3,
    'min_groove_width': 1.0,
    'min_hole_clearance': 0.2,
    'min_hole_to_hole': 0.2,
    'min_microvia_diameter': 0.2,
    'min_microvia_drill': 0.1,
    'min_resolved_spokes': 2,
    'min_silk_clearance': 0.15,
    'min_text_height': 1.0,
    'min_text_thickness': 0.15,
    'min_through_hole_diameter': 0.2,
    'min_track_width': 0.1,
    'min_via_annular_width': 0.125,
    'min_via_diameter': 0.45,
    'solder_mask_to_copper_clearance': 0.09,
    'use_height_for_length_calcs': True,
}

# zone defaults (spec 05 section 3.1 "Zones")
ZONE_CLEARANCE = 0.15
ZONE_MIN_WIDTH = 0.15
THERMAL_GAP = 0.25
THERMAL_SPOKE = 0.40

# ------------------------------------------------------------------ via sizes (pad, drill) mm
VIA = (0.45, 0.20)              # layout default: dense areas, QFN escape, exposed pads, fences (ARCH 7.1)
VIA_POWER = (0.60, 0.30)        # power vias (ARCH 7.1)
VIA_BIG = (0.80, 0.40)          # VMID / VIN several in parallel (spec 05 3.5)
VIA_SIZES = [VIA, VIA_POWER, VIA_BIG]
TRACK_WIDTHS = [0.14, 0.20, 0.28, 0.30, 0.35, 0.50, 1.00]

# ------------------------------------------------------------------ net classes (spec 05 3.2 + ARCH M2/S10)
_BASE = {'clearance': 0.15, 'track_width': 0.2, 'via_diameter': 0.6, 'via_drill': 0.3,
         'microvia_diameter': 0.3, 'microvia_drill': 0.1,
         'diff_pair_width': 0.2, 'diff_pair_gap': 0.2, 'diff_pair_via_gap': 0.25,
         'bus_width': 12, 'wire_width': 6, 'line_style': 0,
         'pcb_color': 'rgba(0, 0, 0, 0.000)', 'schematic_color': 'rgba(0, 0, 0, 0.000)'}
CLASSES = [
    dict(_BASE, name='Default', priority=2147483647),
    dict(_BASE, name='RF75', priority=0, track_width=0.14),
    dict(_BASE, name='RF50', priority=1, track_width=0.35),
    dict(_BASE, name='USB90', priority=2, track_width=0.28, diff_pair_width=0.28, diff_pair_gap=0.2),
    dict(_BASE, name='Power', priority=3, clearance=0.2, track_width=0.5, via_diameter=0.8, via_drill=0.4),
]
CLASS = {c['name']: c for c in CLASSES}

# Geometry the layout must use (ARCHITECTURE M2); also what "stats" compares the board against.
RF75_W = 0.14
RF75_GND_GAP = 0.40             # rule "RF75 to coplanar ground"
RF75_OTHER_GAP = 0.60           # rule "RF75 to other nets" (track to track)
RF75_RF75_GAP = 1.50
RF50_W = 0.35
USB_W, USB_GAP = 0.28, 0.20
USB_NECK_W, USB_NECK_GAP = 0.20, 0.15       # <= 2 mm at IC pins (spec 05 2.3)
USB_OTHER_GAP = 0.50            # rule "USB90 to other nets" (track to track)
POWER_MIN_W = 0.30              # full width of a Power track; anything narrower is a neck (ruling L2)
POWER_NECK_MIN_W = 0.20         # rule "Power track width": the floor, = the width of a 0.4 mm pitch land
POWER_NECK_MAX_LEN = 3.0        # ruling L2: at most this much Power copper below POWER_MIN_W per pin (stats)
POUR_GAP = 0.40                 # ruling L3: copper pours to RF75 / RF50 / USB90 tracks
ALLOWED_WIDTHS = {'RF75': {0.14}, 'RF50': {0.35}, 'USB90': {0.28, 0.20}}
# Rulings L3 / B1, pin escapes: the track-to-track rules of RF75 / USB90 are waived between an RF75 /
# USB90 track that touches the pin-escape zone of an IC and a track or via of another net that lies
# ENTIRELY inside such a zone.  The zone ESCAPE_<ref> of an IC with a pad of these classes is its
# courtyard grown by ESCAPE_GROW (ruling B1); the toolkit writes it as a rule area
# (pcb.Board.add_escape_areas) and splits every F.Cu segment where it crosses the zone shrunk by half
# its width + ESCAPE_MARGIN (ctx.Block._seg): the piece inside qualifies, the piece outside is checked
# in full.  Outside the zones vias of other nets count like tracks (GND exempt, ruling B1).  The waiver
# is bounded by "build stats": per IC and per other net, at most ESCAPE_MAX_WAIVED mm of that net's
# copper inside the zone may lie closer to an RF75 / USB90 track than the rule.
ESCAPE_CLASSES = ('RF75', 'RF50', 'USB90')
ESCAPE_PREFIX = 'ESCAPE_'
ESCAPE_GROW = 1.0               # mm: ruling B1, the zone is the courtyard grown by this much (round corners)
ESCAPE_MAX_WAIVED = 1.5         # mm per IC and other net (ruling B1; "build stats" fails above it)
ESCAPE_MARGIN = 0.015           # mm: > KiCad's 0.005 mm polygon error + the 0.002 mm zone approximation
_WAIVE = "A.intersectsArea('ESCAPE_*') && B.enclosedByArea('ESCAPE_*')"
_WAIVE_NOTE = ('\t# ARCHITECTURE L3 / B1: waived for a pin escape: B lies entirely inside the pin-escape zone of an\n'
               '\t# IC (rule areas ESCAPE_<ref> = IC courtyard grown by 1.0 mm, written by the toolkit) and A\n'
               '\t# touches one; the waived length is bounded by "build stats" (1.5 mm per IC and net)\n')
_VIA_NOTE = ('\t# ARCHITECTURE B1: vias of other nets count like tracks (GND exempt: fences, shunt vias)\n')

# Ruling B3, hub-to-hub twist: the only controlled-impedance nets that may change layer.  Per link
# (P net, N net) -> the leaf hub whose upstream pins (31 = P, 30 = N) the link ends on.  Per line:
# 0 or exactly TWIST_VIAS vias (the same on P and N), at most TWIST_L4_MAX mm of track on L4 and none on
# L2 / L3, every L4 piece over L3 GND (grown by TWIST_ISLAND_MARGIN), every via within TWIST_HUB_DIST of
# the leaf hub's pad of the same net.  "build stats" checks and reports it (stats.hub_twists).
TWIST_LINKS = {('/USB/HUBA_P', '/USB/HUBA_N'): 'U302', ('/USB/HUBB_P', '/USB/HUBB_N'): 'U303'}
TWIST_VIAS = 2
TWIST_L4_MAX = 4.0
TWIST_HUB_DIST = 10.0
TWIST_ISLAND_MARGIN = 0.20      # mm around each L4 piece that L3 GND must cover (about the L3-L4 prepreg, 0.21 mm)

# Rulings on the phase-3c layout reviews (ARCHITECTURE section 12), measured by "build stats"
# (octopcb/vchecks.py); every violation is a stats PROBLEM.
EDGE_KEEP = 3.0                 # V1: lands and body (courtyard as the proxy) >= 3.0 mm from y = 0 and y = 105
PAIR_PLANE_EDGE = 1.0           # V2: outer line of a USB90 pair to the edge of the L2 GND plane (filled)
ANTIPAD_GROW = 0.40             # V2: a fill hole within this of a via / plated hole is an anti-pad, not an edge
VIA_MASK_WEB = MASK_MIN_WEB     # V3: solder mask between a via's copper and an SMD land's mask opening
TWIST_GND_VIA_MIN = 0.60        # V4: a GND via centre 0.60 .. 1.00 mm from every twist signal via, on L3 GND
TWIST_GND_VIA_MAX = 1.00
TWIST_ISLAND_VIAS = 4           # V4: GND vias per L3 GND island of a twist
TWIST_L4_RING = POUR_GAP + 0.10  # V4: the ring around the L4 pieces that must lie in the L4 GND fill
SILK_MIN_W = 0.15               # V11: silkscreen stroke (JLCPCB minimum); footprints widened on load (pcb.py)

# Extra distance a ROUTER track keeps from a track of these classes (track-to-track custom rules).
TRACK_TO_TRACK = {'RF75': RF75_OTHER_GAP, 'USB90': USB_OTHER_GAP}
# No-via corridor around controlled-impedance tracks (keeps anti-pads out of their L2 reference): the
# distance for a GND via (fences, shunt vias; exempt from the track-to-track rules, ruling B1).  A via
# of another net keeps the track-to-track distance of the rule file as well (VIA_TO_TRACK, ruling B1).
NO_VIA_MARGIN = {'RF75': 0.40, 'RF50': 0.40, 'USB90': 0.30}
VIA_TO_TRACK = {'RF75': RF75_OTHER_GAP, 'USB90': USB_OTHER_GAP}

# Patterns for nets that are not on the RF sheet.  KiCad 9.0.9 matches a pattern against the
# WHOLE net name ("*" = any run of characters); a net that matches patterns of two classes gets a
# composite class "A,B" on which  A.NetClass == 'A'  is false - "build netclasses" proves that no
# net does.
_RF75_CELL = ['RF_A_T*', 'RF_B_T*', 'TUN_RFIN_T*']          # ARCHITECTURE S20: cell-internal 75 ohm nets
_USB90 = ['USB_T*', '/USB/HUBA_*', '/USB/HUBB_*', '/USB/USB_CONN_*', '/USB/USB_UP_*']
_POWER = ['+*', '/*/+*', '/*/*/+*',                 # every rail whose name starts with "+"
          'VMID', 'VMID_C_T*', 'VIN_*', '/Power/VIN_*', '/Power/VMID_H',
          '/Power/B1_SW', '/Power/RF5V/B2_SW', 'SW_LX_T*',
          '/Power/FAN_V', '/Power/GND_JACK']


def rf_patterns():
    """(class, pattern) pairs published by the RF sheet (ARCHITECTURE S10)."""
    if str(DESIGN) not in sys.path:
        sys.path.insert(0, str(DESIGN))
    from sheets import rf_frontend                           # read-only use of the schematic source
    return list(rf_frontend.netclass_patterns('RF'))


def netclass_patterns():
    pats, seen = [], set()
    for cls, pat in (rf_patterns() + [('RF75', p) for p in _RF75_CELL] + [('USB90', p) for p in _USB90] +
                     [('Power', p) for p in _POWER]):
        if cls == 'Power' and any(_match(w, pat) for w in _POWER if w != pat):
            continue                                         # RF-sheet rail already covered by a wildcard
        if (cls, pat) not in seen:
            seen.add((cls, pat))
            pats.append({'netclass': cls, 'pattern': pat})
    return pats


def _match(pattern, name):
    return re.fullmatch('.*'.join(re.escape(p) for p in pattern.split('*')), name) is not None


def expected_class(name, patterns=None):
    """Python-side resolution (whole-name wildcard match); the authority is KiCad, see build netclasses."""
    hits = {p['netclass'] for p in (patterns or netclass_patterns()) if _match(p['pattern'], name)}
    if not hits:
        return 'Default'
    return ','.join(sorted(hits, key=lambda c: CLASS[c]['priority']))


# ------------------------------------------------------------------ rule file (spec 05 section 3.3)
# Deviations from the verbatim text of spec 05 section 3.3.  Each one is a ruling of
# docs/ARCHITECTURE.md section 10 or 11 and is reported by the build ("python3 -m octopcb.build dru")
# and listed in design/pcb/README.md.  Keep both lists as short as possible.
#
# DRU_PATCHES: (text in the spec, replacement, reason) - each must match the spec text exactly once.
DRU_PATCHES = [
    ('(constraint skew (max 0.25mm))',
     '(constraint skew (max 0.25mm) (within_diff_pairs))',
     'Ruling L1.  KiCad 9.0.9 treats a skew rule without "within_diff_pairs" as ONE group of all nets that '
     'match the condition: every USB90 net is compared with the longest USB90 net on the board (proved on the '
     'demo: 10 errors "skew ... target net length 40.4 mm (from USB_T1_N)" on the pins of the other eight '
     'pairs).  With the option the rule tests P against N of each pair, which is what its name says.'),
    ('(rule "Power track width"\n'
     '\t(condition "A.NetClass == \'Power\' && A.Type == \'track\'")\n'
     '\t(constraint track_width (min 0.30mm)))',
     '(rule "Power track width"\n'
     '\t(condition "A.NetClass == \'Power\' && A.Type == \'track\'")\n'
     '\t# ARCHITECTURE L2: neck-down to the land width at fine-pitch pins; "build stats" fails on more than\n'
     '\t# 3 mm of Power track below 0.30 mm per pin\n'
     '\t(constraint track_width (min 0.20mm)))',
     'Ruling L2.  A 0.4 mm pitch land is 0.20 mm wide with 0.20 mm to its neighbours: a 0.30 mm Power track '
     'cannot leave it.  The rule file now allows 0.20 mm; the LENGTH of such a neck is not something a KiCad '
     'rule can limit, so "stats" measures it (more than 3 mm below 0.30 mm at one pad fails the build).'),
] + [
    (f'\t(condition "{cond}")\n',
     _WAIVE_NOTE + (_VIA_NOTE if new != cond else '') + f'\t(condition "{new} && !({pre}{_WAIVE})")\n',
     f'Rulings L3 and B1 ("{rule}").  The clearance of an RF75 / USB90 track to the copper of other nets is '
     'waived only inside the pin-escape zone of an IC: its courtyard grown by 1.0 mm (B1).  KiCad 9.0.9 cannot '
     'test "inside a courtyard" for a part of a track: intersectsCourtyard() is true for a whole segment that '
     'merely touches one (on both tracks it hid every violation up to 0.3 mm outside the courtyard in the test), '
     'so the toolkit draws each zone as a rule area and splits tracks at its edge; the rule waives the pair only '
     'if the other net\'s track or via lies entirely inside (enclosedByArea) and the RF75 / USB90 track touches '
     'one (intersectsArea).  The waived length is bounded by "build stats" (B1: 1.5 mm per IC and net).'
     + (' Ruling B1: vias of other nets count like tracks (B.Type == \'via\'), so a via at the zone edge is no '
        'way around the rule; GND stays exempt (fences, shunt vias).' if new != cond else
        ' Unchanged by B1 apart from the zone size: this rule concerns GND only, and GND vias are exempt.'))
    for rule, pre, cond, new in (
        ('RF75 to other nets', '',
         "A.NetClass == 'RF75' && A.Type == 'track' && B.Type == 'track' && B.NetClass != 'RF75' && B.NetName != 'GND'",
         "A.NetClass == 'RF75' && A.Type == 'track' && (B.Type == 'track' || B.Type == 'via') && B.NetClass != 'RF75' "
         "&& B.NetName != 'GND'"),
        ('RF75 to coplanar ground', "B.Type == 'track' && ",
         "A.NetClass == 'RF75' && A.Type == 'track' && B.NetName == 'GND' && (B.Type == 'zone' || B.Type == 'track')",
         "A.NetClass == 'RF75' && A.Type == 'track' && B.NetName == 'GND' && (B.Type == 'zone' || B.Type == 'track')"),
        ('RF75 to RF75', '',
         "A.NetClass == 'RF75' && B.NetClass == 'RF75' && A.Type == 'track' && B.Type == 'track' && A.NetName != B.NetName",
         "A.NetClass == 'RF75' && B.NetClass == 'RF75' && A.Type == 'track' && (B.Type == 'track' || B.Type == 'via') "
         "&& A.NetName != B.NetName"),
        ('USB90 to other nets', '',
         "A.NetClass == 'USB90' && A.Type == 'track' && B.Type == 'track' && B.NetClass != 'USB90' && B.NetName != 'GND'",
         "A.NetClass == 'USB90' && A.Type == 'track' && (B.Type == 'track' || B.Type == 'via') && B.NetClass != 'USB90' "
         "&& B.NetName != 'GND'"),
    )
]

# DRU_ADDITIONS: (rule text, reason) - new rules, inserted in this order in front of DRU_ANCHOR
# (i.e. at the end of the controlled-impedance section: a later rule wins over an earlier one).
DRU_ANCHOR = '# ---------------------------------------------------------------- assembly (JLCPCB PCBA)\n'
DRU_ADDITIONS = [
    ('(rule "RF50 width"\n'
     '\t(condition "A.NetClass == \'RF50\' && A.Type == \'track\'")\n'
     '\t# ARCHITECTURE L4 / M2: 50 ohm microstrip on L1 over L2 (docs/research/05_jlcpcb_dfm.md section 2)\n'
     '\t(constraint track_width (min 0.35mm) (opt 0.35mm) (max 0.35mm)))\n',
     'Ruling L4.  Spec 05 3.3 had no RF50 rule: a 0.20 mm RF50 track passed DRC.  No layer clause: the '
     'width holds on every layer (an RF50 track off L1 is reported by "stats").'),
    ('(rule "Controlled-impedance tracks to copper pours"\n'
     '\t(condition "(A.NetClass == \'RF75\' || A.NetClass == \'RF50\' || A.NetClass == \'USB90\') && '
     'A.Type == \'track\' && B.Type == \'zone\'")\n'
     '\t# ARCHITECTURE L3 / M2: every pour of another net keeps 0.40 mm from RF75, RF50 and USB90 tracks.\n'
     '\t# The zone filler obeys this rule, so pours pull back by themselves.\n'
     '\t(constraint clearance (min 0.40mm)))\n',
     'Ruling L3.  Spec 05 3.3 kept only GND pours away from RF75 tracks ("RF75 to coplanar ground"); the '
     'L1 ground pour came within 0.15 mm of USB pairs and RF50 lines, whose impedance is computed without '
     'coplanar ground.  Clearance rules act between different nets only and this one names zones only: '
     'pads, the pair partner and a pour of the track\'s own net are not affected.'),
]


def dru_verbatim():
    """The custom rule file exactly as printed in the spec (the fenced block that starts with
    '(version 1)' in section 3.3)."""
    text = SPEC05.read_text()
    m = re.search(r'^### 3\.3 .*?^```\n(\(version 1\)\n.*?)^```', text, re.S | re.M)
    if not m:
        raise RuntimeError(f'{SPEC05}: section 3.3 rule block not found')
    return m.group(1)


def dru_text():
    """The rule file written next to every board: the spec text with DRU_PATCHES applied (each
    patch must match exactly once) and DRU_ADDITIONS inserted in front of DRU_ANCHOR."""
    text = dru_verbatim()
    for old, new, _ in DRU_PATCHES:
        if text.count(old) != 1:
            raise RuntimeError(f'rule file patch does not match the spec text exactly once: {old!r}')
        text = text.replace(old, new)
    if text.count(DRU_ANCHOR) != 1:
        raise RuntimeError(f'rule file anchor not found exactly once in the spec text: {DRU_ANCHOR!r}')
    added = ''.join(rule + '\n' for rule, _ in DRU_ADDITIONS)
    return text.replace(DRU_ANCHOR, added + DRU_ANCHOR)


# ------------------------------------------------------------------ project file
SEVERITIES = {
    # schematic parity must fail the build, not warn
    'duplicate_footprints': 'error', 'extra_footprint': 'error', 'missing_footprint': 'error',
    'net_conflict': 'error', 'footprint_symbol_mismatch': 'error',
    'hole_to_hole': 'error',
}


def write_project(pro_path, name=None):
    """Create or update a .kicad_pro: only board.design_settings (rules, track/via lists, zone
    default, severities) and net_settings are written; every other key (sheets, meta, text
    variables, libraries ...) is kept as found."""
    pro_path = Path(pro_path)
    name = name or pro_path.name
    pro = json.loads(pro_path.read_text()) if pro_path.exists() else {}
    pro.setdefault('meta', {'filename': name, 'version': 3})
    pro['meta']['filename'] = name
    board = pro.setdefault('board', {})
    ds = board.setdefault('design_settings', {})
    ds.setdefault('meta', {'version': 2})
    ds['rules'] = dict(RULES)
    ds.setdefault('defaults', {}).setdefault('zones', {})['min_clearance'] = ZONE_CLEARANCE
    ds['track_widths'] = [0.0] + TRACK_WIDTHS
    ds['via_dimensions'] = [{'diameter': 0.0, 'drill': 0.0}] + [{'diameter': d, 'drill': h} for d, h in VIA_SIZES]
    ds['diff_pair_dimensions'] = [{'gap': 0.0, 'via_gap': 0.0, 'width': 0.0},
                                  {'gap': USB_GAP, 'via_gap': 0.25, 'width': USB_W},
                                  {'gap': USB_NECK_GAP, 'via_gap': 0.25, 'width': USB_NECK_W}]
    sev = ds.setdefault('rule_severities', {})
    sev.update(SEVERITIES)
    ds.setdefault('drc_exclusions', [])
    pro['net_settings'] = {'classes': [dict(c) for c in CLASSES], 'meta': {'version': 4},
                           'net_colors': None, 'netclass_assignments': None,
                           'netclass_patterns': netclass_patterns()}
    text = json.dumps(pro, indent=2, sort_keys=True) + '\n'
    if not pro_path.exists() or pro_path.read_text() != text:
        pro_path.write_text(text)
    return pro


def write_dru(dru_path):
    dru_path = Path(dru_path)
    text = dru_text()
    if not dru_path.exists() or dru_path.read_text() != text:
        dru_path.write_text(text)
    return text


# ------------------------------------------------------------------ empty board template
def _num(x):
    s = f'{x:.6f}'.rstrip('0').rstrip('.')
    return s if s not in ('', '-0') else '0'


def template_pcb():
    """Text of an empty 4-layer board with the stack-up and the mask/paste setup; pcbnew loads it
    and everything else is added through the API.  (The Python API of 9.0.9 exposes no usable
    stack-up editor: BOARD_STACKUP has no wrapped methods.)"""
    st = []
    for name, typ, th, mat, er, lt in STACKUP:
        row = f'\t\t\t(layer "{name}"\n\t\t\t\t(type "{typ}")'
        if 'Mask' in name:
            row += '\n\t\t\t\t(color "Green")'
        if th is not None:
            row += f'\n\t\t\t\t(thickness {_num(th)})'
        if mat:
            row += f'\n\t\t\t\t(material "{mat}")\n\t\t\t\t(epsilon_r {_num(er)})\n\t\t\t\t(loss_tangent {_num(lt)})'
        st.append(row + '\n\t\t\t)')
    stack = '\n'.join(st)
    return f'''(kicad_pcb
	(version 20241229)
	(generator "pcbnew")
	(generator_version "9.0")
	(general
		(thickness {_num(BOARD_THICKNESS)})
		(legacy_teardrops no)
	)
	(paper "A3")
	(title_block
		(title "OctoTuner")
		(rev "A")
		(comment 1 "Generated from design/pcb by octopcb.build - do not edit by hand")
	)
	(layers
		(0 "F.Cu" signal)
		(4 "In1.Cu" power)
		(6 "In2.Cu" mixed)
		(2 "B.Cu" signal)
		(9 "F.Adhes" user "F.Adhesive")
		(11 "B.Adhes" user "B.Adhesive")
		(13 "F.Paste" user)
		(15 "B.Paste" user)
		(5 "F.SilkS" user "F.Silkscreen")
		(7 "B.SilkS" user "B.Silkscreen")
		(1 "F.Mask" user)
		(3 "B.Mask" user)
		(17 "Dwgs.User" user "User.Drawings")
		(19 "Cmts.User" user "User.Comments")
		(21 "Eco1.User" user "User.Eco1")
		(23 "Eco2.User" user "User.Eco2")
		(25 "Edge.Cuts" user)
		(27 "Margin" user)
		(31 "F.CrtYd" user "F.Courtyard")
		(29 "B.CrtYd" user "B.Courtyard")
		(35 "F.Fab" user)
		(33 "B.Fab" user)
		(39 "User.1" user)
		(41 "User.2" user)
		(43 "User.3" user)
		(45 "User.4" user)
	)
	(setup
		(stackup
{stack}
			(copper_finish "{COPPER_FINISH}")
			(dielectric_constraints yes)
		)
		(pad_to_mask_clearance {_num(MASK_EXPANSION)})
		(solder_mask_min_width {_num(MASK_MIN_WEB)})
		(pad_to_paste_clearance {_num(PASTE_CLEARANCE)})
		(pad_to_paste_clearance_ratio {_num(PASTE_RATIO)})
		(allow_soldermask_bridges_in_footprints no)
		(tenting front back)
	)
	(net 0 "")
	(embedded_fonts no)
)
'''
