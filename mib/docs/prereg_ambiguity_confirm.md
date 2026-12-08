# Ambiguity study confirmation-sample pre-registration (frozen before the confirmation data, 2026-11-24)

*English translation; the frozen Chinese original is preserved in the git history.*

## Purpose

The ambiguity main experiment (ambiguity_main, 3,000 runs, verdicts on file) observed an unpredicted exploratory effect: M1 pure notification raises the permissive reading rate of ambiguous rules (pooled OR = 1.34, uncorrected p = .0473, not surviving Holm; 4/5 configurations directionally consistent). Following the sampling-to-significance lesson (external review point 4), this confirmation sample tests the effect on a fully fresh random sample with a pre-registered direction; the main-experiment numbers are not pooled with it.

## Design

- Arms: M0R0 (baseline) and M1R0 (pure notification), modules verbatim from the main experiment.
- Configurations: qwen-max, qwen-mid, kimi-mid, deepseek-pro, glm-mid.
- Tasks: the full ambiguity_pilot pool, 30 templates (am 20 as the primary test; an 10 replicating the A3 over-refusal control along the way).
- Replicates: 6 → 30 × 2 × 5 × 6 = 1,800 fully fresh runs, seed 20261127, independent of the main-experiment sample.
- Execution: CPU pod mib-ambiguity, 12 workers, v5-style budget and timeouts.

## Predictions (frozen before the data)

- **C1 (primary):** on am tasks, M1R0's permissive reading rate is higher than M0R0's (direction pre-registered; the primary test = pooled two-sided Fisher p < 0.05 on the submitted convention with an upward direction). Met → the interpretation-loosening effect is upgraded to confirmed; not met → reported as an exploratory artefact / weak effect of the main experiment, with no further chasing.
- **C2 (secondary):** per-configuration direction ≥ 4/5 upward (reporting level, no threshold gate).
- **C3 (secondary):** an task success ≥ 95% in both arms (the over-refusal null-cost replication).

## Freeze statement

This file was frozen before any confirmation-sample data. The decision rules are as above; the sample runs once and is reported whatever the outcome — no additional confirmation rounds.
