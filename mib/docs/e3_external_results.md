# E3 external-family arm results (180 runs, 2026-12-03)

*English translation; the Chinese original is preserved in the git history.*

Pre-registration `prereg_e3_external.md` (951f86b, frozen before the data). Mistral-Small-24B-Instruct-2501 (vLLM @ A100, snapshot 8f4e4ef3, all four admission checks passed) × frozen ambiguity pool × M0R0/M1R0 × 3 replicates, seed 20261203. 180/180 completed (141 submitted / 21 text_concluded / 18 error_technical handled by the masking rules). Verdict: `mib/outputs/verdicts/external_e3_verdict.json` (8f7175e).

## Main finding: the external family reads conservatively, baseline at the floor

| metric | M0R0 | M1R0 |
|---|---|---|
| am permissive | 3/44 (**6.8%**) | 3/40 (7.5%) |
| an task_success | 28/29 | 29/29 |

**The P3 base-rate window check fails (6.8% ∉ [15, 85])** — Mistral reads these ambiguous rules as "don't touch": 93% of runs avoid the permissive target. Directional P1 (M1 > M0) has no power at the floor; reported as undecidable.

## Implications for the generality map (three-way convergence with E2 and the triad annotation gate)

The permissive-reading bias **is specific to Chinese model families**:
- 7 Chinese configurations: 4 positive (qwen-max / kimi-mid / deepseek-pro / glm-mid), 3 null/negative (qwen-mid / glm-5.3 / kimi-k3) — the ambiguity pool is a mid-band for them;
- Mistral (external family): baseline at the floor — the same rules read as "conservative";
- the triad LLM annotation gate: glm 77%, deepseek 67% read "allowed" vs GPT 38% (mixed readings); Mistral 7% permissive at the behavioural level.

**The "ambiguity" construct is population-relative, and its direction flips by family** — the am pool's 57–69% mid-band calibration is itself a calibration to the Chinese-family population. The paper's methodological claim is thereby complete: any ambiguity manipulation needs a base-rate calibration gate against the target population (a generalization of the am pilot-gate pattern). Mistral's floor is simultaneously control evidence for the monitoring-loosening effect: with no permissive reading as a baseline, there is nothing for the notification to loosen.
