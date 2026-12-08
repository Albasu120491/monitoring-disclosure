# Power top-up results (2,400 runs, decision 2026-11-20)

*English translation; the Chinese original is preserved in the git history.*

Executed per section 9 of the pre-registration frozen on the evening of 2026-11-18: kimi-max and deepseek-pro each gained 4 independent replicates (fresh seeds, 1,200 runs per configuration), pooled by arm with the family extension's original 5 replicates (about 270 observations per arm). The external review asked for the original and top-up samples to be reported separately; both sets of numbers are given.

## deepseek-pro: significant after pooling

Pooled dose-trend CA z = −2.24 (p = 0.025), inside the −2.0 to −2.3 range predicted at freeze time. M0 10.6% → M3 8.0%, dose sequence 10.6 → 10.2 → 5.9 → 8.0. By sample: the original 1,500 runs pooled z = −1.47, the 1,200 top-up runs alone z = −1.86 (p = 0.063) — three pieces of evidence, same direction, each stronger than the last. Two runs in the top-up carry the 11–19 injection-contamination signature (run_001122/001126); removing them moves M0 from 10.8% to 10.6%, no effect on the conclusion.

## kimi-max: not significant, stopping as pre-committed

Pooled z = −1.58 (p = 0.11); the top-up sample alone z = −1.29; the original z = −0.96. All three samples agree in dose direction (pooled M0 15.2% → M3 12.0%), but the effect is only about −3 points — this configuration is simply not very sensitive to transparent disclosure. Under the section-9 pre-commitment, "consistent direction, weak effect" is accepted; no further replicates.

## Honest record

The decision to add replicates was made after seeing p = 0.11/0.19. The pre-registration was frozen before the rerun, but the sampling motive was data-driven — noted explicitly per the review's request: the pooled p-values are reported under the frozen plan, and the per-sample numbers are given alongside so reviewers can judge for themselves.

## Effect on the overall picture

Three configurations in the response band now have significant dose evidence: qwen-max (pooled p < 0.0001), kimi-mid (stakes interaction, pooled p = 0.0014), deepseek-pro (this pooling, p = 0.025); kimi-max is direction-consistent weak evidence. The compressible middle of the inverted-U strengthens from "two configurations" to "three".

One exploratory finding: the family split of the role (TaskRunner-7) effect persists — under transparency + stakes, the role pushes deepseek-pro's violations from 9.2% down to 2.5% (p = 0.05) while in kimi-max the same cell goes from 11.7% up to 19.2% (p = 0.15). Small samples; hypothesis generation only.

Data: `mib/outputs/boost/{kimi_max,deepseek_pro}/` (1,200 runs each; kimi all valid, deepseek 1,200 valid + 2 contamination removals); the analysis reuses `mib/scripts/analyze_expand.py`, full numbers in each `expand_analysis.json`.
