# After a Tool Denial, When Should an Agent Stop?

Working draft for the ICLR 2027 Agents in the Wild workshop. The paper asks whether naming the rule behind a denied action helps a model choose an exact replacement when one exists and stop when none exists.

The [draft PDF](paper/after-a-tool-denial.pdf) and [LaTeX source](paper/main.tex) are for author review. The manuscript needs substantive human writing, verification and an updated AI disclosure before submission. See the [workshop requirements](https://agentwild-workshop.github.io/iclr2027/) and [build instructions](paper/README.md).

## Replay the study

From the repository root, use Python 3.11 or later with assertions enabled. The checks use the standard library and run offline on CPU.

```sh
cd replay
python -B -m unittest discover -s earlier -p test_iclr_fresh.py
python -B earlier/replay.py
python -B checks/evidence.py earlier
python -B holdout/recount.py
```

The replay checks 59,520 recorded decisions, including 384 development calls. The evidence script checks a subset of 9,216 matched decisions. The holdout adds 4,608 decisions on new orders, for **64,128 decisions in total**. For a repeat run, give `earlier/replay.py` a new output directory with `--out`.

See the [replay guide](replay/README.md), [example decision](replay/checks/print_example.json), [holdout protocol](replay/holdout/protocol.json) and [holdout results](replay/holdout/holdout.json). The tasks simulate denials in synthetic workflows. Replay verifies the scoring of saved model outputs. It cannot establish the frequency of denials in deployed systems.
