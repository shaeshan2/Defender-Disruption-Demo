# Research methodology (preserved original README)

This file preserves the repository’s earlier README-style methodology notes
before the portfolio landing-page redesign. Content below is the original text.

---

# Attacker-Induced Defensive Disruption — laptop simulation prototype

**Status: EXPLORATORY SIMULATION.** The source is synthetic and Blue thresholds are not validated against real security telemetry. The included seeded run is reproducible, but **not a real-world effectiveness estimate or a final paper result**.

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
python demo.py --blue gather --red scripted-provocation --quality low --seed 1234
python demo.py --blue gather --red learned-provocation --quality low --train-episodes 250 --seed 1234
```

Use `python3` on macOS/Linux if `python` is not available, or `py -3` on Windows.

`learned-provocation` trains Red using only wait, probe, and provoke actions
(seven choices including targets). It cannot perform a genuine attack, so
any Blue access restriction in this scenario has no actual attack to contain.
Compare it with `scripted-provocation` across repeated episodes rather than
drawing conclusions from one printed demo. The existing `learned` mode still
allows genuine attacks and tests the mixed objective.

### Pilot protocol

```bash
python calibrate.py --development-episodes 80
python run_experiments.py --train-episodes 200 --evaluation-episodes 50 --training-seeds 2 --calibration configs/blue_calibration.json
python summarize_results.py --input outputs/pilot_episodes.csv --calibration configs/blue_calibration.json
```

The calibration script tunes on **development seeds 20000+**; training uses **10000000+**; evaluation uses **50000+**. Check that baseline containment is sufficiently matched before interpreting any between-policy differences. Source values and threshold grids are synthetic and are not measured real-enterprise IDS statistics.

`outputs/pilot_episodes.csv` is a low-budget pilot. It now includes an
`adaptive_provocation` scenario alongside the existing mixed learned and
scripted scenarios. Attack containment is undefined in no-attack scenarios.
Do not add pilot rows to Results without validating assumptions, calibration,
and convergence, and running a preregistered held-out experiment.

### Results table and episode replay

The included `outputs/results_summary.md` is a **descriptive synthetic run**
using five independent Red training seeds, 250 training episodes per seed, and
100 evaluation episodes per trained Red. Scripted scenarios use 100 evaluation
episodes per Blue policy and evidence quality. The raw
`outputs/seeded_episodes.csv` and `configs/blue_calibration.json` are included.
The table keeps Blue-only legitimate-work loss and genuine-attack containment
in separate scenarios. It has no confidence intervals and says nothing about
real-world networks.

To rerun the CPU-only experiment and make a readable table:

```bash
python calibrate.py --development-episodes 80
python run_experiments.py --train-episodes 250 --evaluation-episodes 100 --training-seeds 5 --calibration configs/blue_calibration.json --out outputs/seeded_episodes.csv
python summarize_results.py --input outputs/seeded_episodes.csv --calibration configs/blue_calibration.json --out outputs/results_summary.csv
```

To watch a single episode in the browser:

```bash
python export_replays.py --red scripted-provocation --quality low --seed 1234 --calibration configs/blue_calibration.json
python -m http.server 8000
```

Open `http://localhost:8000/viewer/`. The folder already includes a
calibrated scripted-provocation replay to try before running the exporter.
For a separately trained Red against each Blue, regenerate it with:

```bash
python export_replays.py --red learned-provocation --quality low --seed 1234 --train-episodes 250 --calibration configs/blue_calibration.json
```

The viewer plays **recorded Python outcomes** and has synchronized turns and
independent Blue selectors. Scripted Red follows the same action schedule for
all three policies. Learned Red may choose different actions after different
Blue responses, even with the same evaluation seed. Ground truth is visible
to the researcher, never to either agent. If a local server is unavailable,
open `viewer/index.html` directly and choose `viewer/replay.json` using
**OPEN REPLAY JSON**.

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
| `tests/test_sim.py` | Seven accounting, replay, summary, and repeatability checks |
| `summarize_results.py` | Descriptive nine-row CSV and Markdown table |
| `export_replays.py` | Researcher-facing replay export for three Blue policies |
| `viewer/` | Animated side-by-side episode player; no browser-side training |

## Professor meeting and full setup instructions

Start with `PROFESSOR_MEETING_GUIDE.md` for Windows/macOS/Linux terminal commands, a 5-minute presentation, methods rationale, and a November–December study schedule.
