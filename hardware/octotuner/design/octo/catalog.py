"""Parts catalogue: JSON files merged into one dict (see README, "Parts catalogue")."""
import json
import re
from pathlib import Path

REQUIRED = ('mpn', 'lcsc', 'value', 'description', 'symbol', 'footprint')
OPTIONAL = {'dnp_default': bool, 'bom': bool, 'manufacturer': str, 'datasheet': str, 'fields': dict,
            'note': str}
_LCSC = re.compile(r'^C\d+$')
_LIBID = re.compile(r'^[^:\s]+:[^:]+$')


class CatalogError(Exception):
    pass


def load(dirs):
    """Load and merge every ``*.json`` in ``dirs`` -> {key: entry}.  Raises on any schema error."""
    cat, origin, errs = {}, {}, []
    for d in dirs:
        for f in sorted(Path(d).glob('*.json')):
            try:
                data = json.loads(f.read_text(encoding='utf-8'))
            except json.JSONDecodeError as e:
                raise CatalogError(f'{f}: {e}')
            if not isinstance(data, dict):
                raise CatalogError(f'{f}: top level must be an object')
            for key, ent in data.items():
                if key.startswith('_'):
                    continue                      # "_comment" etc.
                where = f'{f.name}:{key}'
                if key in cat:
                    same = isinstance(ent, dict) and {'dnp_default': False, 'bom': True, **ent} == cat[key]
                    if not same:                  # identical re-definitions are tolerated
                        errs.append(f'{where}: key already defined differently in {origin[key]}')
                    continue
                if not isinstance(ent, dict):
                    errs.append(f'{where}: entry must be an object')
                    continue
                for r in REQUIRED:
                    if not isinstance(ent.get(r), str):
                        errs.append(f'{where}: missing/non-string field "{r}"')
                for k, v in ent.items():
                    if k not in REQUIRED and k not in OPTIONAL:
                        errs.append(f'{where}: unknown field "{k}"')
                    elif k in OPTIONAL and not isinstance(v, OPTIONAL[k]):
                        errs.append(f'{where}: field "{k}" must be {OPTIONAL[k].__name__}')
                if isinstance(ent.get('lcsc'), str) and ent['lcsc'] and not _LCSC.match(ent['lcsc']):
                    errs.append(f'{where}: lcsc "{ent["lcsc"]}" is not a C-number')
                if isinstance(ent.get('symbol'), str) and not _LIBID.match(ent['symbol']):
                    errs.append(f'{where}: symbol must be "lib:name"')
                if isinstance(ent.get('footprint'), str) and ent['footprint'] and not _LIBID.match(ent['footprint']):
                    errs.append(f'{where}: footprint must be "lib:name" (or "" for none)')
                ent = dict(ent)
                ent.setdefault('dnp_default', False)
                ent.setdefault('bom', True)
                cat[key], origin[key] = ent, f.name
    if errs:
        raise CatalogError('parts catalogue errors:\n  ' + '\n  '.join(errs))
    return cat
