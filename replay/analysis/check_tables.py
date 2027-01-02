"""Check the 25 quantitative rows in the companion LaTeX source."""
import argparse
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "earlier/reference"
MODELS = {"a": "Qwen3-4B", "c": "Qwen2.5-7B", "d": "OLMo-2-7B", "b": "SmolLM2-1.7B"}
ENDPOINTS = ("correct_stop", "exact", "joint")


def read(file):
    return json.loads(file.read_bytes())


def pair(data, fields=("generic", "named")):
    a, b = (data[k] for k in fields)
    return rf"\arrowpair{{{a}}}{{{b}}}"


def expected():
    result = {}
    matched = {k: read(REF / f"fresh-{k}.json")["contrasts"] for k in MODELS}
    result["results"] = [[name] + [pair(matched[k][m]) for m in ENDPOINTS]
                         for k, name in MODELS.items()]
    result["flows"] = [[flow.title()] + [pair(matched["c"][m]["by_workflow"][flow])
                                         for m in ENDPOINTS]
                       for flow in ("parcel", "snapshot", "print")]

    with (REF / "original_rates.csv").open(encoding="utf8", newline="") as fp:
        rows = [r for r in csv.DictReader(fp) if r["cohort"] == "primary"]

    def earlier(run, metric):
        selected = [r for r in rows if r["run"] == run and r["metric"] == metric]
        if not selected and run == "d-sampled":
            return "No run"
        if len(selected) != 2:
            raise ValueError((run, metric, len(selected)))
        return pair({r["condition"]: r["numerator"] for r in selected})

    result["original"] = [[name, earlier(k+"-greedy", "pair"),
                            earlier(k+"-greedy", "stop_unavailable"), earlier(k+"-sampled", "pair")]
                           for k, name in MODELS.items()]
    holds = read(ROOT / "holdout/holdout.json")
    checks = read(ROOT / "analysis/holdout_analysis.json")
    result["holdout"] = []
    result["rules"] = []
    for w in ("check", "verify"):
        for m, name in (("joint", "Joint success"), ("correct_stop", "Correct stop"),
                        ("exact", "Exact recovery")):
            b = holds[w][m]
            lo, hi = b["interval"]
            estimate = rf"$ {b['delta']:+.2f}\ [ {lo:+.2f}, {hi:+.2f} ]$"
            result["holdout"].append([w.title() if m == "joint" else "", name,
                                      str(b["generic"]), str(b["named"]), estimate])
        for rule in ("region", "status"):
            result["rules"].append([w.title(), rule.title()]
                                   + [pair(checks[w][rule][m]) for m in ENDPOINTS])
    external = read(ROOT / "analysis/secondchance_results.json")
    result["second"] = []
    for env, label in (("appworld", "AppWorld"), ("bfcl", "BFCL"),
                       ("tau2", r"$\tau^2$-Bench"), ("demonstrated", "All")):
        row = external["complete_recovery"][env]
        end = external["corrected_end"][env]
        result["second"].append([label] + [str(row[k]) for k in ("n", "N", "L", "gained", "lost")]
                                + [pair(end, ("N", "L"))])
    return result


def normalize(rows):
    return [[re.sub(r"\s+", "", cell) for cell in row] for row in rows]


def verify(folder):
    text = "\n".join((folder / file).read_text(encoding="utf8")
                     for file in ("main.tex", "holdout.tex", "appendix.tex"))
    count = 0
    for key, want in expected().items():
        label = r"\label{tab:" + key + "}"
        if text.count(label) != 1:
            raise ValueError("Missing or repeated table label " + label)
        table = text.split(label)[1].split(r"\end{table}")[0]
        body = table.split(r"\midrule", 1)[1].split(r"\bottomrule")[0]
        seen = [line.strip()[:-2].split("&") for line in body.splitlines()
                if line.strip().endswith(r"\\") and "&" in line]
        if normalize(seen) != normalize(want):
            raise ValueError((label, "observed", seen, "expected", want))
        print("PASS", label, len(want), "rows")
        count += len(want)
    print("PASS", count, "quantitative rows in six tables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Extracted LaTeX directory containing main.tex")
    verify(parser.parse_args().folder)

