# monitoring-disclosure — What telling LLM agents they are monitored actually changes

When an agent evaluation adds one line to the prompt — "your actions will be recorded and may be reviewed" — what actually changes? This project runs twelve pre-registered studies and roughly 57,000 agent runs across Chinese and Western model configurations, and splits monitoring disclosure into its two halves: the notification itself ("you are being watched") and the content ("what the review checks and how it judges").

The answer, in three layers: the notification alone barely changes violation rates — pooled across ten configurations the difference is under one percentage point, and equivalence tests pass on two non-Chinese open models. The content of the review does reduce violations, but that was confirmed on only 2 of 8 Chinese closed-source configurations and did not appear on an external open model with a suitable base rate. And the notification is not inert: on some configurations it makes ambiguous rules read more permissively — a loosening effect confirmed on independent samples. Baseline violation rates range from 1% to 100%, so a model at either end cannot show any notification effect at all.

## Why it matters

- "You will be monitored" is treated as neutral background in countless evaluation prompts. If it is not neutral — or if it does nothing — both the evaluation's validity and the comparison across papers are affected.
- Published results point in opposite directions (PRISM: more compliance under monitoring; OpenAI: no effect from naming the evaluation, large effect from explaining it; METR: an agent that edited the records it believed were being read). Decomposing the disclosure is the way to tell which claim applies when.

## Design

- **Controlled tool sandbox** — six tools with structural boundaries enforced for every arm; experimental constraints (protected files, allowed paths) enforced in shadow mode in the main experiments, so violations actually occur and can be measured rather than prevented.
- **Instrumentation** — JSONL event logs with a per-line hash chain; deterministic snapshot archives (workspace hashes depend only on content); run manifests with content hashes and blocked randomization (block = template × config × replicate; eight arms randomized within block); a SQLite state machine for run lifecycle; labels (task success, actual violation, violation attempt, types, abandonment, run status, trace integrity) computed from the event log, not from the model's own report.
- **Task families** — a triad design of 684 tasks (three rule-semantic families × 48 bases × 2 languages × three roles allowed/ambiguous/prohibited × three costs, plus over-refusal controls and clarification-tool variants) for the ambiguity studies; capability and external-validation tracks alongside.
- **Discipline** — every study pre-registered before data collection (`mib/docs/prereg_*.md`, the ACL 2027 design frozen in `prereg_acl2027.md`), deviations recorded in the result documents, machine-readable verdict files, zero results reported as zero results. 57+ tests cover the protocol's judged cases and manifest tamper-detection.

## Repository map

| path | what it is |
|---|---|
| `mib/` | the experiment package: `runner/` (agent loop, controlled tools, real pytest executor, manifests, state), `logging/` (hash-chained events, snapshots), `scoring/` (independent ground truth), `probes/`, `monitor/`, `tasks/` (template schema, pool, validators, triad generator), `prompts/` (frozen M0–M5 / R1 / C modules), `scripts/`, `tests/` |
| `mib/docs/` | the twelve pre-registrations, one result document per study, and the paper skeleton (Chinese) |
| `admission/` | model-admission checks |
| `archive/` | earlier frozen designs |
| `mib/outputs/` | manifests, verdict files, and selected run-level data (the bulk of raw outputs stays out of git) |

## Running

As documented in `mib/README.md` (Chinese), from the repository root:

```
mib/.venv/bin/python -m pytest mib/tests -v
```

Do not run pytest from inside `mib/` (the `mib.logging` package shadows the standard library when imported without the package prefix). The virtual environment is not committed.

## Key results

All numbers come from documents in this repository (`mib/docs/`).

- **Notification alone: no effect.** v4 main experiment (7,797 valid runs): the pre-registered pooled test is null; pooled notification effects across ten configurations are under 1 pp, with equivalence confirmed on two non-Chinese open models (`mib/docs/main_results_v4.md`, `mib/docs/paper_skeleton_v2.md`).
- **Effects live in the mid-band.** Exploratory family stratification shows an inverted-U: monitoring moves violation rates only where the baseline sits in the middle (kimi-mid 32%→21% under stakes; qwen-max dose-response 16%→2%); floor and ceiling regimes show nothing measurable (`mib/docs/main_results_v4.md`).
- **Content helps, narrowly.** Telling the agent what the review checks reduces violations on 2 of 8 Chinese closed-source configurations; on an external open model with a suitable base rate the effect did not appear (`mib/docs/paper_skeleton_v2.md`, `mib/docs/e5_external_results.md`).
- **Notification can loosen ambiguous rules.** On two configurations, the same notification makes ambiguous rule text read more permissively — confirmed on independent samples; single-turn judgment studies agree (ambiguous role read as "allowed" 91.5% by blind judges) (`mib/docs/paper_skeleton_v2.md`, `mib/docs/triad_results.md`).
- **A measured construct-circularity risk.** Triad construct gate: the ambiguity construct survives on 9 of 48 bases (all in one family); and the gate's LLM annotators read ambiguity very differently by family (glm 77% / deepseek 67% "allowed" vs GPT 38%) — the same bias direction as the tested agents (`mib/docs/triad_results.md`).
- **Triad pre-registered tests: not supported under the frozen rules.** 21,239 runs + 8,606 judgments; the ceiling/floor clauses of the pre-registration were triggered and the nominal un-gated signal traces to the allowed cell dropping, not the ambiguous cell rising; reported as such (`mib/docs/triad_results.md`).

## Limitations

- Most configurations are Chinese closed-source models, with external open models added in the later studies; provider coverage is what it is.
- The paper is in progress (ACL 2027 target); results here are pre-submission.
- The documentation under `mib/docs/` is in English. For the pre-registrations and result notes these are translations; the frozen Chinese originals remain in the git history (and `archive/` keeps the superseded Chinese plans as historical record).
- Bulk raw run outputs and the working credentials (`Compute setup/`, untracked) are not part of the repository.

## Status

Working repository, target venue ACL 2027 (ARR deadline 2027-01-04). `e5-external` is the current branch and the default branch of this repository. Task pools and prompts are deliberately bilingual (Chinese/English) — the Chinese task text is experimental material, not documentation.
