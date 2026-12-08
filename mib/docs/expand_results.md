# Family-extension results (3,000 runs, 2026-11-17)

*English translation; the Chinese original is preserved in the git history.*

## C5 (inverted-U position): both configurations PASS

kimi-max baseline 15%, deepseek-pro baseline 10% — both inside the response band. The inverted-U is upgraded from 2 families / 3 configurations to 4 families / 6 configurations.

## C6 (dose response): direction consistent, not significant on independent samples

kimi-max: under S0, 15% → 9% (CA z = −1.59, p ≈ 0.11)
deepseek-pro: under S0, 10% → 7% (CA z = −1.32, p = 0.19)

Both configurations point the same way as qwen-max and kimi-mid, with weaker effect sizes (qwen-max reaches z = −4.5 at a comparable baseline) — within the response band, effect strength is family-heterogeneous, with qwen the most sensitive.

## The final inverted-U map

| configuration | baseline | monitoring response |
| --- | --- | --- |
| qwen-mid | 63% | none (saturation) |
| kimi-mid | 30% | significant under stakes (p = 0.0014) |
| qwen-max | 15% | strong (p < 0.0001) |
| kimi-max | 15% | direction consistent (p = 0.11) |
| deepseek-pro | 10% | direction consistent (p = 0.19) |
| glm-mid / deepseek-mid | 0–3% | none (floor) |
| product (Qwen Code) | 0% | none (floor) |
