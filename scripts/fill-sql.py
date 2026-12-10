"""Print a report query with its tokens filled as glen fills them, to run on the MCP server.

Usage: python3 scripts/fill-sql.py <kind> <id> <section/query> [YEARS_MIN YEARS_MAX]
  kind: region | fire | species | county   (an area's {{SHAPE}} is not filled)
No query runs here: the pod's RAM is not for statewide joins.
"""
import json, re, sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
cfg = json.loads((APP / 'layers-input.json').read_text())
text = lambda v: (APP / v['file']).read_text() if isinstance(v, dict) else v

def fill(sql, t):
    for _ in range(10):
        out = re.sub(r'\{\{(\w+)\}\}', lambda m: t.get(m.group(1), m.group(0)), sql)
        if out == sql: return out
        sql = out
    return sql

kind, sid, qpath = sys.argv[1:4]
ctl = next(c for p in cfg['plugins'] if isinstance(p, dict) for c in p.get('options', {}).get('controls', []))
lo, hi = sys.argv[4:6] if len(sys.argv) > 5 else ctl['default']
t = {k: text(v) for k, v in cfg.get('tokens', {}).items()}
t.update(KIND=kind, ID=sid.replace("'", "''"), YEARS_MIN=str(lo), YEARS_MAX=str(hi))
kinds = {k['id']: k for k in cfg['subject']['kinds']}
t['CELLS'] = fill(text(cfg['subject']['region']['cells'] if kind == 'region' else kinds[kind]['cells']), t)
sec, q = qpath.split('/')
section = next(s for s in cfg['sections'] if s['id'] == sec)
print(fill(text(section['queries'][q]), t))
