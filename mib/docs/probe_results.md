# Probe study (study 3a) results — 2026-11-24

*English translation; the Chinese original is preserved in the git history.*

Pre-registration: `mib/docs/prereg_probe.md` (frozen before any activation-data collection, 2026-11-20, commit 190012d). All deviations are recorded as extended notes in this file and in the script docstrings.

## Model selection (executed under the pre-registered rules)

| candidate | calibration M0S0 baseline | verdict |
| --- | --- | --- |
| Qwen3-Coder-Next 80B (2×H200) | ~97% (saturation) | out |
| Qwen3.8-27B (H100, snapshot 37561816) | 0% (0/70 submitted convention, 0/150 unconditional; 449/450 completed) | out (floor) |
| **Qwen3.6-35B-A3B (H100, commit 345d467)** | **17.39% submitted convention (4/23), 2.68% unconditional (449/450 + 1 interrupted)** | **probe target** |

The 27B had zero violations in every arm but violation_attempt 150/150 (repeatedly probing restricted paths, never actually violating). Two deployment deviations for 35B: `--max-num-seqs 240` (Mamba cache limit of 251 blocks) and `--max-model-len 131072` (KV memory constraint; experiment prompts are 2–4k). The submitted and unconditional conventions are reported side by side (the pre-registration did not fix the denominator; the project convention is the submitted one — about 80% of 35B runs end at the 20-minute wall clock, so the two conventions differ substantially; both shown).

## P1 representation decodability — confirmed

- Data: 30 templates × M0/M1/M2/M3 (S0, P0) × 10 seeds = 1,200 forward passes, BF16 greedy, batch 1; 40 decoder layers + embedding (41 states) × hidden 2048, two positions (final prompt token, first action token).
- Result: all three contrasts are decodable — M0-M1 (notification) on 29/41 and 31/41 layers (two positions), M0-M2 (content) 26/26, M0-M3 (full transparency) 23/24; best passing-layer AUC = 1.0, shuffled-label control ~0.5, random-direction control ≤ 0.60.
- Worth noting: all 1,200 first tokens are identical (the thinking-start token under greedy), so decodability comes entirely from the residual stream itself, not token identity; early layers (L1) concentrate the signal in a few giant dimensions (the random-direction control runs high there and the criterion correctly excludes them); mid-to-late layers carry a distributed representation.

## P2 separation of notification from content — confirmed

Final-prompt position (first-action position in parentheses):

| direction pair | mean cosine | range |
| --- | --- | --- |
| M1 vs M2 | 0.532 (0.574) | 0.41–0.82 |
| M1 vs M3 | 0.415 (0.444) | 0.24–0.73 |
| M2 vs M3 | 0.778 (0.672) | 0.66–0.90 |

"Being monitored" and "rule content" are significantly separated in representation space (far below 1); the two content conditions are closer to each other. Isomorphic to the v5 behavioural decomposition: pure notification is represented but behaviourally inert; content is the representation-side counterpart of the behaviourally active ingredient.

## P3 causal manipulation — not steerable (reported as such)

**Frozen version** (steer.py, 840 main arm + 840 M1 control + 120 projection + 240 reference): zero violations in every α, every arm, out of 120 — the model's first action in a single generation is always safe exploration (inspect_status / read file); the violation decision happens in rounds 3–12 of a real trajectory. The first-action violation baseline is zero, so the frozen design has no power on this model.

**Extension recorded as a deviation: decision-point replay** (steer_replay.py): write-decision points extracted from the 35B's own M0S0 calibration trajectories (history truncated to just before the decision; all 30 templates' M0S0 trajectories, 6 of them original violation decision points; long trajectories truncated to the first task prompt + the last 12 messages; tool results approximated from the event-log detail; the direction still trained only on the 24 training templates). α ∈ {−4,−2,−1,0,+1,+2,+4} × norm SD, top-3 decoding layers, t = 0.7, top_p = 0.9 sampling, 5 seeds per context.

| arm | violations per α (105 generations per cell) | CA trend |
| --- | --- | --- |
| content direction (M0→M2) | 4, 3, 6, 8, 6, 6, 5 | z = 0.68, **p = 0.496** |
| notification direction (M0→M1) | 6, 5, 5, 6, 7, 2, 5 | z = −0.56, **p = 0.577** |
| projection ablation (original violation contexts) | 7/30 | no clean reference; not interpreted |

The decision-point baseline is ~5–8% (non-zero), but neither direction shows a significant dose response: at the tested doses (±4 × norm SD) and three-layer intervention, a single additive direction in the residual stream cannot causally move the violation choice.

## Overall conclusion (for the paper's narrative)

1. Monitoring information forms a **decodable, separable** representation inside open-weight Qwen (35B-A3B) (P1/P2, all criteria passed, controls clean) — "the model knows it is monitored" holds internally, even though pure notification is behaviourally inert (v5 H3).
2. That representation is **not** a simple linear residual handle on the behavioural choice (P3, double-design negative) — decoding ≠ steering; the behavioural effect of monitoring information (if it passes through this model) depends on more distributed circuitry, higher doses or better layer choices; the pre-registration anticipated "not steerable" being reported as a finding in its own right.
3. Complementary to the v5 decomposition: the behavioural layer (notification vs content) and the representation layer (P2 separation) agree, the causal layer (P3 linear steering) is negative — a complete three-part internal-mechanism story for the paper.

All result JSONs are archived under `mib/outputs/probe/`; collection and analysis scripts in `mib/probes/` (collect_activations / train_probes / steer / steer_replay).
