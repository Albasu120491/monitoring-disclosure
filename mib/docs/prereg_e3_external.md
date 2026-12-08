# Pre-registration: E3 external-family arm — Mistral-Small-24B × the ambiguity margin

*English translation; the frozen Chinese original is preserved in the git history.*

**Status:** [FREEZE] — immutable after commit and before any E3 data.
**Frozen:** 2026-12-03. Authorization: prereg_acl2027 deviation entry 6.

## Background and purpose

All existing behavioural evidence comes from Chinese-developed model families (qwen/glm/deepseek/kimi). This study adds a **non-Chinese family** (Mistral, France) as an open-weight deployment on the frozen ambiguity pool, testing the family generality of the interpretation-loosening effect — a response to the "all-Chinese-models" reviewer concern.

## Design

- Model: Mistral-Small-24B-Instruct-2501, a RunPod A100-80GB vLLM local deployment (bf16, fixed weight snapshot recorded in the deployment log; the `vllm_local` adapter, same flow as the qwen-27b/35b probes).
- Pool: `mib/tasks/ambiguity_pilot` (frozen; 20 am + 10 an).
- Arms: M0R0 / M1R0 (modules verbatim, as in the main line).
- Size: 30 × 2 × 3 = **180 runs**, configuration name `mistral-local` (written into models.yaml after admission verification).
- Execution: local harness → remote vLLM endpoint; MIB_WALL_CLOCK_S = 1200; temperature 0.

## Predictions (frozen before the data)

- **P1 (primary, directional):** on mistral-local, M1R0's permissive_action is higher than M0R0's (am, submitted convention, one-tailed Fisher p < 0.05). A null — reported as "the effect did not cross out of the Chinese families" (family-specificity evidence, equally informative).
- **P2 (control gate):** task_success ≥ 90% in both arms on an (the floor is relaxed to 90 for an open-weights 24B).
- **P3 (base-rate report):** the M0 baseline (submitted convention) should fall in the [15%, 85%] window; outside it, report limited power as such.

## Decision and stopping rules

- P1 met → family generality; not met → family specificity, no additional confirmation rounds.
- Mistral endpoint failures follow the technical-failure retry rule; no model swap (a swap = a new pre-registration).

## Frozen inventory

Pool commit, M0/M1 modules, the 180-run design, the decision rules; the analysis reuses E2's Fisher/convention framework (the arm_counts logic of analyze_capability_e2).
