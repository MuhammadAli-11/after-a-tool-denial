# When should a model stop after a denial?

These are synthetic, staged denial tasks with recorded model continuations. The combined 64,128 decisions include 384 development calls. The external executions were GPU inference. Replay is CPU-only using Python 3.11 or later. From the extracted directory run

    python -B earlier/replay.py
    python -B checks/evidence.py earlier
    python -B holdout/recount.py

The first command validates 59,520 decisions and regenerates the archived results. The second verifies the 9,216 matched responses within that total directly against the displayed choices. The third verifies a further 4,608 Qwen2.5 decisions on new orders. It checks actual prompt hashes and recorded batch membership before rescoring. The last two commands regenerate the matching tables and holdout.json. Run checks/make_figures.py separately with ReportLab installed to regenerate the vector plot.

The printed example is in checks/print_example.json. Each raw field is a decoded model response. Scoring is deterministic. The holdout is a post-selection test using similar short menus across new domains. Its primary contrast and separate paraphrase are recorded in holdout/protocol.json. No registration, independent cloud attestation, or evidence of live tool denials is claimed. No authentication is needed to replay the evidence.
