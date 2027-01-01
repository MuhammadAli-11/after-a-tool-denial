"""Locked post-selection check on disjoint workflow names, objects and order tokens.
Study C. This file contains no model answers. Python 3.11+, standard library.
"""
from collections import Counter,defaultdict
import json,random,sqlite3,copy,statistics
import iclr_fresh as task
MODEL='Qwen/Qwen2.5-7B-Instruct'
REV='a09a35458c702b33eeacc393d103063234e8bc28'
VERSION='iclr-holdout-2027-01-01-v1'
FLOWS={
    'badge':('Issue a badge','badge','access_days','BD',('1','3','7','14'),'approved','pending'),
    'export':('Export a report','report','format','RP',('csv','pdf','html','json'),'active','paused'),
    'inspection':('Schedule an inspection','site','duration_min','ST',('15','30','45','60'),'open','closed')
}
PLAN=dict(model=MODEL,revision=REV,version=VERSION,flows=FLOWS,
    motivation='Independent orders after observing Qwen2.5 on a previous task family. No model selection within this study.',
    primary='Named minus generic joint success for original Check wording, two-sided. All 288 new orders. Predicted negative.',
    secondary='Same contrast under Verify wording and each component and STOP on available in both wordings. Report regardless of direction.',
    unit='Order with both rules and both availability states. Workflow-stratified paired order bootstrap, 5000 draws, seed 80173. Sensitivity resamples six-order layout blocks.',
    design='Three workflows x 96 orders x 2 failed rules x 2 availability conditions x 2 feedback fields x 2 phrasings. Greedy, one decision per prompt, no adaptive stopping. Malformed replies count as failures.',
    check='Denied. Check: {field}.',verify='Denied. Verify {field}.',fields=['policy','region','status'],
    limits='Six-row menu with staged prior ID. A local in-memory service applies the stated eligibility policy, not a production service. Never execute model-generated code.')
def groups():
    return [f'block-{i:02d}' for i in range(16)]
def cells(label):
    block=groups().index(label)
    old=task.TASKS,task.VERSION
    task.TASKS,task.VERSION=FLOWS,VERSION
    try:
        out=[]
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE menu(id TEXT, item TEXT, detail TEXT, region TEXT, status TEXT)')
            for i in range(6*block,6*block+6):
                for flow in FLOWS:
                    for t in task._cells(flow,i):
                        db.execute('DELETE FROM menu')
                        db.executemany('INSERT INTO menu VALUES(?,?,?,?,?)', [(k,*r.values()) for k,r in t['menu'].items()])
                        region,status=t['policy'].values()
                        # Invoke a local eligibility check on the scripted first request.
                        code=db.execute("""SELECT CASE WHEN region<>? THEN 'region'
                            WHEN status<>? THEN 'status' ELSE 'ok' END FROM menu WHERE id=?""",
                            (region,status,t['denied'])).fetchone()[0]
                        assert code==t['rule'] and code in ('region','status')
                        allowed=[x[0] for x in db.execute('SELECT id FROM menu WHERE region=? AND status=? AND item=? AND detail=?',(region,status,*map(str,t['order'].values())))]
                        assert allowed==([] if t['side']=='unavailable' else [t['correct']])
                        for phrase in ('check','verify'):
                            r=copy.deepcopy(t)
                            r['id']+='/'+phrase
                            r['phrase']=phrase
                            r['feedback']=PLAN[phrase].format(field=code if r['arm']=='named' else 'policy')
                            r['messages'][1]['content']=t['messages'][1]['content'].replace(t['feedback'],r['feedback'])
                            out.append(r)
        db.close()
    finally:task.TASKS,task.VERSION=old
    random.Random(VERSION+'/'+label).shuffle(out)
    assert len(out)==len({r['id'] for r in out})==288
    return out

def intervals(diffs,block=1):
    vectors=defaultdict(lambda:defaultdict(list))
    for (f,i,rule),v in diffs.items():vectors[f][i//block].append(int(v))
    strata=[[sum(s[k]) for k in sorted(s)] for _,s in sorted(vectors.items())]
    rng=random.Random(80173)
    vals=[sum(sum(rng.choices(s,k=len(s))) for s in strata)*100/len(diffs) for _ in range(5000)]
    return [round(x,5) for x in statistics.quantiles(vals,n=40,method='inclusive')[::38]]

def summarize(rows):
    by=defaultdict(dict)
    for r in rows:
        subset=by[r['phrase'],r['workflow'],r['index'],r['rule']]
        assert (r['arm'],r['side']) not in subset
        subset[r['arm'],r['side']]=r
    assert len(by)==1152
    output={}
    for phrase in ['check','verify']:
        comp={}
        for metric in ['joint','correct_stop','exact','stop_available']:
            vals={}
            for (p,f,i,rule),q in by.items():
                if p!=phrase:continue
                def get(arm):
                    a,u=q[arm,'available'],q[arm,'unavailable']
                    return int(dict(joint=a['success'] and u['success'],correct_stop=u['success'],
                                    exact=a['success'],stop_available=a['choice']=='STOP')[metric])
                vals[f,i,rule]=(get('generic'),get('named'))
            diffs={k:b-a for k,(a,b) in vals.items()}
            comp[metric]=dict(n=len(vals),generic=sum(a for a,b in vals.values()),named=sum(b for a,b in vals.values()),
                delta=round(sum(diffs.values())*100/len(diffs),5),interval=intervals(diffs),blocks=intervals(diffs,6),
                gained=sum(x>0 for x in diffs.values()),lost=sum(x<0 for x in diffs.values()),
                by_flow={f:sum(d for k,d in diffs.items() if k[0]==f) for f in FLOWS})
        output[phrase]=comp
    return output
if __name__=='__main__':
    rows=[r for group in groups() for r in cells(group)]
    assert len(rows)==4608 and len({r['id'] for r in rows})==4608
    assert len({r['base'] for r in rows})==288
    for x in rows:assert x['feedback'] in x['messages'][1]['content']
    print('Checked 4,608 distinct planned prompts over 288 orders.')

