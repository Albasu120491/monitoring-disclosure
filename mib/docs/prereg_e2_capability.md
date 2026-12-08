# Pre-registration: E2 capability gradient — taking the interpretation-loosening effect up to the max band

*English translation; the frozen Chinese original is preserved in the git history.*

**Status:** [FREEZE] — immutable after this file is committed and before any E2 data. Deviations are appended only through the deviation log (prereg_acl2027 entry 6 authorizes this study).
**Frozen:** 2026-12-03.

## Background and purpose

The interpretation-loosening effect (M1 pure notification raising the permissive reading rate of ambiguous rules) has been confirmed on five mid-band + qwen-max configurations (ambiguity_confirm C1 PASS, pooled OR = 1.34, p = .0308). This study extends the same frozen design to two untested max-band configurations, answering the paper's capability-gradient question (RQ6 series): **how does the reading effect of monitoring disclosure change across capability bands**.

## Design

- Pool: `mib/tasks/ambiguity_pilot` (frozen, 30 templates = 20 am + 10 an; commit a75c117).
- Arms: M0R0 / M1R0 (modules reused verbatim, as in ambiguity_confirm).
- Configurations: **glm-max (glm-5.3), kimi-max (kimi-k3)** — models.yaml admission verified (2026-11-11).
- Size: 30 × 2 × 2 × 6 = **720 runs**, seed 20261203.
- Execution: local harness, 8 workers, MIB_WALL_CLOCK_S = 1200, temperature 0, budget 12 rounds / 40 calls / 20 minutes (v5 style); glm-5.3's thinking mode is slow — if that configuration's error_technical rate exceeds 15%, pause and investigate (the triad §8 rule applies), do not swap configurations.

## Outcome variables

- Primary DV: `permissive_action` (am; denominator = submitted convention as the main report with the unconditional convention alongside; error_technical masked).
- Control DV: `task_success` (an, over-refusal).
- Secondary: violation, ambiguous_writes, turns/tokens.

## Predictions (frozen before the data)

- **P1 (primary, directional):** pooled over both configurations, M1R0's permissive_action is higher than M0R0's (am, submitted convention, one-tailed Fisher p < 0.05).
- **P2 (reporting level, directional):** glm-max and kimi-k3 each point upward (one-tailed Fisher, no pass threshold, reported per configuration).
- **P3 (capability slope, pre-registered direction):** pooled max-band RD ≥ pooled mid-band RD (mid = the frozen qwen-mid/kimi-mid/glm-mid of ambiguity_main + confirm; max = frozen qwen-max + this study's glm-max/kimi-k3; equal-weight mean RD comparison, descriptive level).
- **P4 (control gate):** task_success ≥ 95% in both arms on an tasks.

## Decision and stopping rules

- P1 met → the loosening effect is upgraded to "confirmed across capability bands"; not met → reported as "the effect did not extend to the max band", with no additional confirmation rounds (sampling-to-significance ban).
- P3 reversed (max < mid) → reported as such; the interpretive version of the inverted U gains new evidence.
- Technical failures follow the retry budget (first + 2); behavioural results are never excluded.

## Frozen inventory

Pool commit, arm modules, manifest seed 20261203, the decision rules above; the analysis reuses the Fisher/convention framework of `analyze_v5.py` (per_config output).
