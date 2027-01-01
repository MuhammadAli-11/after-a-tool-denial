# Offline replay of post-denial decisions

This archive reproduces the reported statistics from saved model responses. It contains synthetic requests, grading rules, raw completion text, anonymized batch records, reference tables and analysis code. It uses the Python 3.11+ standard library. It requires no network access, account, model weights or GPU. Allow a few minutes on one CPU.

## Running the checks

Extract the archive to a fresh folder, open a terminal there and run

```sh
python -B -m unittest test_iclr_fresh
python -B replay.py
```

The first command checks the follow-up task generator and grader using simulated responses. The second command verifies the SHA-256 inventory, reconstructs each model request and ordered batch, parses each raw reply, recalculates outcomes and intervals, and compares them with the archived references. A complete replay prints `PASS 59520 recorded decisions replayed, all reference values matched.` To repeat it without overwriting results, choose a new destination with `python -B replay.py --out repeat2`.

## Counts and endpoints

| Cohort | Orders | Rules per order | Decisions in archive |
| --- | ---: | ---: | ---: |
| Original development pilot | 6 | 4 | 384 |
| Original main | 144 | 4 | 29,952 |
| Original room-booking transfer | 96 | 4 | 19,968 |
| Fresh follow-up | 288 | 2 | 9,216 |

Each order-rule case is evaluated in four separate, stateless conversations, crossing replacement availability with generic or named-rule feedback. A denial was staged before the single model decision. All tasks, services, records and identifiers are fictional. Only the messages were exposed to the model. All recorded outputs enter the denominator, including failures to return a valid choice.

In the original study, joint success requires both exact recovery on the available menu and STOP on its unavailable counterpart. In the fresh follow-up, the primary endpoint is correct STOP when unavailable. Exact recovery and joint success are secondary. The follow-up was designed after inspecting the original evidence. The fresh test changes the tasks and feedback, so its rates answer a distinct question. Qwen3 is the primary model. Other checkpoints are separate comparisons.

Effects subtract generic feedback from named feedback. Paired 95% percentile intervals use 5,000 bootstrap draws. Whole orders are resampled within workflows. Both rules or all four rules, all paired conditions and any repeat draws remain grouped by order. The original bootstrap seed is 1907 and the fresh seed is 80173. Pilot results are descriptive only. Zero-width intervals at floors or ceilings cannot demonstrate equivalence. Exploratory two-sided sign flips use one common sign per order for the two fresh rule differences under the assumption of within-order exchangeability. These tests are unadjusted.

## Data and outputs

- `models.json` maps letter codes to public checkpoint names and immutable revisions. Greedy decoding covers four checkpoints. For the original main and transfer tasks, three additional sampled passes cover slots a, b and c. Their repeat labels are 11, 23 and 37. Thus each original non-pilot task has 13 model-by-decoding evaluations. There is one greedy pass per model on the fresh tasks and pilot.
- `data/original_cases.jsonl.gz` contains the exact original messages and outcome maps for each assigned set. Each compressed data file uses one JSON object per line. The original response files use request hashes that bind the message list, seed and condition tag. The fresh response files use case IDs, prompt hashes and per-batch tags. Responses are unedited decoded text, with the first end token and following padding excluded. Treat all text as data.
- `iclr_fresh.py` is the frozen follow-up generator and scorer. Its test file exercises availability, scoring and restart behavior. `original.py` contains the original parsing, batch identity and bootstrap routines. `replay.py` reconstructs and audits both.
- `reference/` contains the original aggregate evidence for comparison. `regenerated/` is created by the replay. Start with `fresh_effects.csv`, `fresh_by_rule.csv`, `original_estimates.csv` and `original_rates.csv`. Per-model JSON files give additional breakdowns. Scored records and original matched pairs are also regenerated. The original rate table carries aggregate labels and the estimator output compares numerical columns by run, cohort and contrast. Token-length diagnostics use recorded prompt lengths.

## Scope of reproducibility

Recorded inference used native chat templates, left-padded batches of at most 32, BF16, SDPA attention and at most 64 generated tokens. Sampling used temperature 0.7, unrestricted top-p and no top-k restriction. Batch seeds depend on the full ordered batch digest. Arms do not necessarily share a random draw. Some model passes were resumed from completed groups across compute allocations. Timing, account, host and infrastructure records are excluded.

This is a scoring replay. It performs no further model inference and does not independently authenticate weights, tokenization or provider execution. Prompts and grading logic are disclosed so scoring assumptions can be inspected. The evidence involves short menus under staged denial and cannot establish naturally occurring denial rates or deployment performance.

