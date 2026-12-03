import math
from collections import Counter
from decimal import Decimal, InvalidOperation
from datetime import date, datetime


def set_scores(actual, expected):
    a, e = set(actual), set(expected)
    p = len(a & e) / len(a) if a else float(not e)
    r = len(a & e) / len(e) if e else float(not a)
    return {'precision': p, 'recall': r, 'f1': 2*p*r/(p+r) if p+r else 0.0, 'exact': int(a == e)}


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values)/len(values) if values else None


def percentile(values, p):
    return sorted(values)[max(0, math.ceil(len(values)*p/100)-1)] if values else None


def normalize(value, kind):
    if value is None:
        return ('null', None)
    if kind == 'numeric':
        if isinstance(value, bool):
            raise ValueError('Boolean is not numeric')
        return ('numeric', Decimal(str(value)).quantize(Decimal('0.000001')))
    if kind == 'date':
        return ('date', value.isoformat() if isinstance(value, (date, datetime)) else str(value))
    return ('text', str(value))


def results_equal(actual, expected, kinds, ordered=False):
    try:
        def convert(rows):
            if any(len(row) != len(kinds) for row in rows):
                raise ValueError('Column count mismatch')
            return [tuple(normalize(v, k) for v,k in zip(row,kinds)) for row in rows]
        a, e = convert(actual), convert(expected)
        return a == e if ordered else Counter(a) == Counter(e)
    except (ValueError, TypeError, InvalidOperation):
        return False


def plan_columns(plan):
    refs = list(plan.get('selected_columns', [])) + list(plan.get('group_by', []))
    refs += [f['column'] for f in plan.get('filters', [])]
    for m in plan.get('metrics', []):
        refs += m.get('source_columns', [])
    for j in plan.get('joins', []):
        for side in ('left','right'):
            refs += [{'table': j[side+'_table'], 'column': c} for c in j[side+'_columns']]
    return {f"{r['table']}.{r['column']}" for r in refs}


def join_keys(joins):
    out = set()
    for j in joins:
        left = tuple(sorted(zip([j['left_table']]*len(j['left_columns']),j['left_columns'])))
        right = tuple(sorted(zip([j['right_table']]*len(j['right_columns']),j['right_columns'])))
        # Preserve composite key pairing and LEFT direction.
        pairs = tuple(sorted(zip(j['left_columns'],j['right_columns'])))
        a,b = j['left_table'],j['right_table']
        kind = j.get('join_type','INNER').upper()
        if kind == 'INNER' and a > b:
            a,b = b,a
            pairs = tuple(sorted((y,x) for x,y in pairs))
        out.add((kind,a,b,pairs))
    return out
