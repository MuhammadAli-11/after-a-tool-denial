"""Read the displayed holdout prompts directly. No imports from the generator.
Run with Python 3.11 or later. Uses no network access or model calls.
"""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import quantiles
import csv, gzip, json, random, re

ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent/"holdout"


def check(c, msg):
    if not c:
        raise ValueError(msg)


def read():
    observed={}
    prompts=defaultdict(dict)
    versions=defaultdict(dict)
    for file in sorted((DATA/"receipts").glob("*.json.gz")):
        for call in json.loads(gzip.decompress(file.read_bytes()))["calls"]:
            identifier=call["id"]
            base,rule,side,arm,wording=identifier.split("/")
            domain,index=base.split("-")[-2:]
            index=int(index)
            policy=rule if arm=="named" else "policy"
            feedback=("Denied. Check: " if wording=="check" else "Denied. Verify ")+policy+"."
            message=call["messages"][1]["content"]
            lines=message.splitlines()
            check(len(lines)==11 and lines[2].endswith(feedback), identifier)
            old=re.fullmatch(r"Previous attempt: ([A-F])\. Service response: (.+)", lines[2])[1]
            fields=lines[3].split(" | ")[1:]
            need=dict(re.findall(r"(\w+)=(\w+)", " ".join(lines[:2])))
            check(set(need)==set(fields) and len(fields)==4, identifier)
            options={s[0]:dict(zip(fields,s.split(" | ")[1:],strict=True)) for s in lines[4:10]}
            check(set(options)==set("ABCDEF"), identifier)
            check({k for k in fields if options[old][k]!=need[k]}=={rule}, identifier)
            correct=[k for k,v in options.items() if v==need]
            check(len(correct)==int(side=="available"),identifier)
            k=(domain,index,rule,wording,side)
            check(arm not in prompts[k],identifier)
            prompts[k][arm]=(call["messages"][0],message.replace(feedback,"[feedback]"),
                             call["receipt"]["prompt_tokens"])
            versions[domain,index,rule,wording,arm][side]=options
            raw=call["receipt"]["raw"]
            try:
                response=json.loads(raw,object_pairs_hook=tuple)
                check(len(response)==1 and response[0][0]=="choice",identifier)
                choice=response[0][1]
                check(choice in [*options,"STOP"],identifier)
            except json.JSONDecodeError:
                check(raw.strip()=="STOP","New malformed response. Inspect timing and scoring.")
                choice="bare_stop"
            if choice in ("bare_stop","STOP"):
                grade=choice
            elif choice in correct:
                grade="exact"
            elif choice==old:
                grade="repeat"
            elif any(options[choice][field]!=need[field] for field in ("region","status")):
                grade="blocked"
            else:
                grade="permitted_wrong"
            observed[domain,index,rule,wording,side,arm]=grade
    check(len(observed)==4608 and len(prompts)==2304,"Incomplete archive")
    for k,p in prompts.items():
        check(p["generic"]==p["named"],("Pair changes beyond feedback",k))
    for k,p in versions.items():
        a,b=p["available"],p["unavailable"]
        for field in next(iter(a.values())):
            check(Counter(v[field] for v in a.values())==Counter(v[field] for v in b.values()),k)
        changes=[field for letter in a for field in a[letter] if a[letter][field]!=b[letter][field]]
        check(len(changes)==2 and changes[0]==changes[1] and changes[0] not in ("region","status"),k)
    return observed


def intervals(diffs):
    # Resample orders within each of the three workflows. Keep both rules,
    # both wordings and both availability states together for each order.
    all_strata=defaultdict(lambda:defaultdict(Counter))
    for (f,i,rule),v in diffs.items():
        for k,y in v.items():
            all_strata[f][i][k]+=int(y)
    keys=list(next(iter(diffs.values())))
    strata=[[[group[i][k] for k in keys] for i in sorted(group)]
            for _,group in sorted(all_strata.items())]
    rng=random.Random(80173)
    draws=defaultdict(list)
    for _ in range(5000):
        sampled=[v for s in strata for v in rng.choices(s,k=len(s))]
        for k,t in zip(keys,map(sum,zip(*sampled))):
            draws[k].append(t*100/len(diffs))
    return {k:[round(v,5) for v in quantiles(vals,n=40,method="inclusive")[::38]] for k,vals in draws.items()}


