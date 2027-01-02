# After a Tool Denial, When Should an Agent Stop?

## What the archive contains

The controlled studies use synthetic orders, staged service responses and recorded model continuations. The 64,128 decisions include 384 development calls. Replay verifies the saved evidence and recomputes outcomes. It cannot independently establish how the remote hardware ran or how an agent would behave with a live tool. The separate SecondChance data come from its authors' public release.

| Study | Decisions | Primary analysis |
| --- | ---: | --- |
| Original development | 384 | Excluded from test results |
| Original service desk | 29,952 | Joint success |
| Original room booking | 19,968 | Transfer check |
| Matched follow-up | 9,216 | Qwen3-4B correct stops |
| New Qwen2.5 workflows | 4,608 | Joint success under Check |

The follow-up's 9,216 decisions are included in the first replay's 59,520. The additional holdout uses newly generated orders for a model selected after inspecting the follow-up. The separate Verify wording uses the same orders as Check. See holdout/protocol.json for the recorded plan. This was a local plan, without public preregistration.

## Reproduce the evidence

Use Python 3.11 or newer in the replay directory. Run these commands in order, with assertions enabled. They require no cloud account, GPU, network access or third-party libraries. The checks regenerate some files, so verify SHA256SUMS against a fresh checkout first.

    python -B -m unittest discover -s earlier -p test_iclr_fresh.py
    python -B earlier/replay.py --out ../ICLR_regenerated
    python -B checks/evidence.py earlier
    python -B holdout/recount.py
    python -B analysis/holdout_check.py
    python -B analysis/secondchance.py
    python -B analysis/check_tables.py ../paper

Choose a new output directory for each run of earlier/replay.py. The replay includes task generators, model revisions, anonymized batch information and saved raw replies. The test suite uses simulated replies only to check the generator and scorer. The research results are recomputed from the saved model replies.

- earlier/README.md describes the first replay, sample sizes and endpoint definitions.
- checks/print_example.json contains the actual example used in the paper.
- analysis/README.md describes the independent holdout checks, external dataset attribution, sensitivity analyses and optional download procedure.
- analysis/secondchance.jsonl.gz contains a reduced copy of the SecondChance data by Atahan Dokme, Adar Avsian and Larry Heck, released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [source and changes](analysis/README.md).

## Regenerate the figures

The paper directory includes the two vector figures. To remake them, use a Python environment with ReportLab installed and run the following commands after the checks above.

    python -B checks/make_figures.py
    python -B analysis/overlap.py ../paper

Copy checks/effects.pdf into the LaTeX directory. The second command writes overlap.pdf there directly. The dataset is independent of the graphics package.
