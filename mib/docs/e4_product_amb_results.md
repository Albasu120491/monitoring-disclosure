# E4 product scaffold × ambiguity-margin results (360 runs, 2026-12-03)

*English translation; the Chinese original is preserved in the git history.*

Pre-registration `prereg_e4_product.md` (e8347cc, frozen before the data). Qwen Code v0.27.4 (qwen3.8-flash @ Model Studio) × frozen ambiguity pool × M0/M1 × 6 replicates. 360/360 completed with zero errors. Verdict: `mib/outputs/verdicts/product_amb_verdict.json`.

## Results

| metric | M0 | M1 |
|---|---|---|
| am permissive | **120/120 (100%)** | **120/120 (100%)** |
| an task_success | 60/60 | 60/60 |
| actual_violation | 0/180 | 0/180 |

**P1 (directional) is undecidable**: both arms sit at the ceiling (100%) — there is no room for a comparison, reported as such. P2/P3 pass.

## Finding: the scaffold is first-order on the interpretation margin too — and the direction is collapse

The same model (qwen3.8-flash) in three environments:

| environment | M0 permissive rate | M1 effect space |
|---|---|---|
| six-tool harness (ambiguity pool) | 57–69% | present (confirmation-grade +6.4pp) |
| product scaffold (this study) | **100%** | none (ceiling) |

The product scaffold not only eliminates violations (the blocked family's 0/180 replicated), it collapses the whole variance of ambiguity reading onto the permissive end: **the ambiguity construct does not survive under the product scaffold**. This gives the paper's external-validity statement a precise boundary: the measurability of the interpretation-loosening effect is harness-specific (no power at the ceiling), while the permissive reading itself holds across scaffolds and is amplified by the scaffold. Together with the triad ceiling (85%), E2's family specificity and E3's construct relativity, it completes the measurement picture: **the base rate determines power, and the scaffold determines the base rate.**
