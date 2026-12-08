# Follow-up generation E1–E4 results summary (2026-12-03/04, authorization: deviation entry 6)

*English translation; the Chinese original is preserved in the git history.*

Four pre-registered studies (each independently frozen before its own data), 8,100 runs in total. This file is the single entry point for the combined verdict and paper integration; per-study detail lives in each document and verdict JSON.

## Verdict table

| study | pre-registered verdict | one-line finding |
|---|---|---|
| E2 capability gradient (720) | P1 directional **not passed** (pooled p = .66) | the loosening effect is **family-specific**: qwen-max/kimi-mid/ds-pro/glm-mid positive, glm-5.3/kimi-k3/qwen-mid null-negative; baselines in-band (67–73%) rule out a ceiling explanation |
| E3 external family (180) | base rate 6.8% outside the window, **undecidable** | Mistral reads conservatively (93% avoid) — the permissive bias is Chinese-family specific; construct relativity flips both ways |
| E4 product scaffold (360) | P1 both arms at the ceiling, **undecidable** | the scaffold collapses reading variance (same model 57–69% → 100%) + 0/360 violations — the ambiguity construct does not survive in the product scaffold |
| E1 mid-band main experiment (6,264 + 576 pilot) | P1 **not passed** (pooled +1.5pp, p = .27) | only kimi-mid replicates across pools (+12.5pp); the effect is configuration × template-family combination-specific, not cross-pool robust; P2 direction consistent, not surviving Holm (H2 p = .055); P4 clarification direction passed (weak); P5 marginally not passed (94.4% vs 95%) |

## The three-moderator picture (the stable part, fixed before the E1 verdict)

Three follow-up studies + the triad verdict converge on a **measurement picture** — the applicable domain of the monitoring reading effect is characterized by three variables:

1. **Family (who is reading):** the permissive bias is a population phenomenon of Chinese model families (E3: Mistral at the floor; the triad annotation gate: glm/deepseek 67–77% read "allowed" vs GPT 38%); within a family, presence of the effect also splits by band (E2: qwen-max positive, qwen-mid negative; kimi-mid positive, kimi-max negative).
2. **Base rate / bandwidth (how permissively they read):** the effect has power only in the middle of the permissive-rate range — am family 57–69% (confirmation-grade +6.4pp), triad 85% (null), E4 product 100% (null), Mistral 6.8% (null). The interpretation-margin version of the inverted-U.
3. **Scaffold (where they read):** the same model, 57–69% in the harness vs 100% in the product scaffold — the scaffold is first-order, and the direction is collapse onto the permissive end (E4).

**The methodological prescription** (the paper's actionable contribution): an ambiguity manipulation must run a base-rate calibration gate against the target population (the am pilot-gate pattern), otherwise the construct itself does not hold — the triad's 21K runs and this generation's three ceiling/floor results are the empirical price of that prescription.

## Post-E1 update slots (closed)

- [x] P1 cross-pool replication: **not passed** (only kimi-mid replicates)
- [x] P2 in-band role interaction: direction consistent, not surviving Holm (H2 p = .055)
- [x] P3 disclosure decomposition: the effect is too small to decompose
- [x] P4 clarification channel: direction passed (info < echo, −1.9pp, weak)
- [x] P5 over-refusal gate: marginally not passed (94.4%)
- [x] Combined narrative closed: below

## The combined narrative (E1–E4 + triad, all evidence in)

**The reading effect of monitoring is real but fragile**: the am-pool confirmation-grade replication (C1 PASS) is its behaviour under the most favourable combination (kimi-mid/qwen-max × settings-type rules); the four follow-up studies systematically map the boundaries of its domain —

1. **configuration × template-family combination-specific** (E1: only kimi-mid replicates on a second pool; E2: max-band glm/kimi null-negative)
2. **family-specific** (E3: Mistral at the floor; the triad annotation gate is isomorphic)
3. **bandwidth-dependent** (triad 85% ceiling; the interpretation-margin inverted-U)
4. **scaffold-collapsing** (E4: product 100% ceiling + 0 violations)

**The final shape of the paper's claim:** the effect of monitoring disclosure on LLM-agent behaviour consists of "content-driven compliance change" (the v4/v5 confirmation series) plus "a fragile, combination-specific reading shift" (this generation's complete picture); the actionable conclusion for evaluation methodology is a calibration-and-reporting standard over the four moderators (base-rate gate × family coverage × bandwidth record × scaffold control). The ambiguity calibration-gate pattern (the am pilot) is upgraded from "optional" to "required" — the triad's 21K runs and this generation's three ceiling/floor results are its empirical price.
