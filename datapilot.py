"""Investigação offline: templates fechados e dados sintéticos determinísticos."""
import re
import sqlite3
import unicodedata
from contextlib import closing

DIMENSIONS = {'segment': 'segment', 'channel': 'channel', 'mobile': 'segment', 'desktop': 'segment'}
SCENARIOS = ('queda', 'mix')

def classify(question):
    if not isinstance(question, str) or len(question) > 200:
        return None
    text = ''.join(c for c in unicodedata.normalize('NFD', question.strip().casefold()) if unicodedata.category(c) != 'Mn')
    text = re.sub(r'\s+', ' ', text)
    legacy = {'compare mobile': 'mobile:queda', 'compare desktop': 'desktop:queda', 'compare segmentos': 'segment:queda'}
    if text in legacy:
        return legacy[text]
    match = re.fullmatch(r'(?:compare|comparar|como variou) (?:a )?(?:taxa de )?conversao por (canal|canais|segmento|segmentos)(?: no cenario (queda|mix))?\??', text)
    if not match:
        return None
    return ('channel' if match[1] in ('canal', 'canais') else 'segment') + ':' + (match[2] or 'queda')

def check_quality(rows):
    missing = invalid = zero = 0
    for v, c in rows:
        if v is None or c is None:
            missing += 1
        elif v < 0 or c < 0 or c > v:
            invalid += 1
        elif v == 0:
            zero += 1
    return {'missing_rows': missing, 'invalid_rows': invalid, 'zero_visits': zero}

def plan(plan_id):
    if not isinstance(plan_id, str) or plan_id.count(':') != 1:
        raise ValueError('plano inválido')
    group, scenario = plan_id.split(':')
    if group not in DIMENSIONS or scenario not in SCENARIOS:
        raise ValueError('plano inválido')
    dimension = DIMENSIONS[group]
    where = 'scenario = ? AND visits IS NOT NULL AND conversions IS NOT NULL AND visits >= 0 AND conversions >= 0 AND conversions <= visits'
    params = [scenario]
    if group in ('mobile', 'desktop'):
        where += ' AND segment = ?'
        params.append(group)
    sql = f'SELECT period, {dimension}, SUM(visits), SUM(conversions) FROM funnel WHERE {where} GROUP BY period, {dimension} ORDER BY period, {dimension}'
    return {'id': plan_id, 'sql': sql, 'params': params, 'dimension': dimension}

def synthetic_rows():
    rows = []
    for scenario in SCENARIOS:
        for month in range(1, 7):
            for segment in ('mobile', 'desktop'):
                for channel in ('organico', 'pago'):
                    if scenario == 'mix':
                        visits = (2000 - 200 * (month - 1)) if segment == 'desktop' else (1000 + 200 * (month - 1))
                        rate = 12 if segment == 'desktop' else 5
                    else:
                        visits = 1500 if segment == 'desktop' else 1800
                        rate = 12 if segment == 'desktop' else 10 - (month - 1)
                        if channel == 'pago':
                            rate -= 2
                    rows.append((scenario, f'2025-{month:02}', segment, channel, visits, visits * rate // 100))
    return rows

def compare(rows, dimension):
    periods = sorted({r['period'] for r in rows})
    if len(periods) < 2:
        return None
    first, last = periods[0], periods[-1]
    a = {r[dimension]: r for r in rows if r['period'] == first}
    b = {r[dimension]: r for r in rows if r['period'] == last}
    if set(a) != set(b) or not a:
        return None
    n0, n1 = sum(r['visits'] for r in a.values()), sum(r['visits'] for r in b.values())
    if not n0 or not n1 or any(not r['visits'] for r in list(a.values()) + list(b.values())):
        return None
    groups = []
    for key in sorted(a):
        w0, w1 = a[key]['visits'] / n0, b[key]['visits'] / n1
        r0, r1 = a[key]['rate'], b[key]['rate']
        mix = (w1 - w0) * (r1 + r0) / 2
        rate = (r1 - r0) * (w1 + w0) / 2
        groups.append({'name': key, 'rate_before': r0, 'rate_after': r1, 'mix_effect': mix, 'rate_effect': rate, 'contribution': mix + rate})
    overall0 = sum(r['conversions'] for r in a.values()) / n0
    overall1 = sum(r['conversions'] for r in b.values()) / n1
    return {'first': first, 'last': last, 'rate_before': overall0, 'rate_after': overall1, 'delta': overall1 - overall0, 'groups': groups}

def execute(plan_id, approved):
    if approved is not True:
        raise PermissionError('aprovação necessária')
    selected = plan(plan_id)
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE funnel (scenario TEXT, period TEXT, segment TEXT, channel TEXT, visits INTEGER, conversions INTEGER)')
        db.executemany('INSERT INTO funnel VALUES (?, ?, ?, ?, ?, ?)', synthetic_rows())
        quality = check_quality(db.execute('SELECT visits, conversions FROM funnel WHERE scenario = ?', (selected['params'][0],)).fetchall())
        db.execute('PRAGMA query_only = ON')
        raw = db.execute(selected['sql'], selected['params']).fetchall()
    dimension = selected['dimension']
    rows = [{'period': p, dimension: name, 'visits': v, 'conversions': c, 'rate': c / v if v else None} for p, name, v, c in raw]
    return {'rows': rows, 'comparison': compare(rows, dimension), 'quality': quality,
            'sql': selected['sql'], 'params': selected['params'],
            'quality_scope': 'Todo o cenário, antes de excluir contagens inválidas ou ausentes.',
            'hipóteses': ['Mudanças de composição ou experiência podem merecer investigação; os dados não demonstram causas.']}
