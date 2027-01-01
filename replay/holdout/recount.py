"""Reconstruct responses for Study C, checking recorded prompts, batches and policy labels."""
import gzip,hashlib,engine,json,sys,statistics
from pathlib import Path
from collections import defaultdict,Counter
import confirm,iclr_fresh as task
root=Path(__file__).resolve().parent
def verify(data):
    b=(root/'protocol.json').read_bytes()
    lock=hashlib.sha256(b).hexdigest()
    for name,h in json.loads(b)['sources'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
    rows=[]; lengths=defaultdict(dict);summ=Counter();changes=defaultdict(Counter)
    for label in confirm.groups():
        d=json.loads(gzip.decompress((data/(label+'.json.gz')).read_bytes()))
        m=d['runtime']
        assert d['protocol']==lock and d['label']==label
        assert m['model']==confirm.MODEL and m['revision']==confirm.REV and m['greedy']['do_sample']==False
        assert m['max_new_tokens']==64 and m['max_batch_size']==32
        cases=confirm.cells(label)
        assert len(d['calls'])==len(cases)
        for j in range(0,len(cases),32):
            sample=cases[j:j+32]
            req=[(t['messages'],0,t['id']) for t in sample]
            digest,seed=engine._identity(confirm.MODEL,confirm.REV,req,False)
            for i,t in enumerate(sample):
                c=d['calls'][j+i]
                assert c['id']==t['id'] and c['messages']==t['messages']
                x=c['receipt']
                assert x['batch_index']==i and x['batch_id']==digest and x['batch_seed']==seed
                assert x['tokens']==x['prompt_tokens']+x['completion_tokens'] and 1<=x['completion_tokens']<=64
                assert x['returned_model']==confirm.MODEL and x['batch_size']==len(sample)
                r=task._score(t,x['raw'])
                rows.append(r)
                lengths[t['base'],t['rule'],t['side'],t['phrase']][t['arm']]=x['prompt_tokens']
                summ['invalid']+=r['choice'] is None
                summ['truncated']+=x['finish_reason']=='length'
                changes[t['phrase'],t['side'],t['arm']][r['grade']]+=1
    assert len(rows)==4608 and len(lengths)==2304
    summ['matched_lengths']=sum(u['generic']==u['named'] for u in lengths.values())
    ans=confirm.summarize(rows)
    ans['diagnostics']=dict(summ)
    ans['counts']={'/'.join(k):dict(v) for k,v in changes.items()}
    ans['protocol_sha256']=lock
    return ans
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    report=verify(Path(sys.argv[1]) if len(sys.argv)>1 else root/'receipts')
    for key in ('check','verify'):
        for metric in report[key]:
            r=report[key][metric];print(key,metric,r['generic'],r['named'],r['delta'],r['interval'],r['blocks'])
    print(report['diagnostics'])
    (root/'holdout.json').write_text(json.dumps(report,indent=2,sort_keys=True))

