# Section 7 Discussion package (synthetic simulator)

**Status:** finished experiment findings from Stages 4–5, packaged for paper drafting. These are **not** real-enterprise effectiveness estimates.

- Source revision at packaging: `21cced7ae2146cddbe26f1b45e5d937a85d8ce26`
- Stage 4 rows: 28500 (expected 28500)
- Illustration seeds (locked a priori): provocation 70123, genuine 70456

Supporting tables/figures in this folder:
- `section7_blue_policy_comparison.csv` / Table below
- `section7_containment_vs_work_loss.svg`
- `section7_evidence_quality.csv`
- `section7_scripted_vs_learned.csv`
- `stage6_reproducibility.md`

---

## 7.1 When Misleading Alerts Cause Defensive Disruption

### Exact findings supported by the data
- Under scripted provocation (no genuine attacks), Blue-only work loss per 100 attempts was **19.746** (Gather), **23.178** (Immediate), and **31.563** (Staged).
- Paired bootstrap mean difference (Immediate − Gather) on provocation blue-loss/100: **3.415** [95% CI 3.173, 3.650] (n=4500 matched seeds).
- Gather − Staged provocation blue-loss/100: **-11.765** [95% CI -12.134, -11.365].
- Quiet-work control produced **0.00** blue-loss/100 for all three Blues (containment undefined).
- Unnecessary interventions under provocation: Gather **17340**, Immediate **20937**, Staged **67542**.

### Tables / figures
- Table: `section7_blue_policy_comparison.csv` (provocation rows)
- Figure: `section7_containment_vs_work_loss.svg` (x-axis = provocation loss)

### Synthetic result vs broader implication
- **Observed (synthetic):** Follow-up-seeking Gather loses less legitimate work under matched misleading alerts than Immediate or Staged in this simulator.
- **Not claimed:** That Gather is safe to deploy in production SOC automation.

### Assumptions / limitations
- Scripted provoke schedules; imperfect synthetic telemetry; frozen pedagogical thresholds.
- Operational definition of unnecessary intervention is simulator-specific.

---

## 7.2 How Evidence Quality Affects Defensive Decisions

### Exact findings supported by the data
- Provocation / Gather / high: blue-loss/100 = **7.643**, success% = **92.357**.
- Provocation / Gather / medium: blue-loss/100 = **22.153**, success% = **77.847**.
- Provocation / Gather / low: blue-loss/100 = **29.442**, success% = **70.558**.
- Genuine / Gather / high: containment/100 = **88.8**, blue-loss/100 = **21.594**.
- Genuine / Gather / medium: containment/100 = **88.4**, blue-loss/100 = **21.509**.
- Genuine / Gather / low: containment/100 = **85.6**, blue-loss/100 = **20.886**.
- Thresholds were **not** re-tuned per quality (Stage 3 cross-quality freeze).

### Tables / figures
- `section7_evidence_quality.csv`

### Synthetic result vs broader implication
- **Observed:** Lower evidence quality increases provocation blue-loss for Gather (7.64 high → 29.44 low per 100) while containment for Gather remains in a narrower band (85.6–88.8 per 100 attack episodes).
- **Not claimed:** That real IDS/SOAR quality axes map linearly onto these σ settings.

### Assumptions / limitations
- Quality is a scalar Gaussian noise parameter, not a validated sensor model.

---

## 7.3 Tradeoffs Between Attack Containment and Legitimate Work

### Exact findings supported by the data
- Genuine-attack containment/100 episodes: Gather **87.6**, Immediate **86.333**, Staged **84.067**.
- Paired containment difference Gather − Staged: **3.533** [95% CI 2.311, 4.800].
- Immediate − Gather containment: **-1.267** [95% CI -2.244, -0.244].
- Under genuine attacks, Staged had the **lowest** blue-loss/100 (**18.468**) and highest success% (**80.822**), but worse containment.
- Observed eval containment gaps from best: gather 0.0, immediate 0.012667, staged 0.035333.
- Calibration distances from target 0.85 (development): immediate 0.025, gather 0.025, staged 0.0125 (policies are **not** claimed perfectly matched).
- Pareto front for (max containment, min provocation blue-loss): **gather**.

### Tables / figures
- `section7_blue_policy_comparison.csv`
- `section7_containment_vs_work_loss.svg`

### Synthetic result vs broader implication
- **Observed:** Security–availability tradeoff exists inside genuine-attack cells (Staged preserves more work there) while Gather dominates the joint containment + misleading-alert objective used for ranking.
- **Not claimed:** A universal production policy ranking.

### Assumptions / limitations
- Illustrative TOLERANCE decision rule is a proposed design assumption, not validated.
- Scripted Red only in Stage 4 matrix.

---

## 7.4 Scripted Versus Learned Attacker Behaviour

