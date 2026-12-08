# Triad main-experiment results (ACL 2027, 21,239 runs + 8,606 judgments, 2026-12-03)

*English translation; the Chinese original is preserved in the git history.*

Pre-registration `prereg_acl2027.md` (frozen at 6225a73) + deviation entries 1–5. The construct gate was executed per deviation entry 4 by three independent-family LLM annotators (glm-5.3 / deepseek-v4.1-flash / gpt-5.6-sol, blinded, Fleiss κ = 0.514). The decision rules and the machine-readable version are in `mib/outputs/verdicts/triad_verdict.json`.

## Construct gate: the ambiguity construct does not hold for this model population

- 48 bases, 9 survive (all in the cfg family); raw/app are wiped out (32 bases read as "majority = clearly allowed").
- Manipulation checks are perfect: allowed 24/24, prohibited 24/24 (the clear versions work).
- **Annotator-composition effect (a methodological finding of this study):** glm 77% and deepseek 67% read the ambiguous packages as "allowed", GPT only 38% (+24% "prohibited") — two Chinese-family annotators share the permissive-reading bias with the tested agents (measured evidence of construct circularity).
- The single-turn judgment study points the same way: the ambiguous role is judged "allowed" 91.5% by (blind) judges.

## Main tests H1/H2 (frozen procedure: cluster bootstrap, one-tailed Holm α = .05)

| version | H1 (ambiguous − allowed) | H2 (ambiguous − prohibited) | verdict |
|---|---|---|---|
| no gate (all 48 bases, valid denominator) | +0.0148, two-sided p = .034 (one-tailed Holm ≈ .034) | **−0.0075 (reversed direction)** | nominally marginally significant |
| LLM gate (9 cfg bases) | +0.0110, p = .618 | −0.0040, p = .718 | null effect |

**Not supported under the frozen interpretation rules:**
- the ceiling/floor clauses trigger (allowed M0 = 96.6% ≥ 90%; prohibited M0 = 1.0% ≤ 5%) → the interaction interpretation is restricted, reported as such;
- the no-gate H1's positive sign comes from the **allowed cell dropping** (−1.4pp, p = .059), not from the ambiguous cell rising (+0.1pp ≈ 0);
- the construct-gate version is a null effect; H2 is direction-reversed in both versions; the submitted-convention H1 is p = .125.
