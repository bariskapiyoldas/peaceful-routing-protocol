"""Run isolated local packet trials and store only flow-level observations."""
import json
import statistics
import tempfile
from pathlib import Path
from lab import lab
from protocol import stress,key


def summarize(rows):
    _,_,initial=stress(0)
    for failure,negative in [(5,False),(6,False),(7,False),(7,True)]:
        subset=[r for r in rows if (r['failed'],r['inject'])==(failure,negative)]
        moved=[s['drain_ms'] for r in subset for s in r['steps'] if s['drain_ms'] is not None]
        affected={key(f) for f in initial if initial[f]==failure}
        flows=[f for r in subset for f in r['flows']]
        recovered=[f['first_after_ms'] for f in flows
                   if f['flow'] in affected and f['first_after_ms'] is not None]
        print(failure,negative,len(subset),sum(f['sent'] for f in flows),
              sum(f['received'] for f in flows),sum(f['lost_failed'] for f in flows),
              sum(f['lost_other'] for f in flows),len(recovered),
              statistics.median(recovered) if recovered else None,
              statistics.median(moved) if moved else None)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    rows=[]
    for n in range(3):
        for m,inject in [(5,False),(6,False),(7,False),(7,True)]:
            with tempfile.TemporaryDirectory() as tmp:
                r=lab(Path(tmp),down=m,packets=True,inject=inject)[-1]['packets']
            assert r['blocked']==inject
            assert all(f['sent']==f['received']+f['lost_failed']+f['lost_other'] for f in r['flows'])
            rows.append(dict(run=n+1,**r))
            Path('packets.json').write_text(json.dumps(rows,indent=2)+'\n')
    summarize(rows)
