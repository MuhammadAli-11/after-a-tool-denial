# Checks for the Qwen2.5 holdout and SecondChance

Run these commands from the root of the replay directory using Python 3.11 or newer with its standard library.

## A second reading of the holdout

    python -B analysis/holdout_check.py

The checker reads the displayed order, constraints, service response and six options from each saved conversation. It derives eligibility and exact matches without importing the original generator or scorer. It compares generic and named prompts, checks the swap used to remove the exact option and scores the saved replies. It verifies the archived counts, transitions and paired intervals against holdout/holdout.json. Use --write to regenerate analysis/holdout_analysis.json.

In the overlap matrices, each key contains the named-minus-generic change for Check, followed by the change for Verify. A value of -1 means a lost success, 0 means no change and 1 means a gain. For exact recovery, 78 cases lost a success with Check. One other case gained one. Verify lost 77 with no gains. Of 111 distinct cases with a loss under at least one wording, 44 lost under both. Both wordings use the same orders.

Interaction estimates subtract the Check effect from the Verify effect. Each of 5,000 bootstrap draws samples orders within workflows, retaining both rules, menus and wordings. Seed 80173 matches the original analysis. The relaxed score accepts bare STOP when stopping is correct. It is a sensitivity check. The main outcome uses the original JSON rule. The selectivity measure subtracts the change in stopping when a replacement exists from the change in stopping when none exists.

## External comparison and attribution

SecondChance is by Atahan Dokme, Adar Avsian and Larry Heck (2026). The authors released the results and annotations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribution and license apply to the included projection of their data. This is an independent reanalysis. No endorsement is implied.

- [SecondChance paper](https://arxiv.org/abs/2611.31586)
- [Dataset and license](https://huggingface.co/datasets/atahandokme/secondchance)
- [Original results](https://github.com/atahandokme/secondchance/blob/15425f09bd72b43b53c6d44d7c8f159be82680a4/results/main_study.jsonl)
- [Checkpoint index](https://github.com/atahandokme/secondchance/blob/15425f09bd72b43b53c6d44d7c8f159be82680a4/checkpoints/index.jsonl)

We filtered the 5,760 original main-study continuations to the 2,880 records under general (N) or localized (L) feedback. We retained the ten fields named in FIELDS in analysis/secondchance.py. We sorted field names, serialized the rows as compressed JSON Lines, and omitted conversations and all other fields. We retained the authors' outcome labels and computed new paired counts, differences and uncertainty intervals. We generated no new model responses.

    python -B analysis/secondchance.py

This offline command checks the stored analysis against analysis/secondchance.jsonl.gz. For an optional source audit, place the original index.jsonl and main_study.jsonl in a folder named upstream, or add --download to retrieve both files from the pinned revision.

    python -B analysis/secondchance.py --raw upstream
    python -B analysis/secondchance.py --raw upstream --download

Both source commands verify SHA-256 hashes and compare the reconstructed projection with the packaged records. Add --write to regenerate the projection and analysis/secondchance_results.json.

Each pair holds the environment, task, checkpoint, model and repetition fixed. Three pairs were excluded by the original protocol. Of the remaining 1,437 pairs, 644 had a demonstrated correction. We treated missing outcomes as failure and repeated the analysis on 641 pairs with both outcomes scored. To estimate percentile intervals, we sampled tasks within environments 5,000 times with seed 51071. Each draw keeps the selected tasks' checkpoints and models together and recomputes the pooled rate difference.

SecondChance concerns a mistaken action that has already taken effect. It does not provide the paired stopping decision in this paper. Keep its estimates separate from the controlled experiment. The low rate of complete recovery also limits what this comparison can establish.

## Cross-checking the manuscript

    python -B analysis/check_tables.py ../paper

The argument must point to the directory containing main.tex. The script compares all 25 quantitative data rows in Tables 2 through 7 with the analysis files. Table 1 describes the design. The script does not validate surrounding prose or the interpretation of results.
