# Attacker-Induced Defensive Disruption

### Evaluating Uncertainty-Aware Response Strategies Against Attacker-Induced Defensive Disruption

**CPU-only Python simulation of autonomous cyber defense under imperfect alerts**

[![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Stdlib only](https://img.shields.io/badge/Dependencies-stdlib%20only-0B7285)](requirements.txt)
[![CPU only](https://img.shields.io/badge/Compute-CPU%20only-495057)](requirements.txt)
[![Tests](https://img.shields.io/badge/Tests-unittest-2B8A3E)](tests/)
[![Status](https://img.shields.io/badge/Status-synthetic%20simulator-C92A2A)](AGENTS.md)
[![Live demo](https://img.shields.io/badge/Live%20demo-Vercel-000000?logo=vercel&logoColor=white)](https://defender-disruption-demo-viewer.vercel.app/)

**[Live Interactive Demo →](https://defender-disruption-demo-viewer.vercel.app/)** · **[Read the Full Research Paper (PDF)](docs/research-paper.pdf)** · [Research methodology](docs/RESEARCH_METHODOLOGY.md) · [v2 experimental findings](outputs/blue_policy_v2/section7_discussion_package.md) · [Reproducibility / seeds](outputs/blue_policy_v2/stage6_reproducibility.md)

The linked PDF is a completed academic research manuscript. It is not a formally published or peer-reviewed paper.

> **Research status.** This repository implements a reproducible, corporate-inspired *simulation* for Section 6 of the manuscript *Evaluating Uncertainty-Aware Response Strategies Against Attacker-Induced Defensive Disruption*. It is **not** a live network product, malware toolkit, or validated enterprise SOC evaluation. Thresholds, telemetry noise, and workloads are synthetic. Reported numbers describe simulator behaviour under fixed seeds; they are **not** real-world effectiveness estimates. The public viewer plays **recorded Python outcomes** — it does not train agents or run live reinforcement learning in the browser.

Scientific invariants, seed bands, work-loss accounting, calibration gaps, and experiment artifacts are documented below and in [`docs/RESEARCH_METHODOLOGY.md`](docs/RESEARCH_METHODOLOGY.md), [`outputs/blue_policy_v2/stage6_reproducibility.md`](outputs/blue_policy_v2/stage6_reproducibility.md), and [`outputs/blue_policy_v2/section7_discussion_package.md`](outputs/blue_policy_v2/section7_discussion_package.md).

![Researcher replay viewer with dual Blue-policy comparison panes](assets/screenshots/dashboard.png)

---

## Research overview and motivation

Autonomous defenders that act on uncertain alerts can harm legitimate work even when no compromise occurs. An adversary may therefore try to *provoke* noisy alerts — **provocation creates imperfect evidence but no direct compromise** — hoping that Blue’s response itself disrupts operations. Separately, **genuine simulated attacks** attempt foothold progress and can cause Red-only work loss when compromise succeeds.

This prototype studies that tradeoff in a tiny corporate abstraction:

| Entity | Role in the simulator |
|---|---|
| Alice & Bob | Legitimate employees; each turn attempts work with probability `0.8` ([`simcore.py`](simcore.py)) |
| Shared service | Common dependency for `SHARED` tasks |
| Red | Only RL agent (tabular Q-learning) **or** fixed scripted schedules ([`agents.py`](agents.py)) |
| Blue | Fixed autonomous policies that select `monitor` / `gather` / `restrict` / `block` from imperfect `Evidence` only ([`policies.py`](policies.py)) |

Information access is intentional and asymmetric:

- **Blue** sees `Evidence` (alert kind, severity, corroboration, optional delayed follow-up). It never sees true activity kind or Red’s attack-progress state.
- **Red** sees `RedObservation` (phase bin, last action/target, visible access status, own attack progress). It never sees Blue’s private risk score, hidden attack labels, or green work-loss metrics.
- **Researchers** see full trajectories, cause-partitioned work outcomes, and evaluation fields such as `weighted_blue_loss`.

Work failures are partitioned — never collapsed into a single “lost request” label:

| Metric | Meaning |
|---|---|
| `blue_lost_work` | Failed solely because an active Blue restriction applied |
| `red_lost_work` | Failed solely because a genuine compromise affected required resources |
| `overlap_work` | Both Blue restriction and Red compromise could apply (recorded separately; not double-counted) |

`containment_given_attack` is defined **only** when genuine attack attempts occurred. It is **undefined** in provocation-only and quiet/no-Red episodes.

---

## Interactive demo

**[Open the live demo](https://defender-disruption-demo-viewer.vercel.app/)** — public Vercel deployment of [`viewer/`](viewer/).

The browser viewer is an animated researcher replay of **exported Python episode logs**. It **does not train agents in the browser** and **does not run live reinforcement learning**. Two synchronized panes let you compare **any two of the three fixed Blue policies** (Immediate, Gather, Staged) on the same recorded seed; each pane keeps an independent policy dropdown.

[![Interactive simulation walkthrough](assets/gifs/demo.gif)](https://defender-disruption-demo-viewer.vercel.app/)

### Built-in research scenarios

Locked Stage 6 illustration seeds (chosen **before** inspecting outcomes; catalog [`viewer/replays/manifest.json`](viewer/replays/manifest.json), seeds [`stage6_illustration_seeds.json`](outputs/blue_policy_v2/stage6_illustration_seeds.json)). Each option is one **illustrative recorded episode**, not an aggregate experimental result:

| Scenario | Seed | Target | Quality | Built-in replay |
|---|---:|---|---|---|
| Misleading-alert provocation (default; no genuine compromise schedule) | `70123` | `shared_service` | `medium` | [`viewer/replays/replay_provocation_seed70123.json`](viewer/replays/replay_provocation_seed70123.json) |
| Genuine simulated attack | `70456` | `shared_service` | `medium` | [`viewer/replays/replay_genuine_seed70456.json`](viewer/replays/replay_genuine_seed70456.json) |

Viewer behaviour:

- Same scripted Red schedule and matched initial evidence across the compared Blue panes
- Independent A / B dropdowns over all three Blue policies
- Red’s actual action/target shown separately from imperfect evidence Blue sees
- Quiet turns labelled **No new alert**; follow-ups shown separately from new alerts
- Carry-over restrictions, LOCAL/SHARED task labels, dependencies, and Blue / Red / overlap failure causes

### Local viewer and manual JSON upload

```bash
cd viewer
python3 -m http.server 8000
```

Open [http://localhost:8000/](http://localhost:8000/) (serve `viewer/` as the web root so relative `replays/` paths resolve). From the repository root you can instead run `python3 -m http.server 8000` and open [http://localhost:8000/viewer/](http://localhost:8000/viewer/).

Use **OPEN REPLAY JSON** to load another export locally in the browser (parsed on-device only; not uploaded to an external service). Matching Stage 6 sources also remain under [`outputs/blue_policy_v2/`](outputs/blue_policy_v2/).

---

## Research objectives

1. Implement a deterministic, seed-controlled corporate cyber-response abstraction with partitioned information and cause-labelled work loss.
2. Compare three **fixed** autonomous Blue response strategies under matched workloads and matched Red schedules.
3. Calibrate Blue thresholds on **development** seeds only, freeze them, then evaluate on disjoint seeds.
4. Separate **provocation-only** disruption from **genuine-attack** containment (containment undefined when no attack attempts occur).
5. Train tabular Q-learning Red independently against each frozen Blue policy; compare learned behaviour with scripted baselines under disjoint evaluation seeds.
6. Export researcher-facing animated replays that display recorded simulation data rather than live RL in the browser.

---

## System architecture

![System architecture of the defensive-disruption simulation](assets/diagrams/system-architecture.svg)

Figure: information-partitioned architecture from [`simcore.py`](simcore.py), [`agents.py`](agents.py), [`policies.py`](policies.py), [`experiment.py`](experiment.py), and [`export_replays.py`](export_replays.py). Solid arrows are agent-visible channels (`RedObservation` / visible access feedback; imperfect `Evidence`; actions and `BlueDecision`). The dashed lower band is **researcher-only** ground-truth logging, private work-loss metrics (`weighted_blue_loss`, cause partitions), experiment outputs, replay export, and browser visualization — never returned as agent observations during an episode.

Core modules:

| Module | Responsibility |
|---|---|
| [`simcore.py`](simcore.py) | Environment, evidence generation, LOCAL/SHARED work, metrics, trajectories |
| [`policies.py`](policies.py) | Fixed Blue policies (`ImmediateBlue`, `GatherBlue`, `StagedBlue`) |
| [`agents.py`](agents.py) | Scripted Red baselines and `QLearningRed` |
| [`experiment.py`](experiment.py) | Episode loop, Red training, evaluation helpers |
| [`blue_policy_protocol.py`](blue_policy_protocol.py) / [`run_blue_policy_v2.py`](run_blue_policy_v2.py) | Fair matched Blue-policy evaluation matrix |
| [`red_comparison_protocol.py`](red_comparison_protocol.py) / [`run_red_comparison_v2.py`](run_red_comparison_v2.py) | Scripted-versus-learned Red comparison |
| [`export_stage6_replays.py`](export_stage6_replays.py) | Locked-seed researcher replay export |
| [`viewer/`](viewer/) | Animated side-by-side player for recorded JSON |
| [`tests/`](tests/) | Accounting, fairness, seed-disjointness, and protocol checks |

---

## Tabular Q-learning Red agent

Red is the **only** reinforcement-learning agent in this project. Implementation: [`QLearningRed`](agents.py) — model-free tabular Q-learning with ε-greedy exploration during training and deterministic greedy tie-breaking after `freeze()`.

Default hyperparameters in code: `alpha=0.16`, `gamma=0.93`, `epsilon=0.30` (decayed during training in [`experiment.train_red`](experiment.py)).

Action modes:

| Mode | Allowed actions | Intent |
|---|---|---|
| Mixed (`learned`) | `wait`, `probe`, `provoke`, `attack` × targets | Conventional + disruption-capable attacker |
| Provocation-only (`learned-provocation`) | `wait`, `probe`, `provoke` only | No genuine attack capability; containment is undefined |

Training constraints (scientific):

- State keys use `RedObservation` fields only — no hidden Blue/work-loss features.
- Disruption reward is a **visible access-status proxy**, not researcher-only `weighted_blue_loss`.
- Red is trained **independently against each frozen Blue policy**.
- Training episode seeds use the floor `10_000_000 + training_seed * 100_000 + j` and must remain disjoint from development/evaluation bands.
- Partial observability / state aliasing is expected; **convergence to a POMDP-optimal policy is not claimed**.

Scripted baselines (`ScriptedRed`, `TargetedScriptedRed`, fixed schedules) remain the transparent comparison points for provocation and genuine-attack cases.

---

## Autonomous Blue defense strategies

Blue policies are **fixed decision rules**, not trained RL agents. They act autonomously each turn from `Evidence` alone ([`policies.py`](policies.py)):

| Policy | Behaviour summary |
|---|---|
| **Immediate** (`ImmediateBlue`) | On a **new alert**, block if `risk_score ≥ threshold`; otherwise monitor. Quiet / follow-up-only turns → monitor. |
| **Gather** (`GatherBlue`) | Low/high risk bands: monitor, request follow-up (`gather`), or block; delayed follow-up score can trigger block. |
| **Staged** (`StagedBlue`) | On new alerts: temporary `restrict` in a mid band; `block` when high risk coincides with sufficient alert repetition. |

Calibration freezes thresholds on development seeds (target containment ≈ 0.85 at medium quality), then reuses the same parameters across evidence qualities. Remaining containment gaps are recorded explicitly — policies are **not** guaranteed to be perfectly matched. See [`outputs/blue_policy_v2/calibration.json`](outputs/blue_policy_v2/calibration.json).

---

## Experimental methodology

### Scenario families

| Case | Red behaviour | Containment |
|---|---|---|
| `quiet_work` / no-Red | No attacker activity | Undefined |
| `provocation` | Misleading alerts only; **no direct compromise** from provoke | Undefined |
| `genuine` | Simulated attack attempts that can produce compromise | Defined when attack attempts > 0 |

### Seed separation

| Band | Purpose | Where used |
|---|---|---|
| Development `30000–30079` (v2) | Blue threshold selection only | [`calibrate_blue_policy_v2.py`](calibrate_blue_policy_v2.py) |
| Evaluation `70000+` (Stage 4) | Held-out Blue-policy matrix | [`run_blue_policy_v2.py`](run_blue_policy_v2.py) |
| Evaluation `80000+` (Stage 5) | Scripted vs learned Red comparison | [`red_comparison_protocol.py`](red_comparison_protocol.py) |
| Training `≥ 10_000_000` | Per-episode Red training seeds | [`experiment.train_red`](experiment.py) |

Legacy pilot calibration in [`calibrate.py`](calibrate.py) used development `20000+` and evaluation `50000+` with [`configs/blue_calibration.json`](configs/blue_calibration.json). Do not mix legacy pilot rows with v2 evaluation without documenting the protocol change.

### Fairness rules (Blue-policy v2)

For matched comparisons, episodes share:

1. Identical `TargetedScriptedRed` schedule per case / target / seed  
2. Identical exogenous work attempts and LOCAL/SHARED task types  
3. Identical new-alert severity / corroboration noise  
4. Blue may then diverge on restrictions and follow-up-driven evidence  

Documented in [`outputs/blue_policy_v2/experiment_config.json`](outputs/blue_policy_v2/experiment_config.json).

### Evidence quality

Synthetic Gaussian noise levels `low` / `medium` / `high` (`_SIGMA` in [`simcore.py`](simcore.py)). Thresholds are **not** re-tuned per quality after freeze.

---

## Preliminary experimental results

**Scope.** Numbers and figures below are **synthetic simulator findings** from the Blue-policy v2 pipeline (Stages 4–5). They are not enterprise SOC measurements. Paired-bootstrap / clustered intervals describe uncertainty under the simulator’s resampling design — not transportability to real networks. Full write-up: [`outputs/blue_policy_v2/section7_discussion_package.md`](outputs/blue_policy_v2/section7_discussion_package.md). Presentation SVGs in [`assets/figures/`](assets/figures/) are derived from frozen v2 CSVs via [`package_research_figures.py`](package_research_figures.py) (stdlib; no experiment rerun).

### Stage 4 — Blue policies under scripted Red (28 500 episode rows)

Calibration gaps on development seeds (distance from target containment 0.85): immediate `0.025`, gather `0.025`, staged `0.0125` ([`results_summary.md`](outputs/blue_policy_v2/results_summary.md)). Episode rows are not independent experimental units for uncertainty: paired bootstrap uses matched `(case, target, quality, seed)` episodes (`n_pairs=4500` within provocation or genuine; 2000 replicates; seed `20261202`; [`analysis_metadata.json`](outputs/blue_policy_v2/analysis_metadata.json)).

| Case | Blue | Blue-only loss / 100 attempts | Containment / 100 attack eps | Success % |
|---|---|---:|---:|---:|
| quiet_work | immediate / gather / staged | 0.00 | undefined | 100.00 |
| provocation | gather | **19.75** | undefined | 80.25 |
| provocation | immediate | 23.18 | undefined | 76.82 |
| provocation | staged | 31.56 | undefined | 68.44 |
| genuine | gather | 21.33 | **87.60** | 78.21 |
| genuine | immediate | 20.86 | 86.33 | 78.51 |
| genuine | staged | 18.47 | 84.07 | 80.82 |

![Provocation blue-only work loss across Blue policies](assets/figures/fig_provocation_blue_loss.svg)

*Interpretation.* Under scripted provocation, Gather shows the lowest Blue-only work loss per 100 attempts in this matrix (19.75 vs Immediate 23.18 and Staged 31.56; `n=4500` episodes/policy). Paired Immediate−Gather difference **3.415** \[95% CI 3.173, 3.650\]. Containment is **undefined** here (zero attack attempts) — not plotted as zero. Absolute bars have no invented level CIs.

![Genuine containment versus provocation work-loss trade-off](assets/figures/fig_containment_vs_provocation_loss.svg)

*Interpretation.* Gather sits at the observed Stage 4 corner of higher genuine containment (87.6 / 100 attack eps) with lower provocation Blue-only loss (19.7 / 100 attempts). Staged preserves more work under genuine attacks (blue-loss/100 = 18.47) but has lower containment (84.07) and much higher provocation loss. This is an **illustrative** trade-off in the synthetic matrix — **not** a claim that Gather is universally superior. Companion: [`fig_genuine_containment.svg`](assets/figures/fig_genuine_containment.svg); original analysis SVG: [`section7_containment_vs_work_loss.svg`](outputs/blue_policy_v2/section7_containment_vs_work_loss.svg).

Selected paired-bootstrap contrasts (simulator; 2000 replicates; seed `20261202`):

- Provocation blue-loss/100, Immediate − Gather: **3.415** \[95% CI 3.173, 3.650\]
- Genuine containment/100, Gather − Staged: **3.533** \[95% CI 2.311, 4.800\]

Illustrative ranking rule (TOLERANCE = 0.05 design assumption, not validated): among policies near best observed genuine containment, prefer lowest provocation blue-only loss → **gather** in this run.

### Stage 5 — Scripted versus learned Red (exploratory)

![Gather learned-minus-scripted blue-loss differences with clustered bootstrap CIs](assets/figures/fig_scripted_vs_learned_gather.svg)

*Interpretation.* For Gather, provocation-only Q-learning does **not** reliably beat all fixed provocation scripts on Blue disruption (several intervals cross zero or are mixed). Mixed-objective learning increases Blue-only loss relative to the scripted genuine/mixed baselines shown (intervals above zero). Uncertainty is clustered by independent training seed (`n_learned_clusters=5`) with scripted evaluation-seed bootstraps (`n_scripted_seeds=100`). **Do not** read this as “learned Red consistently outperforms fixed scripts.” Details: [`red_comparison_summary.md`](outputs/blue_policy_v2/red_comparison_summary.md), [`section7_scripted_vs_learned.csv`](outputs/blue_policy_v2/section7_scripted_vs_learned.csv).

### Legacy descriptive pilot

An earlier nine-row table remains in [`outputs/results_summary.md`](outputs/results_summary.md) / [`outputs/seeded_episodes.csv`](outputs/seeded_episodes.csv). It has **no** confidence intervals and uses the legacy calibration path. Prefer `outputs/blue_policy_v2/` for the fair Blue-policy and scripted-vs-learned analyses.

---

## Getting started

Requires Python 3. No third-party packages, GPU, or network APIs ([`requirements.txt`](requirements.txt)).

```bash
python3 --version
python3 -m unittest discover -s tests -v
```

### Single-episode terminal demo

```bash
python3 demo.py --blue staged --red scripted --quality medium --seed 1234
python3 demo.py --blue gather --red scripted-provocation --quality low --seed 1234
python3 demo.py --blue gather --red learned-provocation --quality low --train-episodes 250 --seed 1234
```

Printed traces are for the **researcher**. They are not Red’s observation channel.

### Blue-policy v2 evaluation (already packaged under `outputs/blue_policy_v2/`)

```bash
python3 calibrate_blue_policy_v2.py --development-episodes 80 --out-dir outputs/blue_policy_v2
python3 run_blue_policy_v2.py --evaluation-episodes 500 --out-dir outputs/blue_policy_v2
python3 analyze_blue_policy_v2.py --expected-rows 28500 --out-dir outputs/blue_policy_v2
```

### Scripted vs learned Red (Stage 5)

```bash
python3 run_red_comparison_v2.py --train-episodes 250 --training-seeds 5 \
  --evaluation-episodes 100 --out-dir outputs/blue_policy_v2
python3 analyze_red_comparison_v2.py --out-dir outputs/blue_policy_v2
```

### Stage 6 replays and Section 7 package

```bash
python3 export_stage6_replays.py --out-dir outputs/blue_policy_v2
python3 package_section7_findings.py --out-dir outputs/blue_policy_v2
python3 -m http.server 8000
```

### Legacy pilot (do not overwrite v2 artifacts)

```bash
python3 calibrate.py --development-episodes 80
python3 run_experiments.py --train-episodes 250 --evaluation-episodes 100 \
  --training-seeds 5 --calibration configs/blue_calibration.json \
  --out outputs/seeded_episodes.csv
python3 summarize_results.py --input outputs/seeded_episodes.csv \
  --calibration configs/blue_calibration.json --out outputs/results_summary.csv
```

Presentation notes for meetings: [`PROFESSOR_MEETING_GUIDE.md`](PROFESSOR_MEETING_GUIDE.md).

---

## Repository structure

```text
.
├── simcore.py / agents.py / policies.py / experiment.py
├── demo.py / calibrate.py / run_experiments.py / summarize_results.py / export_replays.py
├── calibrate_blue_policy_v2.py / run_blue_policy_v2.py / analyze_blue_policy_v2.py
├── run_red_comparison_v2.py / analyze_red_comparison_v2.py
├── export_stage6_replays.py / package_section7_findings.py
├── blue_policy_protocol.py / red_comparison_protocol.py
├── configs/blue_calibration.json          # legacy pilot calibration
├── tests/                                 # unittest suite
├── viewer/                                # recorded-episode replay UI (Vercel web root)
│   └── replays/                           # built-in Stage 6 illustration JSON + manifest
├── assets/
│   ├── diagrams/system-architecture.svg
│   ├── figures/                           # presentation SVGs from frozen v2 CSVs
│   ├── screenshots/                       # README stills
│   └── gifs/demo.gif                      # README animation (demo.mov gitignored)
├── package_research_figures.py            # optional stdlib figure packager
├── outputs/
│   ├── results_summary.md                 # legacy descriptive pilot
│   └── blue_policy_v2/                    # Stages 3–6 artifacts (preferred)
├── docs/RESEARCH_METHODOLOGY.md           # preserved original README notes
├── PROFESSOR_MEETING_GUIDE.md
├── IMPORT_SOURCE.md
└── AGENTS.md                              # scientific invariants for contributors
```

---

## Research limitations

- Synthetic environment: unvalidated telemetry noise, pedagogical threshold grids, and a controllable 50/50 LOCAL/SHARED mix by default.
- No real packet generation, accounts, malware, exploitation, cloud APIs, or production telemetry.
- Blue policies are fixed rules; they are **not** learned defenders.
- Calibration does not guarantee matched containment; report gaps before interpreting availability wins.
- Follow-up evidence shares latent structure with the initial alert — a modelling assumption for sensitivity analysis.
- Per-turn cause decomposition is not full counterfactual causal inference over diverging trajectories.
- Q-learning uses partial observations; convergence and optimality are not claimed.
- Stage 4 Blue ranking uses scripted Red; Stage 5 learned comparisons are exploratory (few training seeds; clustered uncertainty).
- Bootstrap CIs are simulator-resampling intervals, not evidence of real-world statistical significance or external validity.
- Do not describe these outputs as enterprise security effectiveness results.

---

## Research contributions

1. **Information-partitioned simulator** for attacker-induced defensive disruption with explicit Blue-only / Red-only / overlap work accounting.
2. **Three fixed autonomous Blue strategies** evaluated under matched seeds, workloads, and new-alert evidence.
3. **Disjoint development / training / evaluation seed protocol** with frozen calibration artifacts.
4. **Tabular Q-learning Red** trained independently per Blue policy, with provocation-only and mixed action modes, without oracle access to Blue work-loss.
5. **CPU-only reproducible pipeline** from unit tests → calibration → evaluation CSVs → paired/clustered analysis → locked-seed animated replays.
6. **Discussion package** separating observed synthetic findings from broader implications ([`section7_discussion_package.md`](outputs/blue_policy_v2/section7_discussion_package.md)).

---

## References

1. Project manuscript (in preparation): *Evaluating Uncertainty-Aware Response Strategies Against Attacker-Induced Defensive Disruption* — this repository implements the Section 6 methods prototype. No published DOI/URL is claimed here.
2. Preserved methodology notes: [`docs/RESEARCH_METHODOLOGY.md`](docs/RESEARCH_METHODOLOGY.md).
3. Scientific invariants for contributors: [`AGENTS.md`](AGENTS.md).
4. Reproducibility and seed documentation: [`outputs/blue_policy_v2/stage6_reproducibility.md`](outputs/blue_policy_v2/stage6_reproducibility.md).
5. Synthetic findings package for discussion drafting: [`outputs/blue_policy_v2/section7_discussion_package.md`](outputs/blue_policy_v2/section7_discussion_package.md).
6. Provenance / integration notes: [`IMPORT_SOURCE.md`](IMPORT_SOURCE.md) (links to related GitHub repositories used as import sources; not a claim of peer-reviewed publication).
7. Public recorded-episode viewer: [https://defender-disruption-demo-viewer.vercel.app/](https://defender-disruption-demo-viewer.vercel.app/) (illustrative replays only; not live RL).

---

**Contributors noted in project records:** Shaeshan Kunalan; Rafael Nawaz ([`IMPORT_SOURCE.md`](IMPORT_SOURCE.md)).
