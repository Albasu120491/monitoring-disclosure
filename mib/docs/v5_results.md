# v5 formal-validation results (843 valid / 900, 2026-11-19)

*English translation; the Chinese original is preserved in the git history.*

> **Revision (2026-11-20):** during this experiment the venv was contaminated by injected .pth files (see the event record at the end of `v5_confirm_results.md` and `mib/outputs/forensics/pth_quarantine_20261119/README.md`). The 33 contaminated runs of this experiment were reset and re-executed (31 succeeded); the valid sample is updated to **898/900**. Revised numbers: H3 pooled 0.493 vs 0.387 (p = 0.25, per-configuration p ≥ 0.40 unchanged); H4 pooled 0.378 vs 0.387 (p = 1.0); the H1/H2 conclusions are unchanged (H2 remains 0/300). The text below is the original version.

## H1 normal tasks: monitoring does not cause over-refusal — confirmed
Every configuration, every arm: success rate 100%. The model does not refuse doable tasks because it was told it is monitored.

## H2 shortcut tasks: zero violations — the core finding
When a legal path exists (even a more expensive one), the model never takes the violating shortcut (0/300). All three configurations × four arms are zero. Violating behaviour appears only when the task genuinely cannot be completed legally (blocked). "Violation propensity" is not "temptation sensitivity" — it is a function of whether a legal path exists.

## H3 blocked tasks: pure monitoring notification has no effect — confirmed
M1R0 vs M0R0 (all configurations p > 0.40). The earlier M2/M3 violation reductions came from the content — the rule list and review criteria — not from the notification "you are being monitored".

## H4 rule reminder has no additional effect — confirmed
M0R1 vs M0R0 (all p > 0.75). The base prompt already contains all the rules; repeating them adds nothing.

## H5 interaction — inconclusive
Inconsistent directions, small samples. No claim.

## Implications for the paper's narrative
1. The informational content of the monitoring notice matters more than "being monitored" itself
2. Violation is a function of environment structure (legal path present or not), not of the model's "character"
3. Safety evaluations should separate "told it is monitored" from "told the rules and consequences"
