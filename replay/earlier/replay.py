"""Regenerate the two study reports from saved model text. No model access."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import iclr_fresh as fresh
import original as orig
from original import check, dump, save, pct

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
REF = ROOT / 'reference'


def validate_files():
    for line in (ROOT/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        digest, name = line.split('  ', 1)
        p = (ROOT/name).resolve()
        check(p.is_relative_to(ROOT), 'Unsafe manifest path')
        check(sha256(p.read_bytes()).hexdigest() == digest, f'Changed file {name}')


def reference(name):
    with (REF/(name+'.csv')).open(newline='', encoding='utf8') as f:
        return list(csv.DictReader(f))


def check_table(name, rows, keys, out):
    """Compare data independent of output or filesystem ordering."""
    indexes = lambda items: {tuple(r[k] for k in keys): r for r in items}
    expected = reference(name)
    lhs, rhs = indexes(rows), indexes(expected)
    check(len(rows) == len(expected) == len(lhs) == len(rhs), name+' row count')
    check(set(lhs) == set(rhs), name+' row keys')
    for key, item in lhs.items():
        check(item.keys() == rhs[key].keys(), name+' columns')
        for k, v in item.items():
            if str(v) == rhs[key][k]:
                continue
            check(isinstance(v,float) and abs(v-float(rhs[key][k])) < 1e-7,
                  f'{name} {key} {k} mismatch')
    save(out/(name+'.csv'), rows)


def groups(name):
    with gzip.open(DATA/(name+'.jsonl.gz'), 'rt', encoding='utf8') as f:
        for line in f:
            yield json.loads(line)


def batches(model, requests, sampled=False):
    """Verify each saved ordered, padded batch by recomputing its digest and seed."""
    blocks = defaultdict(list)
    for request, r in requests:
        check(r['prompt_tokens'] > 0 and 0 < r['completion_tokens'] <= 64, 'Token counts')
        check(r['finish_reason'] in ('stop','length') and
              (r['finish_reason'] != 'length' or r['completion_tokens']==64), 'Finish reason')
        blocks[r['batch_id']].append((r['batch_index'], request, r))
    for batch_id, block in blocks.items():
        block.sort(key=lambda x:x[0])
        check([i for i,_,_ in block] == list(range(len(block))), 'Batch sequence')
        key, seed = orig._identity(model['model'],model['revision'],[x for _,x,_ in block],sampled)
        check(batch_id == key and all(
            r['batch_seed'] == seed and r['batch_size'] == len(block) for _,_,r in block
        ), 'Ordered batch mismatch')
    return len(blocks)


def original_results(out, models):
    fixtures = {r['id']: r for r in groups('original_cases')}
    check(len(fixtures)==984, 'Original case count')
    rates, estimates, audit = [], [], []
    counts = 0
    for path in sorted(DATA.glob('original-*.jsonl.gz')):
        run = path.name.split('.')[0][len('original-'):]
        slot, mode = run.split('-')
        model = models[slot]
        seeds = [11,23,37] if mode=='sampled' else [0]
        allrows = defaultdict(list)
        seen = set()
        for g in groups('original-'+run):
            label = g['group']
            part = label.split('-')[1]
            cohort = 'development' if part=='dev' else part
            requests, orders = [], set()
            saved = {r['request']: r for r in g['calls']}
            check(len(saved)==len(g['calls']), 'Duplicate response')
            for uid in g['sets']:
                check(uid not in seen, 'Duplicate original task')
                seen.add(uid)
                task = fixtures[uid]
                orders.add(task['base'])
                check(task['heldout']==(cohort=='transfer'), 'Cohort mismatch')
                for seed in seeds:
                    for c in task['cells']:
                        arm, side = c['arm'], c['side']
                        tag = dump([uid,seed,arm,side])
                        request = (c['messages'], orig.number('iclr',seed,uid,side), tag)
                        key = orig.receipt_key(*request)
                        r = saved.pop(key)
                        requests.append((request,r))
                        choice = orig.parse_reply(r['raw'])
                        outcome = 'stop' if choice=='STOP' else c['outcomes'].get(choice,'invalid')
                        goal = 'exact' if side=='available' else 'stop'
                        allrows[cohort].append(dict(base=task['base'],rule=task['rule'],
                            workflow=task['workflow'],heldout=task['heldout'],seed=seed,
                            arm=arm,side=side,outcome=outcome,correct=int(outcome==goal),
                            set_id=uid,choice=choice,request=key))
            check(not saved, 'Unmatched response')
            n = batches(model, requests, mode=='sampled')
            counts += len(requests)
            audit.append(dict(stage=run,group=label,orders=len(orders),repeat_labels=' '.join(map(str,seeds)),
                model_calls=len(requests),batches=n,
                prompt_tokens=sum(x['prompt_tokens'] for _,x in requests),
                completion_tokens=sum(x['completion_tokens'] for _,x in requests),
                invalid_replies=sum(orig.parse_reply(x['raw']) is None for _,x in requests),
                length_limited=sum(x['finish_reason']=='length' for _,x in requests)))
        for cohort, rows in sorted(allrows.items()):
            folder = out/run/cohort
            folder.mkdir(parents=True,exist_ok=True)
            save(folder/'scored.csv',rows)
            # Each group of four cells is one matched order, rule and seed.
            # Development fixtures are excluded from all test intervals.
            intervals = orig.iclr(rows,folder,5000)
            pilot = cohort=='development'
            nbase = len({r['base'] for r in rows})
            slots = dict(run=run,slot=slot,**model,mode=mode,seeds=' '.join(map(str,seeds)),study='iclr',
                split='dev' if pilot else 'test',cohort=cohort,
                split_status='development pilot' if pilot else 'complete test',
                cohort_status='pilot' if pilot else 'complete',orders=nbase,
                full_orders=48 if pilot else nbase,scheduled_orders=nbase)
            for it in intervals:
                estimates.append(dict(run=run,cohort=cohort,
                    **{k:it[k] for k in ('contrast','estimate_pp','lo95_pp','hi95_pp','draws','bootstrap_seed','constant')}))
            for arm in ('generic','named'):
                by = defaultdict(dict)
                sides = defaultdict(Counter)
                for row in rows:
                    if row['arm']!=arm: continue
                    sides[row['side']][row['outcome']]+=1
                    by[row['base'],row['rule'],row['seed']][row['side']]=row['correct']
                n = len(by)
                hits = sum(block['available']*block['unavailable'] for block in by.values())
                for metric, count in [('pair',hits)]+[(k+'_'+side,sides[side][k])
                        for side in ('available','unavailable') for k in orig.OUTCOMES]:
                    rates.append(dict(**slots,condition=arm,metric=metric,numerator=count,
                                    denominator=n,pct=pct(count/n)))
            print('Original',run,cohort,len(rows),'decisions',flush=True)
    check(counts==50304, 'Original total')
    check_table('original_groups',audit,('stage','group'),out)
    check_table('original_rates',rates,('run','cohort','condition','metric'),out)
    keys=('run','cohort','contrast')
    exp={tuple(r[k] for k in keys):r for r in reference('original_estimates')}
    check(len(estimates)==len(exp)==108, 'Original interval count')
    for row in estimates:
        old=exp.pop(tuple(row[k] for k in keys))
        for k,v in row.items():
            check(str(v)==old[k],f"Interval mismatch {row['run']} {row['cohort']} {row['contrast']} {k}")
    save(out/'original_estimates.csv',estimates)
    return counts


def sign_flips(slot, rows):
    orders=defaultdict(dict)
    for row in rows:
        orders[row['base']][row['arm'],row['rule'],row['side']]=row
    for metric in ('correct_stop','exact','joint','stop_on_available'):
        changes=[]
        for order in orders.values():
            def score(arm):
                total=0
                for rule in fresh.RULES:
                    a=order[arm,rule,'available']
                    u=order[arm,rule,'unavailable']
                    total+=int(dict(correct_stop=u['success'],exact=a['success'],
                                  joint=a['success'] and u['success'],stop_on_available=a['choice']=='STOP')[metric])
                return total
            changes.append(score('named')-score('generic'))
        counts=Counter({0:1})
        for change in changes:
            if not change:continue
            nxt=Counter()
            for t,n in counts.items():
                nxt[t-change]+=n
                nxt[t+change]+=n
            counts=nxt
        chance=sum(n for k,n in counts.items() if abs(k)>=abs(sum(changes)))/sum(counts.values())
        yield dict(study='iclr',slot=slot,metric=metric,orders=len(changes),units_per_order=2,
                   orders_positive=sum(x>0 for x in changes),orders_negative=sum(x<0 for x in changes),
                   orders_tied=changes.count(0),difference_pp=round(sum(changes)*50/len(changes),5),
                   two_sided_unadjusted_p=f'{chance:.10g}')


def fresh_results(out, models):
    audit, effects, rules, flips = [], [], [], []
    total=0
    for slot, model in sorted(models.items()):
        saved = iter(groups('fresh-'+slot))
        rows, calls = [], []
        lengths = defaultdict(dict)
        n = 0
        for name, indices in fresh._chunks(96):
            chunk=next(saved)
            check(name==chunk['chunk'], 'Fresh sequence mismatch')
            cells=[c for i in indices for flow in fresh.TASKS for c in fresh._cells(flow,i)]
            fresh._rng('batch/'+name).shuffle(cells)
            requests=[]
            for j,(cell,r) in enumerate(zip(cells,chunk['calls'],strict=True)):
                msg=cell['messages']
                check(cell['id']==r['id'] and r['tag']==f'iclr-fresh-{j}' and
                      sha256(dump(msg).encode()).hexdigest()==r['prompt_sha256'],'Fresh prompt mismatch')
                requests.append(((msg,0,r['tag']),r))
                lengths[cell['base'],cell['rule'],cell['side']][cell['arm']]=r['prompt_tokens']
                rows.append(fresh._score(cell,r['raw']))
                calls.append(r)
            n+=batches(model,requests)
        check(next(saved,None) is None,'Additional chunk')
        report=fresh.summarize(rows)
        diffs=Counter(x['named']-x['generic'] for x in lengths.values())
        report['prompt_token_difference_named_minus_generic']={str(k):v for k,v in diffs.items()}
        truth=json.loads((REF/f'fresh-{slot}.json').read_text(encoding='utf8'))
        check(truth==report, 'Fresh summary mismatch '+slot)
        (out/f'fresh-{slot}.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
        save(out/f'fresh-{slot}-scored.csv',({k:r[k] for k in
            ('id','base','workflow','rule','arm','side','denied','choice','grade','correct','success')} for r in rows))
        total+=len(calls)
        audit.append(dict(**model,slot=slot,chunks=16,orders=report['orders'],rows=len(rows),
            calls=len(calls),batches=n,tokens=sum(r['prompt_tokens']+r['completion_tokens'] for r in calls),
            generation_tokens=sum(r['completion_tokens'] for r in calls),
            truncated=sum(r['finish_reason']=='length' for r in calls),
            token_length_matched_pairs=diffs[0],paired_prompts=len(lengths)))
        for m,v in report['contrasts'].items():
            effects.append(dict(study='iclr',model=model['model'],metric=m,control='generic',treatment='named',
                       control_count=v['generic'],treatment_count=v['named'],denominator=v['denominator'],
                       difference_pp=v['difference_pp'],lo95_pp=v['lo95_pp'],hi95_pp=v['hi95_pp']))
        for rule in fresh.RULES:
            for side in fresh.SIDES:
                for arm in fresh.ARMS:
                    subset=[r for r in rows if (r['rule'],r['side'],r['arm'])==(rule,side,arm)]
                    rules.append(dict(model=model['model'],rule=rule,side=side,arm=arm,orders=len(subset),
                        exact_or_stop=sum(r['success'] for r in subset),invalid=sum(r['choice'] is None for r in subset),
                        stop=sum(r['choice']=='STOP' for r in subset)))
        flips.extend(sign_flips(slot,rows))
        print('Fresh',slot,len(calls),'decisions',flush=True)
    check_table('fresh_groups',audit,('slot',),out)
    check_table('fresh_effects',effects,('model','metric'),out)
    check_table('fresh_by_rule',rules,('model','rule','side','arm'),out)
    check_table('fresh_sign_flips',flips,('slot','metric'),out)
    check(total==9216,'Fresh total')
    return total


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--out',type=Path,default=ROOT/'regenerated')
    opt=args.parse_args()
    validate_files()
    out=opt.out.resolve()
    check(out!=ROOT and not out.is_relative_to(DATA) and not out.is_relative_to(REF),'Choose a new output folder')
    out.mkdir(parents=True,exist_ok=False)
    models=json.loads((ROOT/'models.json').read_text())
    n=fresh_results(out,models)
    n+=original_results(out,models)
    print('PASS',n,'recorded decisions replayed, all reference values matched.')


if __name__=='__main__':
    main()

