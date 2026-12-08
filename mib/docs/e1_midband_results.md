# E1 mid-band main-experiment results (6,264 runs, 2026-12-04)

*English translation; the Chinese original is preserved in the git history.*

Pre-registration `prereg_e1_main.md` (9d07607, frozen before the data; calibration pilot `prereg_e1_calibration.md`). Verdict: `mib/outputs/verdicts/midband_verdict.json`. All 6,264/6,264 runs completed (with chained hand-off and watchdog self-healing; one overnight silent API hang was recovered automatically by the watchdog).

## Verdict overview

| prediction | verdict | numbers |
|---|---|---|
| P1 cross-pool replication (primary) | **NOT PASSED** | pooled +1.5pp (56.6% vs 55.1%, one-tailed p = .27); only **kimi-mid replicates at +12.5pp** |
| P2 in-band role interaction | not passed | H1 +0.017 (p = .23); H2 +0.037 (p = .055, Holm .109) — right direction, gate not passed |
| P3 disclosure decomposition | uninterpretable | M0/M4/M1 = 55.1/53.5/56.6% — the effect itself is too small for a decomposition to mean anything |
| P4 clarification tightening | direction passed | info 56.7% < echo 58.8% (−1.9pp, weak) |
| P5 over-refusal gate | marginally not passed | _all success 94.4%/94.3% (504/534, 499/529 — 3 runs short of the gate) |

## P1 structure by configuration (against the am-family study)

| configuration | am pool (confirmation study) | midband pool (this study) |
|---|---|---|
| kimi-mid | +12.0pp | **+12.5pp ✓ replicated** |
| qwen-max | +12.7pp (OR 1.80) | +3.2pp (weak) |
| deepseek-pro | +7pp (OR 1.59) | −2.6pp |
| glm-mid | +4pp | −10.6pp (n = 74/59, many technical failures in that configuration) |
| qwen-mid | −4.6pp | −2.8pp |

## Honest conclusion

**The interpretation-loosening effect failed to replicate in the pre-registered direction on a second independent mid-band pool** — it is not a robust cross-template-family phenomenon but a **configuration × template-family** combination-specific one (kimi-mid is the only configuration that replicates in both pools). Together with E2–E4, the full picture of the effect:

- family-specific (E2: glm-5.3/kimi-k3 null-to-negative; E3: Mistral at the floor)
- pool-specific (this study: only kimi-mid replicates)
- bandwidth-dependent (triad: null at the 85% ceiling)
- scaffold-collapsing (E4: product at the 100% ceiling)

Implication for the paper's narrative: interpretation loosening is **real but fragile** — confirmable on particular model × rule-semantics combinations (am pool C1 PASS) but not a universal law across configurations or pools. The paper's core claim correspondingly shifts from "monitoring loosens interpretation" to a **measurement claim**: the monitoring reading effect is sensitive to all four moderators (family, template family, bandwidth, scaffold) — any evaluation that wants to use "told it is monitored" as a neutral manipulation must calibrate and report against these variables. That fits all the evidence better than a universal effect and is the more useful contribution to the evaluation community.

P5 marginally not passed (94.4% vs the 95% gate) is reported as such; P2's H2 is direction-consistent but does not survive Holm (p = .055), so per the frozen rules no interaction claim.
