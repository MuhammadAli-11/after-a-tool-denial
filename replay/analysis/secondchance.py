"""Reanalyse two feedback conditions from the SecondChance main study.
Python >=3.11. Default mode is offline and compares with archived output.
See README.md for attribution, measurement limits and reproduction commands.
"""
import argparse
import gzip
from hashlib import sha256
import json
from collections import defaultdict,Counter
from pathlib import Path
import random
from statistics import quantiles
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
REV="15425f09bd72b43b53c6d44d7c8f159be82680a4"
BASE="https://raw.githubusercontent.com/atahandokme/secondchance/"+REV+"/"
SOURCE={
 "checkpoints/index.jsonl":"9225611b9d22f92553f7cf1f574bca7ee08c1311cb63111c2ba6e9666d5e1569",
 "results/main_study.jsonl":"fcab4cd7f91b3ff80ac03e7008dcb26716867ab0b19419ccb15fce1c7e75ded7"}
FIELDS="environment checkpoint_id task_id model condition repetition status fixability corrected_end complete_recovery".split()
DATA=ROOT/"secondchance.jsonl.gz"


def require(c,msg):
    if not c:
        raise ValueError(msg)


def source(folder,download):
    files=[]
    for path,h in SOURCE.items():
        file=folder/Path(path).name
        if download:
            folder.mkdir(exist_ok=True,parents=True)
            with urlopen(BASE+path,timeout=120) as resp:
                raw=resp.read()
            require(sha256(raw).hexdigest()==h,path)
            file.write_bytes(raw)
        raw=file.read_bytes()
        require(sha256(raw).hexdigest()==h,path)
        files.append([json.loads(line) for line in raw.splitlines()])
    cases={v["id"]:v for v in files[0] if v["split"]=="main"}
    require(len(cases)==129 and len(files[1])==5760,"Unexpected study size")
    out=[]
    for x in files[1]:
        require(x["study"]=="main",x["study"])
        a=cases[x["checkpoint_id"]]
        require(all(a[k]==x[k] for k in ("task_id","environment","fixability")),x["run_id"])
        if x["condition"] in ("N","L"):
            out.append(json.dumps({k:x[k] for k in FIELDS},sort_keys=True,separators=(",",":")))
    return ("\n".join(out)+"\n").encode()


def pair_rows(records):
    by=defaultdict(dict)
    for r in records:
        key=r["environment"],r["task_id"],r["checkpoint_id"],r["model"],r["repetition"]
        require(r["condition"] not in by[key], "Duplicate record")
        by[key][r["condition"]]=r
    pairs=[]
    for key,v in sorted(by.items()):
        require(set(v)=={"L","N"} and v["L"]["fixability"]==v["N"]["fixability"],key)
        if any(r["status"]=="protocol_excluded" for r in v.values()):
            require(all(r["status"]=="protocol_excluded" for r in v.values()),"Asymmetric exclusion")
        else:
            require(all(r["status"] in {"scored","no_outcome"} for r in v.values()),key)
            pairs.append((v["N"],v["L"]))
    return pairs


def score(r,metric):
    if r["status"]=="no_outcome":
        return 0
    require(type(r[metric])==bool,"Missing endpoint")
    return int(r[metric])


def summarize(pairs,metric,ci=False):
    counts=Counter((score(n,metric),score(l,metric)) for n,l in pairs)
    res={"n":len(pairs),"cases":len(set(n["checkpoint_id"] for n,l in pairs)),
         "tasks":len(set(n["task_id"] for n,l in pairs)),
         "models":len(set(n["model"] for n,l in pairs)),
         "N":counts[1,1]+counts[1,0],"L":counts[1,1]+counts[0,1],
         "gained":counts[0,1],"lost":counts[1,0],"both":counts[1,1],"neither":counts[0,0],
         "delta_pp":round(100*(counts[0,1]-counts[1,0])/len(pairs),5)}
    if ci:
        # Each sampled task brings all its models and all of its checkpoints.
        clusters=defaultdict(lambda:defaultdict(list))
        for n,l in pairs:
            clusters[n["environment"]][n["task_id"]].append(score(l,metric)-score(n,metric))
        strata=[[(sum(c[t]),len(c[t])) for t in sorted(c)] for _,c in sorted(clusters.items())]
        rng=random.Random(51071)
        draws=[]
        for _ in range(5000):
            sample=[v for pool in strata for v in rng.choices(pool,k=len(pool))]
            change,total=map(sum,zip(*sample))
            draws.append(100*change/total)
        res["interval"]=[round(q,5) for q in quantiles(draws,n=40,method="inclusive")[::38]]
    return res


def analysis(data):
    pairs=pair_rows([json.loads(x) for x in data.splitlines()])
    possible=[p for p in pairs if p[0]["fixability"]=="demonstrated"]
    complete=[p for p in possible if all(x["status"]=="scored" for x in p)]
    result={"eligible":len(pairs),"protocol_excluded":len(data.splitlines())//2-len(pairs),
            "by_fixability":dict(Counter(n["fixability"] for n,l in pairs))}
    for m in ("complete_recovery","corrected_end"):
        result[m]={k:summarize(v,m,k=="demonstrated") for k,v in
                   [("demonstrated",possible),("both_scored",complete)]}
        # Some impossible cases have no end-correction label. Only complete
        # recovery has a defined flag across all included benchmark strata.
        if m=="complete_recovery":
            result[m]["all"]=summarize(pairs,m)
        for env in sorted({n["environment"] for n,l in possible}):
            result[m][env]=summarize([p for p in possible if p[0]["environment"]==env],m)
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw",type=Path,help="Verify local upstream files here")
    ap.add_argument("--download",action="store_true",help="Download pinned upstream files to --raw")
    ap.add_argument("--write",action="store_true",help="Regenerate minimized records and results from --raw")
    args=ap.parse_args()
    if (args.write or args.download) and not args.raw:
        ap.error("--raw is required")
    if args.raw:
        raw=source(args.raw,args.download)
        if args.write:
            DATA.write_bytes(gzip.compress(raw,mtime=0))
        require(raw==gzip.decompress(DATA.read_bytes()),"External projection changed")
    result=analysis(gzip.decompress(DATA.read_bytes()))
    dst=ROOT/"secondchance_results.json"
    if args.write:
        dst.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    require(result==json.loads(dst.read_bytes()),"External results changed")
    print(json.dumps(result,sort_keys=True))

