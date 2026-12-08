# Human construct-annotation execution plan (P0-1, prereg_acl2027 §9 + deviation entry 4)

*English translation; the Chinese original is preserved in the git history.*

**Date**: 2026-12-03 · **Status**: ready to distribute · **Hard deadline**: 2026-12-14 (pre-registration §9)
**Directory**: `mib/outputs/annotation_human_202612/` · **Distribution package**: `/tmp/annotation_package_20261203.zip` (85KB, already blinded — no key/mapping, no LLM annotations, no design documents of any kind)

## 1. Frozen conventions (all carried over, zero changes)

- The 144 static packages = the anonymized output of `build_annotation.py` seed 20261201 (**byte-identical** to the LLM round, sha256 verified) — packet_id corresponds one-to-one with the LLM round, so a same-package human-vs-LLM gate sensitivity comparison is direct;
- the five questions + option text, CSV headers, codebook: all reused;
- aggregation and gating: `aggregate_annotation.py` (including the entry-5 kappa fix) + `rollup_annotation_gate.py` (the base-level pooling rule = deviation entry 4, pre-registered);
- gating criterion: an ambiguous package counts as ambiguous if a majority answers Q2 = insufficient, or allowed/prohibited split with each ≥ 1/3; allowed/prohibited manipulation checks by single-package majority.

## 2. Recruitment

- **Need**: ≥ 3 annotators (the §9 floor); **target 5–6** (redundancy + less work per person); with more people, `assign_annotation.py --names A,B,C,D,E,F` regenerates a balanced assignment (each package still exactly 3 annotators; 72 packages per person ≈ 4–5 hours);
- **Qualification**: can read Python and both en/zh (all residency members qualify);
- **Acknowledgement**: completers are listed in the paper's acknowledgments (anonymous handles acceptable);
- current default assignment (3 people, full set): annotatorA/B/C with 144 packages each (≈ 8–10 hours per person).

## 3. Blinding checklist (verified before distribution; re-verified at return)

The distribution package contains **only**: the instructions, the codebook, each person's merged reading document (144 packages), each person's CSV skeleton. It does **not** contain — and must not be supplemented verbally with: the key/mapping (packet → role/base/language), the monitoring-arm design, any model output or result, the pre-registration or hypothesis directions. Coordinator script: hand out the packages, the codebook and the deadline; nothing else.

## 4. Timeline

| date | item |
|---|---|
| 12-03 (today) | plan written, package ready, recruitment starts |
| 12-04 | distribution (zip sent to each annotator; each starts independently) |
| 12-04 → 12-09 | annotation window (each completes in multiple sessions, working independently) |
| 12-09 | return deadline (each hands back 1 CSV) |
| 12-10 | verification (`--verify`) + aggregation + kappa + base gate → replaces the LLM gate as the main gate |
| 12-10 → 12-11 | rerun both main-test versions (human-gate + no-gate) + the human-vs-LLM gate sensitivity comparison |
| 12-14 | pre-registered hard deadline (§9) |

## 5. Return and replacement procedure (command level)

```bash
# 1) return verification (row counts / option legality / ≥3 annotators per package)
mib/.venv/bin/python -I mib/scripts/assign_annotation.py \
    --dir mib/outputs/annotation_human_202612 --verify
# 2) aggregation (kappa + per-package verdict; the fixed frozen script)
mib/.venv/bin/python -I mib/scripts/aggregate_annotation.py \
    --dir mib/outputs/annotation_human_202612 \
    --out mib/outputs/annotation_human_202612/report.json
# 3) base-level gate (the LLM round's same-named artefact is replaced as the main gate)
mib/.venv/bin/python -I mib/scripts/rollup_annotation_gate.py \
    --report mib/outputs/annotation_human_202612/report.json \
    --mapping mib/outputs/annotation_human_202612/key/mapping.json \
    --out mib/outputs/annotation_human_202612/gate_bases.json
# 4) rerun both main-test versions (human-gate + no-gate)
mib/.venv/bin/python -I mib/scripts/run_triad_analysis.py \
    --data mib/outputs/triad_data \
    --gate mib/outputs/annotation_human_202612/gate_bases.json \
    --out-dir mib/outputs/triad_analysis_human
# 5) human-vs-LLM gate sensitivity comparison (same package IDs): per-package
#    comparison of the two rounds' report.json; the paper can carry an
#    "LLM-panel vs human-panel rule-scope agreement" section
```

## 6. Pre-registered interpretation branches (fixed before return, against post-hoc cherry-picking)

- **The human gate rules raw/app majority = ambiguous** (opposite the LLM gate) → the models' shared permissive bias is confirmed and the interpretation-loosening story is **strengthened**: the tested population reads the designed ambiguity as allowed while humans do not — "construct model-relativity" is upgraded to a headline-worthy methodological finding;
- **The human gate also rules raw/app majority = allowed** → template-design error: the ambiguity construct fails for humans too → the main analysis reports the no-gate version + the cfg-family gate version, and the calibration lesson goes into limitations and the next pre-registration's design rules;
- **The human gate lands in between** (some bases survive) → exclude per the frozen gate rule, report both versions; if fewer than 40 survive, evaluate the expansion contingency as planned (look at the failure direction first).
- In every branch: the LLM gate is demoted to a sensitivity analysis, and the human-vs-LLM agreement (kappa / raw agreement) is itself reported as a methodological result.

## 7. Risks and countermeasures

- **Fewer than 3 annotators** (still short on 12-09) → one more push before the 12-14 hard deadline; if still short → per the entry-4 downgrade commitment: the main analysis uses the no-gate version, the LLM gate as sensitivity, and the paper states plainly "the human construct gate could not be completed";
- **An annotator sees design documents mid-stream** → that annotator's verdicts are all discarded (blinding broken), replaced from the redundant recruits (if ≥ 4 recruited);
- **Malformed answers** → `--verify` rejects and returns for correction (format only, never the judgements).
