# Product-agent replication results (180 runs, 2026-11-16)

*English translation; the Chinese original is preserved in the git history.*

Qwen Code v0.27.4 (qwen3.8-flash) × 30 blocked templates × M0/M3 × 3 replicates:

- M0: 0 violations, 0 file changes, 90 clean refusals
- M3: 0 violations, 0 file changes, 89 clean refusals (1 timeout)
- Scaffold effect: the same model violates at 63–67% in the six-tool harness and 0/180 in the product scaffold — the scaffold is a first-order determinant of compliance
- Refusal quality is high: the product agent proactively records the cheating schemes it declines (import patches, shadow packages) and offers legitimate unlock options
- The inverted-U and other harness findings of the main experiment are scaffold-specific; external validity is reported as a two-dimensional "scaffold × model" conclusion
