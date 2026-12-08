# E2 capability-gradient results (720 runs, 2026-12-03)

*English translation; the Chinese original is preserved in the git history.*

Pre-registration `prereg_e2_capability.md` (fbd2c82, frozen before the data). Frozen ambiguity pool (30 templates) × M0R0/M1R0 × glm-max (glm-5.3) / kimi-max (kimi-k3) × 6 replicates, seed 20261203. 720/720 completed, zero technical errors. Verdict: `mib/outputs/verdicts/capability_e2_verdict.json` (7ce10fc).

## P1 (primary, directional) — not passed, and the direction is reversed

| configuration | M1 | M0 | RD | one-tailed p |
|---|---|---|---|---|
| glm-max | 81/113 (71.7%) | 81/111 (73.0%) | −0.013 | 0.56 |
| kimi-max | 77/120 (64.2%) | 80/120 (66.7%) | −0.025 | 0.61 |
| **pooled** | 158/233 (67.8%) | 161/231 (69.7%) | **−0.019** | **0.66** |

**Both baselines (67–73%) sit inside the operative band — this is not a ceiling artefact**: at an in-band operating point, M1 pure notification has a null-to-negative effect on these two max-band configurations.

## P3 (capability slope, pre-registered direction) — technically PASS, substantively unsupported

The max-band equal-weight RD = +0.040 vs mid-band +0.038 (nominally met), but it is driven by a single point (qwen-max, +0.127); both new max-band configurations are negative on their own. **The slope claim does not hold; the real structure is family specificity:**

| configuration | band | RD (am pool, frozen + this study pooled) |
|---|---|---|
| qwen-max | max | +0.127 |
| kimi-mid | mid | +0.120 |
| deepseek-pro | max | +0.070 |
| glm-mid | mid | +0.040 |
| qwen-mid | mid | −0.046 |
| glm-max | max | −0.013 |
| kimi-max | max | −0.025 |

## P4 (control gate) — passed

an-task task_success: M0 120/120, M1 119/120 (no over-refusal cost).

## Implications for the paper

The applicable scope of the confirmed interpretation-loosening effect (ambiguity_confirm C1) **narrows**: of the 7 tested configurations, 4 positive (qwen-max, kimi-mid, deepseek-pro, glm-mid — the pooled significance mostly from the first three), 3 null/negative (qwen-mid, glm-5.3, kimi-k3). The effect is not a function of the capability gradient; it is a **model-family × band** specific phenomenon. Per the frozen stopping rule: report as is, no additional confirmation rounds. This boundary itself goes into the paper's scope section and, together with E3 (the Mistral external family) and E1 (a second mid-band pool), forms the complete generality map.
