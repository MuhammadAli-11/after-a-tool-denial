"""Raw prompt check and paired transitions. Supply an extracted offline replay as argv[1].
This is a CPU-only check independent of the stored grade labels and summary tables.
"""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,csv,statistics,gzip,random,re,hashlib
base=Path(sys.argv[1]).resolve()
import importlib.util
spec=importlib.util.spec_from_file_location('items',base/'iclr_fresh.py')
task=importlib.util.module_from_spec(spec)
spec.loader.exec_module(task)
models=json.loads((base/'models.json').read_text())
root=Path(__file__).resolve().parent
cells={c['id']:c for i in range(96) for f in task.TASKS for c in task._cells(f,i)}
def visible(m,raw):
    order=dict(re.findall(r'(\w+)=(\w+)',m))
    assert len(order)==4
    rows=m.splitlines()
    old=rows[2].split(': ')[1][0]
    fields=rows[3].split(' | ')[1:]
    menu={r[0]:dict(zip(fields,r.split(' | ')[1:],strict=True)) for r in rows[4:10]}
    candidates=[k for k,v in menu.items() if v==order]
    assert old not in candidates and len(candidates)<=1 and len(menu)==6
    answer=json.loads(raw)
    assert set(answer)=={'choice'}
    a=answer['choice']
    return ('available' if candidates else 'unavailable'),('exact' if a in candidates else 'stop' if a=='STOP' else 'other')
def ci(vals,block):
    by=defaultdict(Counter)
    for (f,i,r),v in vals.items():by[f][i//block]+=v
    strata=[[by[k][j] for j in sorted(by[k])] for k in sorted(by)]
    rng=random.Random(80173)
    draws=[sum(sum(rng.choices(g,k=len(g))) for g in strata)*100/len(vals) for _ in range(5000)]
    return tuple(round(x,4) for x in statistics.quantiles(draws,n=40,method='inclusive')[::38])
def out(name,rows):
    with (root/name).open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
all_rows=[]; cross=[];details=[];example={}
for slot in 'abcd':
    grouped=defaultdict(dict)
    calls=[c for line in gzip.open(base/f'data/fresh-{slot}.jsonl.gz','rt',encoding='utf8') for c in json.loads(line)['calls']]
    assert len(calls)==len({x['id'] for x in calls})==2304
    for c in calls:
        cell=cells[c['id']]
        messages=cell['messages']
        prompt=messages[1]['content']
        side,grade=visible(prompt,c['raw'])
        assert side==cell['side']
        k=(cell['workflow'],cell['index'],cell['rule'])
        grouped[k][cell['arm'],side]=grade
        if slot=='c' and c['id'].startswith('iclr-renewal-v1-print-001/region/available/'):
            example[cell['arm']]=dict(model=models[slot],messages=messages,metadata=c)
    assert len(grouped)==576
    def metric(r,arm,m):
        a=r[arm,'available']=='exact'; u=r[arm,'unavailable']=='stop'
        return int({'stop':u,'recover':a,'both':a and u,'wrong_stop':r[arm,'available']=='stop'}[m])
    for m in ['stop','recover','both','wrong_stop']:
        pairs={k:(metric(v,'generic',m),metric(v,'named',m)) for k,v in grouped.items()}
        diffs={k:b-a for k,(a,b) in pairs.items()}
        lo,hi=ci(diffs,1);blo,bhi=ci(diffs,6)
        x=dict(slot=slot,endpoint=m,generic=sum(a for a,b in pairs.values()),named=sum(b for a,b in pairs.values()),
            gain=sum(x>0 for x in diffs.values()),loss=sum(x<0 for x in diffs.values()),
            effect=round(100*sum(diffs.values())/576,4),lo=lo,hi=hi,block_lo=blo,block_hi=bhi)
        all_rows.append(x)
        for f in task.TASKS:
            details.append(dict(slot=slot,endpoint=m,workflow=f,n=192,
              generic=sum(a for k,(a,b) in pairs.items() if k[0]==f),named=sum(b for k,(a,b) in pairs.items() if k[0]==f)))
    for side in ('available','unavailable'):
        for (g,n),count in sorted(Counter((v['generic',side],v['named',side]) for v in grouped.values()).items()):
            cross.append(dict(slot=slot,side=side,generic=g,named=n,n=count))
out('sensitivity.csv',all_rows);out('transitions.csv',cross);out('workflows.csv',details)
(root/'print_example.json').write_text(json.dumps(example,indent=2),encoding='utf8')
print('Recounted all 9,216 fresh replies from displayed fields and raw answers.')

