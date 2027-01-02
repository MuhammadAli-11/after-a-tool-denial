# After a Tool Denial, When Should an Agent Stop?

[**Read the preprint (PDF)**](paper/after-a-tool-denial.pdf) · [LaTeX source](paper/main.tex) · [Example decision](replay/checks/print_example.json)

When a tool denies an action, an agent may still have a valid way to complete the request. Does naming the failed rule help the agent decide when to stop?

We tested two versions of each simulated order. One offered an exact replacement. The other required the model to stop. Naming the failed rule had no clear effect on correct stopping for the primary model, Qwen3-4B.

A follow-up on **288 new orders** tested a trade-off seen with Qwen2.5-7B. Across 576 order–rule pairs, naming the rule produced 14 more correct stops and 77 fewer exact recoveries on balance. The model handled both versions correctly in 409 cases, down from 470. The [holdout protocol](replay/holdout/protocol.json) and [results](replay/holdout/holdout.json) document this comparison.

A separate [SecondChance analysis](replay/analysis/README.md) found no clear difference in recovery after an action had already caused an error. That benchmark measures a different decision.

## Reproduce the analysis

Use Python 3.11 or later. The replay checks 59,520 recorded decisions, including 384 development calls. The 9,216 matched decisions are a subset of that total. The additional holdout contributes 4,608 decisions, bringing the total to **64,128**. No GPU or credentials are needed.

~~~sh
cd replay
python -B -m unittest discover -s earlier -p test_iclr_fresh.py
python -B earlier/replay.py --out ../regenerated
python -B checks/evidence.py earlier
python -B holdout/recount.py
python -B analysis/holdout_check.py
python -B analysis/secondchance.py
python -B analysis/check_tables.py ../paper
~~~

Use a new output directory for each full replay. The [replay guide](replay/README.md) explains the data and checks. See the [build instructions](paper/README.md) for the paper and figures. The preprint includes the AI disclosure. Its results describe controlled tasks and cannot establish how frequently denials occur in deployed systems.
