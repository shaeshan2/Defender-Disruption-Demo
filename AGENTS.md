# Project instructions for Cursor Agent

Research goal: a reproducible, CPU-only, corporate-inspired *simulation* of attacker-induced defensive disruption under uncertain evidence. No real network attack code, packet generation, real accounts, malware, exploitation, cloud infrastructure, or external APIs.

## Scientific invariants
1. Red is the only reinforcement-learning agent (tabular Q-learning). Blue policies are fixed but autonomously select actions.
2. Red receives only `RedObservation` (own action, target, observed access effect, own attack progress, phase). Never grant Red direct access to Blue risk, hidden attack labels, or green work lost.
3. Red's training reward must be derived only from plausible attacker-visible consequences and own success/cost. `weighted_blue_loss` is a **researcher-only** evaluation field.
4. Blue receives only `Evidence`, with no true activity kind or attack-progress state.
5. Separate direct Red-caused harm, Blue-caused legitimate-work loss, and overlaps. Never claim every lost request has a unique cause when both effects could apply.
6. Follow-up evidence is delayed and imperfect; no ground-truth oracle.
7. Every scenario is deterministic under the same seed, within the same program and configuration.
8. Train Red independently against each frozen Blue policy; evaluation seeds must be disjoint from train and calibration seeds.
9. The initial policies are **uncalibrated** until `calibrate.py` has been run. Report policy calibration shortfalls.
10. Always distinguish: (a) source-grounded research evidence, (b) simulation assumptions, (c) tests/smoke outputs, (d) finished experiment findings.

## Development workflow
- Use Python standard library where possible. Keep modules readable enough for student presentation.
- Make one scoped change at a time; run `python -m unittest discover -s tests -v` after each change.
- Prefer simple command-line demonstrations and CSV outputs to GUI infrastructure.
- Write code comments explaining scientific assumptions and information access.
- Do not write or fabricate Results, statistical significance, paper charts, or scientific conclusions from demo runs.
