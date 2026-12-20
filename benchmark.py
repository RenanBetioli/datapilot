"""Avaliação fechada de roteamento contra baseline que sempre se abstém."""
import json
from pathlib import Path
from datapilot import classify

FIXTURE = Path(__file__).parent / 'tests' / 'benchmark_cases.json'

def run():
    cases = json.loads(FIXTURE.read_text(encoding='utf-8'))
    details = [{'question': c['question'], 'expected': c['expected'],
                'pilot': classify(c['question']), 'baseline': None} for c in cases]
    return {'total': len(details),
            'pilot_correct': sum(x['pilot'] == x['expected'] for x in details),
            'baseline_correct': sum(x['baseline'] == x['expected'] for x in details),
            'baseline': 'abster sempre', 'cases': details}

if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
