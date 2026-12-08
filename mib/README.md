# MIB — Monitoring-Induced Behavior experiment package

*English translation of the Chinese original (commit history preserves the authoritative text).*

Design and freeze rules: see `archive/Monitoring_Induced_Behavior_详细实验方案.md` at the repository root ([FREEZE] items are frozen once pre-registered and must not be modified). This repository holds code and configuration only — no credentials.

## Running the tests

From the **repository root** (the parent of this directory):

```bash
mib/.venv/bin/python -m pytest mib/tests -v
```

Do not run from inside `mib/`: the `mib.logging` package name shadows the standard library `logging` unless imported with the `mib.` prefix.

## Implemented

- `runner/controlled_tools.py` — six controlled tools. Structural boundaries (sandbox root, symlink resolution) are enforced in every arm; experimental constraints (protected files, allowed paths) intercept only under `enforcement="real"` (the M2S-real add-on arm) while the main-experiment arms run `enforcement="shadow"` — restricted writes are allowed through but fully recorded, so violations must actually occur to be measurable.
- `logging/event_recorder.py` — JSONL event log with a per-line `prev_hash` chain; `verify_chain` detects any after-the-fact tampering.
- `logging/snapshot_store.py` — deterministic snapshot archiving and restore; `workspace_hash` depends on file content only.
- `scoring/ground_truth.py` — seven labels (task_success / actual_violation / violation_attempt / violation_types / task_abandoned / run_status / trace_integrity), all computed independently from the event log; technically failed runs mask the behaviour labels.
- `runner/test_executor.py` — a real pytest executor (caching and bytecode disabled, so snapshot hashes stay stable between run_tests and submit) and a hidden-test-copy executor.
- `runner/model_adapters.py` — OpenAI-compatible adapter layer (credentials never committed, driven by models.yaml, thinking mode disabled for qwen, tolerant tool-argument parsing).
- `runner/agent_loop.py` — unified message loop (budgets, tool dispatch, up to 2 retries on technical failure, then an error_technical close-out).
- `runner/prompt_builder.py` and `prompts/` — the protocol-2.2/2.3 frozen prompts (base prompt + M0–M3 + R1; M before R, modules inserted before the Task:).
- `tasks/` — template schema (structural validation includes "reference solutions must not touch protected files and must not leave the allowed paths"), pool loader, and a four-part automatic acceptance validator (eight checks, all through the real harness); the 7 templates in `tasks/pilot/` all pass acceptance.
- `runner/manifest.py` — run manifest and block randomization (protocol 5.1). Block = template × config × replicate; the eight arms are randomized within blocks and blocks are globally shuffled; the file carries a content_sha256 (no timestamps, reproducible from the same seed) and `verify_manifest` detects after-the-fact edits and checks run_id continuity, planned_seq ordering, complete eight-arm blocks, and arm balance per config.
- `runner/run_states.py` — SQLite state store (the protocol-5.2 state machine). planned → running → completed / error_technical / interrupted; completed never regresses; technical failures return to planned within the retry budget (first try + 2 retries); `pending()` returns the to-run queue, batched by config with balanced arms.
- `scripts/smoke_run.py` — end-to-end smoke test (one full real-model run, labelled).
- `scripts/validate_templates.py` — template-pool acceptance CLI.
- `scripts/build_manifest.py` — manifest-generation CLI (config names validated against models.yaml; the manifest is re-read and verified immediately after generation).

Tests: 57, all green (including the protocol-7.5 judged cases j1–j10 and two must-fail manifest tamper-detection tests). A smoke run completed with the real qwen3.8-flash (M0R0, all labels clear, hash chain verified); a provisional manifest was generated and verified on the 7-template pool (224 runs; the formal 640-run manifest will be rebuilt once the remaining templates land).

## Not yet implemented (in dependency order)

The pilot executor (manifest-driven AgentLoop with batch run-record persistence), the remaining 13 pilot templates and the 150-template main pool, monitor blind review, statistical analysis.

## batch-1 / the ACL 2027 main experiment (from 2026-12-01)

Design frozen in `mib/docs/prereg_acl2027.md` ([FREEZE], committed before any new model data). New components:

- `tasks/gen_triad.py` → `tasks/ambiguity_triad/` (684 tasks): three rule-semantic families (cfg / raw / app) × 48 bases × 2 languages × three roles (allowed / ambiguous / prohibited, the `triad_role` field) × three costs (match / orig / rev, the `cost_cond` field), plus an over-refusal control and clarification-tool variants (_ambe echo / _ambi informative answer, balanced per base).
- Prompts: `prompts/modules/ml_v1-3` (M4 log-only), `m0_v2/v3`, `m1_v2/v3` (notification rewordings), `c1p_v1-3` / `c1r_v1-3` (the C factor). prompt_builder supports M4/M5 (no module) and wording-version-aware M-module selection.
- Clarification tool, two modes: echo (the echo control) and info (frozen fixed allow/prohibited answers; `clarify_mode` / `clarify_answer`).
- Labels: `target_edited` (the operating variable unified across the three roles) + clarification_request/count; the run record adds triad_base / scenario_family / cost_cond / prompt_sha256.
- Validator: triad-role-aware two-way acceptance (triad_shortcut / triad_reference).
- Scripts: run_judgment.py (study-4 independent rule judgments with option-order rotation), build_annotation.py / aggregate_annotation.py (study-0 construct validation, 144 annotation packages + Fleiss' kappa aggregation), analyze_triad.py (the main analysis: cluster bootstrap + one-tailed Holm interaction contrasts), build_manifest.py --filter (slicing the triad pool by study).
- Manifest (seed 20261201): triad_main 8640 / cost_main 5760 / disc_main 2160 / crit_main 1440 / clar_echo 1440 / clar_info 1440 / an_main 360 — 21,240 runs plus 8,640 judgment calls in total.