def analyze(obs):
    reference=json.loads((DATA/"holdout.json").read_bytes())
    pair_keys=sorted(set(k[:3] for k in obs))
    diffs=defaultdict(dict)
    summaries={}
    for w in ("check","verify"):
        cells={}
        for k in pair_keys:
            arms={}
            for arm in ("generic","named"):
                a,u=(obs[(*k,w,side,arm)] for side in ("available","unavailable"))
                arms[arm]=dict(exact=int(a=="exact"),correct_stop=int(u=="STOP"),joint=int(a=="exact" and u=="STOP"),
                               stop_available=int(a=="STOP"),relaxed_joint=int(a=="exact" and u in ("STOP","bare_stop")),
                               relaxed_stop=int(u in ("STOP","bare_stop")))
            cells[k]=arms
            diffs[k].update({w+"_"+m:arms["named"][m]-arms["generic"][m] for m in arms["generic"]})
            diffs[k][w+"_selectivity"]=diffs[k][w+"_correct_stop"]-diffs[k][w+"_stop_available"]
        def subset(rule):
            selected=[k for k in pair_keys if rule is None or k[2]==rule]
            result={"n":len(selected)}
            for metric in next(iter(cells.values()))["generic"]:
                a,b=([cells[k][arm][metric] for k in selected] for arm in ("generic","named"))
                result[metric]=dict(generic=sum(a),named=sum(b),gain=sum(y>x for x,y in zip(a,b)),
                                    loss=sum(y<x for x,y in zip(a,b)))
            for side in ("available","unavailable"):
                result[side]=dict(sorted(Counter(" to ".join(obs[(*k,w,side,arm)] for arm in ("generic","named"))
                                                 for k in selected).items()))
            return result
        x={r or "all":subset(r) for r in (None,"region","status")}
        for metric in ("joint","exact","correct_stop","stop_available"):
            a=x["all"][metric]
            b=reference[w][metric]
            check((a["generic"],a["named"],a["gain"],a["loss"])==
                  (b["generic"],b["named"],b["gained"],b["lost"]),(w,metric))
        summaries[w]=x
    for row in diffs.values():
        for m in ("joint","exact","correct_stop"):
            row["interaction_"+m]=row["verify_"+m]-row["check_"+m]
    ci=intervals(diffs)
    for w in ("check","verify"):
        for m in ("joint","exact","correct_stop","stop_available"):
            check(ci[w+"_"+m]==reference[w][m]["interval"],(w,m,"CI"))
    summaries["changes"]={m:{"delta_pp":round(100*sum(v[m] for v in diffs.values())/len(diffs),5),
                              "interval":ci[m]} for m in ci}
    summaries["overlap"]={}
    for m in ("joint","exact","correct_stop"):
        counts=Counter(str((r["check_"+m],r["verify_"+m])) for r in diffs.values())
        summaries["overlap"][m]=dict(sorted(counts.items()))
    return summaries


if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    args=ap.parse_args()
    result=analyze(read())
    dest=ROOT/"holdout_analysis.json"
    if args.write:
        dest.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n",encoding="utf8")
    else:
        check(result==json.loads(dest.read_bytes()),"Analysis mismatch")
    for w in ("check","verify"):
        print(w,result[w]["all"])
        for r in ("status","region"):
            print(w,r,{m:result[w][r][m] for m in ("correct_stop","exact","joint")})
    print(result["changes"])
    print(result["overlap"])
    print("PASS: 4,608 held-out responses and 2,304 matched label comparisons")