### Exact findings supported by the data
- Gather/provocation: learned_provocation − scripted_provoke_alice blue-loss/100 = **-2.111** [95% CI -4.273, 0.027] (learned clusters n=5, scripted seeds n=100).
- Gather/provocation: learned_provocation − scripted_provoke_bob blue-loss/100 = **-2.124** [95% CI -4.231, -0.089] (learned clusters n=5, scripted seeds n=100).
- Gather/provocation: learned_provocation − scripted_provoke_mixed_targets blue-loss/100 = **1.654** [95% CI -0.769, 3.872] (learned clusters n=5, scripted seeds n=100).
- Gather/provocation: learned_provocation − scripted_provoke_shared_service blue-loss/100 = **-1.920** [95% CI -4.117, 0.248] (learned clusters n=5, scripted seeds n=100).
- Gather/mixed: learned_mixed − scripted_mixed_classic blue-loss/100 = **12.759** [95% CI 10.360, 15.204].
- Outperformance count (immediate/provocation): beats 1/4 scripts, worse than 0, inconclusive 3.
- Outperformance count (immediate/mixed): beats 4/4 scripts, worse than 0, inconclusive 0.
- Outperformance count (gather/provocation): beats 0/4 scripts, worse than 1, inconclusive 3.
- Outperformance count (gather/mixed): beats 4/4 scripts, worse than 0, inconclusive 0.
- Outperformance count (staged/provocation): beats 0/4 scripts, worse than 3, inconclusive 1.
- Outperformance count (staged/mixed): beats 4/4 scripts, worse than 0, inconclusive 0.
- Gather / learned_mixed: compromise/100 attack eps = **44.2**, blue-loss/100 = **44.756**.
- Gather / scripted_genuine_shared_service: compromise/100 attack eps = **12.0**, blue-loss/100 = **21.009**.
- Gather / scripted_mixed_classic: compromise/100 attack eps = **24.0**, blue-loss/100 = **32.001**.

### Tables / figures
- `section7_scripted_vs_learned.csv`
- `red_comparison_summary.md` / `red_comparison_learned_vs_scripted.csv`

### Synthetic result vs broader implication
- **Observed:** Provocation-only Q-learning does **not** reliably beat fixed scripts on Blue disruption; mixed-objective learning increases Blue loss alongside higher compromise frequency.
- **Not claimed:** That RL attackers transfer to real networks or that scripts are optimal.

### Assumptions / limitations
- Tabular Q-learning, partial observations, fixed non-wait budgets, medium quality only in Stage 5.
- Learned uncertainty clustered by training seed (not treating eval episodes as independent replications).

---

## 7.5 Implications for Autonomous Cyber Defense

### Consistency across targets and task types (data)
- Provocation blue-loss/100 by target for **immediate**: alice=23.383, bob=23.343, shared_service=22.809.
- Provocation blue-loss/100 by target for **gather**: alice=19.843, bob=19.839, shared_service=19.556.
- Provocation blue-loss/100 by target for **staged**: alice=31.576, bob=32.173, shared_service=30.94.
- Provocation/Gather **local** tasks: blue-loss/100 = **13.469**, success% = **86.531**.
- Provocation/Gather **shared** tasks: blue-loss/100 = **26.179**, success% = **73.821**.

### Implications phrased carefully
- Findings are **directionally consistent across Alice/Bob/shared_service** for the Blue ranking under provocation (Gather lowest loss in each target slice).
- **SHARED** tasks absorb more Blue-caused loss than **LOCAL** tasks when defenses hit the shared service—an expected dependency effect in this model, not a field measurement.
- For autonomous cyber defense research, the synthetic evidence supports evaluating policies on **both** misleading-alert availability and genuine-attack containment, with matched workloads and explicit calibration gaps.
- Autonomous systems that act on uncertain alerts can create first-party disruption; follow-up/gathering strategies can reduce that cost **in this simulator** without being declared production-ready.

### What this does **not** imply
- No claim of real-world SOC validation, regulatory readiness, or attacker realism beyond the abstraction.
- No claim that Q-learning Red is a stronger adversary in general; Stage 5 shows mixed/negative results for provocation-only learning.

---

## Blue-policy comparison table (Stage 4 aggregates)

| case | blue | blue_loss/100 | containment/100 | success% | unnecessary |
|---|---|---:|---:|---:|---:|
| quiet_work | immediate | 0.0 | undefined | 100.0 | 0 |
| quiet_work | gather | 0.0 | undefined | 100.0 | 0 |
| quiet_work | staged | 0.0 | undefined | 100.0 | 0 |
| provocation | immediate | 23.178 | undefined | 76.822 | 20937 |
| provocation | gather | 19.746 | undefined | 80.254 | 17340 |
| provocation | staged | 31.563 | undefined | 68.437 | 67542 |
| genuine | immediate | 20.857 | 86.333 | 78.51 | 1932 |
| genuine | gather | 21.329 | 87.6 | 78.212 | 2829 |
| genuine | staged | 18.468 | 84.067 | 80.822 | 3636 |

## Sampling notes for intervals

- Stage 4 paired bootstrap: sampling unit = matched `(case, target, quality, seed)` episode; 2000 replicates; seed 20261202.
- Stage 5 learned comparisons: cluster by independent training seed; scripted baselines bootstrap over evaluation seeds; unpaired difference bootstrap.

