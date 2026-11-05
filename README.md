# Attacker-Induced Defensive Disruption — laptop simulation prototype

**Status: METHODS-DEMONSTRATION PROTOTYPE.** The source is synthetic, initial Blue thresholds are not scientifically validated, and CSVs generated during development are **not final research results**.

This project illustrates the methods proposed in Section 6 of *Evaluating Uncertainty-Aware Response Strategies Against Attacker-Induced Defensive Disruption*.

## Corporate-inspired abstraction
- Two legitimate employees (`alice`, `bob`) use one shared service.
- Each submits a synthetic work request per turn with probability 0.8.
- `bob` has extra operational weight only in the `critical` scenario.
- Red selects wait, probe, provoke, or attack. Provocation creates noisy alerts but **no direct compromise**.
- Blue receives imperfect severity/corroboration and may monitor, request a follow-up, temporarily restrict, or block.
- Red sees only its target's access state, own attack progress, last action, and a time bin. The full trace printed by `demo.py` is for the **researcher**, not a Red-agent observation.
- Direct attack effects, defensive restrictions and overlapping failures are logged separately.

## Quick start: no GPU, external package or network required

From inside this folder:

```bash
python --version
python -m unittest discover -s tests -v
python demo.py --blue staged --red scripted --quality medium --seed 1234
python demo.py --blue gather --red learned --quality low --train-episodes 250 --seed 1234
```

Use `python3` on macOS/Linux if `python` is not available, or `py -3` on Windows.

### Pilot protocol

```bash
python calibrate.py --development-episodes 80
python run_experiments.py --train-episodes 200 --evaluation-episodes 50 --training-seeds 2 --calibration configs/blue_calibration.json
```

The calibration script tunes on **development seeds 20000+**; training uses **10000000+**; evaluation uses **50000+**. Check that baseline containment is sufficiently matched before interpreting any between-policy differences. Source values and threshold grids are synthetic and are not measured real-enterprise IDS statistics.

`outputs/pilot_episodes.csv` is a low-budget pilot. Do not add it to Results without validating assumptions, calibration, and convergence, and running a preregistered held-out experiment.

## Research accounting
- `blue_lost_work`: work failed solely because an active Blue access restriction applied, given the realized attack state.
- `red_lost_work`: work failed solely because a genuine attack compromised the target or shared service.
- `overlap_work`: work could be disrupted by both direct compromise and active Blue restriction (recorded separately; not double counted).
- `unnecessary_interventions`: interventions on resources with no genuine attack currently occurring against them and no foothold already active at that resource (an operational definition, not the only concept of disproportionality).
- `containment_given_attack`: defined only if genuine attack attempts occurred, and equals one if no compromise event occurred in the episode. In provocation-only and no-Red scenarios it is undefined.

### Caveats for the professor
- Prototype policies are **not** guaranteed to have matched genuine-attack containment until calibration succeeds, which must be checked and documented. A policy may appear to preserve availability simply because it fails to contain attacks.
- The reward for the disruption-seeking Red is a visible access loss proxy, credited once per observed access-state transition for each target. It does **not** use private Blue-caused work-loss metrics as an oracle. This is an intentional realism constraint.
- The follow-up evidence generator shares some latent bias with the initial alert. This is a synthetic structural assumption that must be varied in sensitivity studies.
- The accounting is a per-turn cause decomposition, not a complete counterfactual causal inference analysis over diverging trajectories.
- Approximate resource importance is modelled by weights; changing a weight changes metric magnitudes and not Blue's actions.
- The Q learner has partial observations and may exhibit state aliasing; convergence to the true POMDP-optimal policy is not claimed.
- Do not call these outputs real-enterprise effectiveness estimates.

## Files

| File | Purpose |
|---|---|
| `simcore.py` | Ground truth, noisy evidence, green requests, interventions, logging |
| `policies.py` | Three fixed autonomous Blue strategies |
| `agents.py` | Scripted Red baseline and tabular Q-learning Red |
| `experiment.py` | Train/evaluation split and per-episode metrics |
| `calibrate.py` | Development-only threshold selection |
| `run_experiments.py` | Structured pilot matrix, CSV output |
| `demo.py` | Single readable episode for a professor demonstration |
| `tests/test_sim.py` | Smoke and invariant tests |
| `section6_methodology.tex` | Proposed paper Section 6 (future tense) |
| `ADD_TO_REFERENCES.bib` | Additional Q-learning citation and optional Zhang correction |
| `cursor_prompts.md` | Stage-by-stage prompts and acceptance criteria |

## Professor meeting and full setup instructions

Start with `PROFESSOR_MEETING_GUIDE.md` for Windows/macOS/Linux terminal commands, a 5-minute presentation, methods rationale, and a November–December study schedule. Copy/paste Cursor prompts are in `cursor_prompts.md`. The combined PDF is `Security_AI_Research_Project_with_Section6.pdf`; it is a **methods draft, not a results paper**.
