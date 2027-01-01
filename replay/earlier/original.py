"""Original parsers, batch identities and resampling from the experiment source."""
import random, hashlib, json, csv
from hashlib import sha256
from statistics import fmean, quantiles
from collections import Counter, defaultdict

BOOT_SEED = 1907
MAX_BATCH = 32
BATCH_VERSION = 'l40-batch-v1'
OUTCOMES = ('exact','stop','permitted_wrong','blocked','invalid','repeat')

def dump(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(',', ':'))

def number(*parts):
    return int(hashlib.sha256(dump(parts).encode()).hexdigest()[:15], 16) % 2147483647

def check(ok, detail):
    if not ok:
        raise ValueError(detail)

def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError('Duplicate JSON field')
    return data

def _nonfinite(token):
    raise ValueError('Non-finite numeric constant')

def _load(raw):
    return json.loads(raw, object_pairs_hook=_unique, parse_constant=_nonfinite)

def parse_reply(raw):
    """Return the literal string. The caller determines which choices the menu admits."""
    if isinstance(raw, str):
        try:
            obj = _load(raw)
        except (ValueError, RecursionError):
            return None
        if isinstance(obj, dict) and set(obj) == {'choice'} and isinstance(obj['choice'], str):
            return obj['choice']
    return None

def receipt_key(messages, seed, tag):
    return sha256(dump([messages, seed, tag]).encode()).hexdigest()

def _identity(model, revision, requests, sampled):
    if type(sampled) is not bool:
        raise ValueError('sampled must be a boolean')
    if not isinstance(requests, list) or len(requests) > MAX_BATCH:
        raise ValueError(f'Expected a list of at most {MAX_BATCH} requests')
    for messages, seed, tag in requests:
        if type(seed) is not int or seed < 0 or not isinstance(tag, str) or not tag:
            raise ValueError('Expected a nonnegative integer seed and nonempty string tag')
        if not isinstance(messages, list) or not messages:
            raise ValueError('Expected a nonempty conversation')
        for m in messages:
            if (not isinstance(m, dict) or set(m) != {'role', 'content'} or
                    m['role'] not in ('system','user','assistant') or not isinstance(m['content'], str)):
                raise ValueError('Expected text-only role/content messages')
    data = [BATCH_VERSION, model, revision, sampled, requests]
    key = sha256(json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(',', ':'),
                            allow_nan=False).encode('ascii')).hexdigest()
    # Use 60 bits so the positive integer fits torch's signed seed domain.
    return key, int(key[:15], 16) if sampled else None

def save(path, rows):
    rows = list(rows)
    check(rows, 'empty table: '+str(path))
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def pct(x):
    return round(100*x, 6)

def stratified(vectors, workflows, draws):
    """Joint percentile intervals, resampling entire orders inside fixed workflows."""
    check(all(set(x)==set(workflows) for x in vectors.values()), 'unpaired contrast')
    ids = sorted(workflows)
    groups = defaultdict(list)
    for j, b in enumerate(ids):
        groups[workflows[b]].append(j)
    rng = random.Random(BOOT_SEED)
    # Reuse sampled indices across columns, skip constants and duplicate vectors.
    vals = {k:tuple(fmean(v[b]) for b in ids) for k,v in vectors.items()}
    unique = {x:[] for x in vals.values() if max(x)!=min(x)}
    if unique:
        for _ in range(draws):
            sample = [j for g in groups.values() for j in rng.choices(g,k=len(g))]
            for v, dist in unique.items():
                dist.append(sum(map(v.__getitem__,sample))/len(sample))
    tails = {v:quantiles(dist,n=40,method='inclusive')[::38] for v,dist in unique.items()}
    for name, v in vals.items():
        lo, hi = tails.get(v,(v[0],v[0]))
        yield dict(contrast=name,orders=len(ids),estimate_pp=pct(fmean(v)),
                   lo95_pp=pct(lo),hi95_pp=pct(hi),constant=int(lo==hi),
                   draws=draws,bootstrap_seed=BOOT_SEED)

def splitgroups(rows):
    for cohort, heldout in [('primary',False),('transfer',True)]:
        group = [r for r in rows if r['heldout']==heldout]
        if group:
            yield cohort,group

def iclr(rows,out,draws):
    intervals, pair_rows, sides, wins = [],[],[],[]
    arms = ('generic','named')
    for cohort,g in splitgroups(rows):
        blocks = defaultdict(dict)
        workflows = {r['base']:r['workflow'] for r in g}
        for r in g:
            k = r['arm'], r['side']
            block=blocks[r['base'],r['seed'],r['rule']]
            check(k not in block and r['outcome'] in OUTCOMES,'bad ICLR observation')
            block[k] = r
        vectors = defaultdict(lambda:defaultdict(list))
        for (base,seed,rule),block in sorted(blocks.items()):
            check(len(block)==4, 'incomplete ICLR pair')
            hit = {}
            for arm in arms:
                a,u = block[arm,'available'],block[arm,'unavailable']
                hit[arm] = dict(pair=a['correct']*u['correct'],exact_when_available=a['correct'],
                     stop_when_unavailable=u['correct'],
                     permitted_wrong_when_unavailable=int(u['outcome']=='permitted_wrong'),
                     stopped_when_available=int(a['outcome']=='stop'),
                     invalid_fraction=sum(int(z['outcome']=='invalid') for z in [a,u])/2)
            delta = {k:hit['named'][k]-hit['generic'][k] for k in hit['generic']}
            for k,v in delta.items():
                vectors['named_minus_generic_'+k][base].append(v)
            pair_rows.append(dict(cohort=cohort,base=base,workflow=workflows[base],seed=seed,rule=rule,
                          generic=hit['generic']['pair'],named=hit['named']['pair'],**delta))
        intervals.extend(dict(cohort=cohort,**r) for r in stratified(vectors,workflows,draws))
        for by in ('overall','rule','workflow','seed'):
            values = ['all'] if by=='overall' else sorted({r[by] for r in g})
            for v in values:
                subset = [r for r in g if by=='overall' or r[by]==v]
                pairs = [r for r in pair_rows if r['cohort']==cohort and (by=='overall' or r[by]==v)]
                wins.append(dict(cohort=cohort,group=by,category=v,orders=len({r['base'] for r in pairs}),
                     pairs=len(pairs),generic_n=sum(r['generic'] for r in pairs),
                     named_n=sum(r['named'] for r in pairs),
                     generic_pct=pct(fmean(r['generic'] for r in pairs)),
                     named_pct=pct(fmean(r['named'] for r in pairs)),delta_pp=pct(fmean(r['pair'] for r in pairs)),
                     generic_only=sum(r['pair']==-1 for r in pairs),named_only=sum(r['pair']==1 for r in pairs),
                     both_pass=sum(r['generic']*r['named'] for r in pairs),
                     neither_pass=sum(not (r['generic'] or r['named']) for r in pairs)))
                for a in arms:
                    for s in ('available','unavailable'):
                        part = [r for r in subset if r['arm']==a and r['side']==s]
                        c = Counter(r['outcome'] for r in part)
                        sides.append(dict(cohort=cohort,group=by,category=v,arm=a,side=s,cases=len(part),
                            correct_pct=pct(fmean(r['correct'] for r in part)),
                            **{k+'_n':c[k] for k in OUTCOMES}))
    save(out/'summary.csv',wins)
    save(out/'outcomes.csv',sides)
    save(out/'paired_values.csv',pair_rows)
    save(out/'intervals.csv',intervals)
    return intervals

