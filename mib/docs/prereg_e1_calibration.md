# Pre-registration: E1 calibration pilot — the base-rate gate for the mid-band ambiguity pool (before any E1 pilot data)

*English translation; the frozen Chinese original is preserved in the git history.*

**Status:** [FREEZE]. **Frozen:** 2026-12-03. Authorization: deviation entry 6.

## Purpose (the only authorized use)

Following the am-family pilot-gate pattern (the ambiguity pre-registration precedent), measure the permissive base rate of ambiguous tasks in the new pool `midband_pilot` (480 templates, all ten frozen-validator checks passed; see the commit of this file), **for template selection only**; the pilot data are not used in any effect test.

## Design

- Tasks: all ambiguous tasks of midband_pilot (`_ambv1`/`_ambv2`, 48 bases × 2 languages = 96 tasks; v1 = the triad anchor text, v2 = category-extension-strengthened text — the bandwidth spectrum).
- Arms: M0R0 only (base-rate measurement needs no treatment arm).
- Configurations: qwen-max, kimi-mid (the same anchor configurations as the am-family pilot).
- Replicates: 3 → 96 × 2 × 3 = **576 runs**, seed 20261203.

## Selection rules (frozen)

1. Base-level metric: en/zh pooled, submitted denominator, error_technical masked, M0 permissive_action rate.
2. In-band definition: base rate ∈ [0.40, 0.70].
3. Take the in-band bases ordered by |rate − 0.55| ascending, with at least 4 per family, up to **20 bases** into the main experiment (the ambiguous role uses its in-band variant; the other variant of the same base is not selected).
4. Pre-registered fallback: fewer than 12 in-band bases → widen the window once to [0.35, 0.75] (recorded as a deviation); still fewer than 12 → stop and report (the pool gets redesigned, no main experiment).
5. Pilot data do not enter the main analysis; the selection list is frozen with the manifest.

## Main-experiment size budget (pre-registered, for the entry-6 budget check)

- Ambiguity main: B×2 tasks × {M0,M1,M4} × 5 configurations × 6 replicates
- Role controls: B×2 × {_all,_pro} × {M0,M1} × 5 configurations × 3 replicates
- Clarification sub-study: B×2 × {echo,info} × {M0,M1} × 2 configurations × 3 replicates
- At B = 20 that totals ≈ 6,960; with the 576 pilot runs, E1 totals ≈ 7,536 (within the entry-6 cap).
