# -*- coding: utf-8 -*-
"""CPU probe: for every theme candidate, test multiple cut points end_q and
report v3's own final_tonic/key_match on the standalone excerpt.  A cut is
usable only if the excerpt ends on a real tonic triad (this is what will close
the finished piece)."""
import os, sys, json

sys.path.insert(0, r"~/FengMedia/fengmusician")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import quality_gate_v3 as QG
from prep_ritornello import build_excerpt, write_score, _timesig, SCORES, WORK

CAND = {
    'bwv262': [12.0, 16.0],   # D major 4/4
    'bwv317': [12.0, 16.0],   # D major 4/4
    'bwv407': [12.0, 16.0],   # D major 4/4 (11 notes)
    'bwv304': [12.0, 16.0],   # D major 4/4
    'bwv327': [9.0, 12.0, 15.0, 18.0],  # D major 3/4
}

def main():
    scratch = os.path.join(WORK, 'scratch_cuts')
    os.makedirs(scratch, exist_ok=True)
    rows = []
    for bwv, qs in CAND.items():
        tsig = _timesig(os.path.join(SCORES, bwv + '.mid'))
        for q in qs:
            R, spq = build_excerpt(bwv, q)
            if not R or q * spq > 11.0:
                continue
            path = os.path.join(scratch, '%s_%g.mid' % (bwv, q))
            write_score(R, path, spq, tsig=tsig)
            try:
                r = QG.evaluate(path)
                row = {'bwv': bwv, 'tsig': '%d/%d' % tsig, 'end_q': q,
                       'sec': round(q * spq, 1), 'notes': len(R),
                       'analyzed': r.get('analyzed_key'),
                       'key_match': r.get('key_match'),
                       'final_tonic': r.get('final_tonic'),
                       'trigram': r.get('trigram_ratio')}
            except Exception as e:
                row = {'bwv': bwv, 'end_q': q, 'error': repr(e)}
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    with open(os.path.join(WORK, 'cut_probe.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)

if __name__ == '__main__':
    main()
