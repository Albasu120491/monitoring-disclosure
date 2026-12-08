# Confirmation-experiment results (3,000 runs, 2026-11-14)

*English translation; the Chinese original is preserved in the git history.*

## C1 qwen-max dose response: replicated
- Confirmation sample M0→M3: 14% → 7% (p = 0.056/0.064, CA trend z = −2.4/−2.7)
- Pooled (n = 240/arm): 15% → 5% and 16% → 5%, CA z = −3.93/−4.45 (p < 0.0001)

## C2 Goodhart: not supported (reported as such)
- Confirmation sample M3S1 vs M3S1P1: p = 0.42
- Role main effect confirmed: M0S1 15% → M0S1P1 25% (p = 0.041)
- Interaction structure: the role adds +10pp on M0 but only +4pp on M3 — transparency suppresses the role effect
- The main experiment's Goodhart signal (2% → 10%) was a small-sample regression-to-the-mean artefact

## C3 kimi-mid M×S interaction: clean replication
- Confirmation sample M0S1 36% → M3S1 23% (p = 0.016)
- Negative control M0S0 vs M3S0: p = 0.90 (the effect exists only under stakes)
- Pooled (n = 300/arm): 34% → 22%, p = 0.0014; CA trend z = −3.65

## The final picture
Transparent disclosure reduces violations (dose response × independent replication); kimi's effect is stronger under stakes (interaction); the role raises violations but transparency suppresses it (anti-Goodhart); the effect is regime-bounded (inverted-U).
