# Complete Section 6 and Cursor guide — McMaster AI security project

**Version date:** November 5, 2026. **Meeting:** November 6, 2026. **Target deadline:** by the end of December 2026.

This package contains (i) a completed proposed methodology in `section6_methodology.tex`, (ii) a compiled paper with Section 6, (iii) a runnable Python **methods-prototype**, and (iv) all Cursor prompts in `cursor_prompts.md`. **No final experimental findings have been established.**

## 1. What you should tell your professor first (45 seconds)

> We want to measure an underexplored failure mode of autonomous cyber defense: an attacker may deliberately cause security evidence that provokes the defender into restricting innocent users or a healthy service. We are testing whether three independently acting, fixed Blue strategies—immediate blocking, collecting extra evidence, and temporary reversible restriction—differ in containment and defender-caused availability loss. The Red agent learns through tabular Q-learning based only on outcomes it could plausibly observe. Because we have student laptops and a December deadline, we abstract the enterprise into two employees, one shared service, noisy telemetry, and 25-turn episodes. For tomorrow, we have a functional methods demonstration; our formal calibration, repeated training, and held-out evaluation still have to be completed.

## 2. Exact conceptual design

| Part | Prototype | Rationale |
|---|---|---|
| Green users | `alice`, `bob`, independent request probability 0.8 each turn | Employee dependence on shared service; simple availability counter |
| Service | `shared_service` used by both users | A block can affect multiple legitimate users |
| Episode | 25 turns | Sequences of provocation, investigation, response, expiry, and adaptation |
| Red actions | `wait`; `probe`, `provoke`, `attack` on each of 3 targets | Small, finite action space for tabular RL |
| Red observations | Previous action and target, visible access state, own attack progress, time bin | No privileged visibility into security operations |
| Blue observations | Severity, corroboration, attributed target, recent repetition, optional delayed follow-up | Simulated noisy sensor data; no true attack label |
| Blue strategies | Immediate, Gather, Staged | Policies differ by response speed and reversibility, not RL training |
| Restriction | 2 turns; 50% chance of denying otherwise-successful green request; attack progression reduced | Low-impact reversible alternative; values are *assumptions* |
| Block | 3 turns; denies target-dependent green work; interrupts the modeled attack | More disruptive but more decisive control |
| Direct compromise | 2 successful genuine attack-progress steps; compromise causes work failures | Separate direct attacker harm |
| Evidence noise | High 0.12; medium 0.22; low 0.33 standard deviation plus correlated bias | Controlled uncertainty rather than perfect labels |
| Criticality | Ordinary worker weight 1, critical worker weight 3 | Test how costly access denial is without asserting dollar amounts |

**Important qualification:** The prototype's `criticality` flag currently changes the *evaluation loss weight*, not the Blue action policy. It supports a cost-impact sensitivity analysis, **not** a claim that Blue adapts to business importance. Red's reward is a visible disruption proxy, not the private employee work-loss count.

### Q-learning in 30 seconds

The Q-table estimates which Red action is valuable after an attacker-visible state. After action `a` receives `r` and produces the next visible state, update:

`Q(s,a) <- Q(s,a) + alpha * [r + gamma * max_a' Q(s',a') - Q(s,a)]`

- `alpha = 0.16`: how much the new experience changes the existing estimate.
- `gamma = 0.93`: how much future consequences matter.
- `epsilon = 0.30` initially, decaying during training: sometimes explore rather than taking the current best-valued action.
- When `Q(s,a)=0`, `max Q(s',a')=0`, `r=2`, the updated value is `0.32`.
- Red has 10 discrete actions (`wait` plus 3 actions for 3 targets), so no deep neural network/GPU is necessary.
- A Q-table cannot be presumed optimal in a partially observed environment. We check learning curves instead.

### Blue logic in 30 seconds

- **Immediate:** for risk above threshold, block associated resource; otherwise monitor.
- **Gather:** monitor low risk, request delayed and imperfect follow-up on ambiguous scores, block for sufficiently strong evidence.
- **Staged:** monitor low risk; impose a short, partially disruptive restriction for moderate risk; escalate to a block following high/repeated indicators.

All Blue decisions are computed from `Evidence`. Blue does not know true attack activity. The same block and restriction effects apply across policies.

### Why not the complete CybORG system or corporate virtual machines?

The research isolates evidence uncertainty, attack adaptation, and availability penalties. Realistic identity providers, deployed servers, malware, packet simulation, and enterprise topology create implementation burden and confounders that are not required by the principal research question. CAGE Challenge 4 is **conceptual precedent**, not a claim that this tiny simulator matches CAGE fidelity or actual enterprise accuracy.

## 3. Step-by-step: run the project in Cursor on your laptop

### Step A: unzip and open

1. Download `defender_disruption_demo.zip` and extract it into a writable folder, e.g. `Documents/defender_disruption_demo`.
2. Install Python 3.11+ from the official Python distribution if it is missing. Confirm `python --version` on Windows, or `python3 --version` on macOS/Linux.
3. Install/open Cursor, then select **File -> Open Folder** and choose the extracted project folder.
4. In Cursor's Explorer, open `AGENTS.md`, `README.md`, `simcore.py`, `agents.py`, `policies.py`, and `section6_methodology.tex`.
5. Open **Terminal -> New Terminal**. You do not need any cloud accounts, live network, packages or virtual machines to run the demo.

### Step B: terminal commands (macOS/Linux)

```bash
cd ~/Documents/defender_disruption_demo
python3 --version
python3 -m unittest discover -s tests -v
python3 demo.py --blue immediate --red scripted --seed 1234
python3 demo.py --blue staged --red scripted --seed 1234
python3 demo.py --blue gather --red learned --quality low --train-episodes 250 --seed 1234
```

### Step B: terminal commands (Windows PowerShell)

```powershell
cd "$HOME\Documents\defender_disruption_demo"
py -3 --version
py -3 -m unittest discover -s tests -v
py -3 demo.py --blue immediate --red scripted --seed 1234
py -3 demo.py --blue staged --red scripted --seed 1234
py -3 demo.py --blue gather --red learned --quality low --train-episodes 250 --seed 1234
py -3 demo.py --blue gather --red learned-provocation --quality low --train-episodes 250 --seed 1234
```

If `py -3` is unavailable, use `python`. On macOS/Linux if you extracted elsewhere, change the directory path accordingly.

You should see seven tests pass in this code snapshot, a 25-line researcher/debug trace, and a simulation-only summary. **These are functionality checks, not statistical research findings.**

### Step C: pilot-only calibration and experiment runner

Run from the project directory:

```bash
python3 calibrate.py --development-episodes 80
python3 run_experiments.py --train-episodes 200 --evaluation-episodes 50 --training-seeds 2 --calibration configs/blue_calibration.json --out outputs/pilot_episodes.csv
```

On Windows substitute `py -3` for `python3`.

The calibration step selects threshold candidates solely on *development* episodes with a scripted attack. Training and evaluation use disjoint seed spaces. A warning about mismatched containment is expected if the candidate grids cannot achieve the same security level. **Do not use pilot CSV rows as a completed Results section.**

### Step D: inspect the right code at your meeting

1. `simcore.py`: point out `Environment._generate_evidence()` (noisy alerts), `step()` (Red action -> evidence -> Blue decision -> consequences), and `EpisodeMetrics.summary()` (private researcher metrics).
2. `agents.py`: point out `QLearningRed.act()` (epsilon-greedy choice) and `.update()` (the mathematical Q-learning update).
3. `policies.py`: show `ImmediateBlue`, `GatherBlue`, and `StagedBlue`; explain no Blue RL is required for autonomy.
4. `demo.py`: rerun a clear 25-turn example in front of the professor.
5. `section6_methodology.tex`: show the written research protocol and identify which parameters are pilot assumptions.

The complete trace printed by the demo is a **researcher/debug view**. Never claim Red receives the entire trace or the hidden ground truth.

## 4. All Cursor prompts

Every complete copy/paste prompt is in `cursor_prompts.md`. Follow them **in order**:

| Prompt | When to use | What the professor should see |
|---|---|---|
| 0: Read-only project audit | First, before editing | Explain hidden state, observations, Q-learning, Blue strategies, limitations |
| 1: Create from scratch | Only if not using supplied project | Small Python project and proof tests |
| 2: Observation and evidence audit | Before expanding simulation | No private-state leakage and overlapping telemetry |
| 3: Blue strategies | After basic environment | Three independently acting policy classes |
| 4: Q-learning | After observation tests | Working Q-value updates, exploration, freeze |
| 5: Attribution and metrics | After action effects | Disjoint Blue/Red/overlap work-loss accounting |
| 6: Policy calibration | Before formal RL training | Frozen thresholds and documented containment gap |
| 7: Experimental matrix | Once tests pass | Per-episode CSV with train/eval seed separation |
| 8: End-to-end audit | Before professor demo/formal runs | 25-turn trace, passed invariants, transparent limitations |
| 9: Paper audit and oral explanation | Before writing Section 7 | Check methods sentences against actual code |
| 10: Results and Discussion | **Only after final experiment** | Plots, uncertainty intervals, grounded conclusions |

**Do not paste all prompts at once.** In Cursor choose Plan or Ask first to inspect the architecture; choose Agent for one well-scoped file change or test improvement. Re-run `python -m unittest discover -s tests -v` after each significant change.

## 5. Exact placement of Section 6 in the paper

The prepared text is `section6_methodology.tex`. Paste it immediately after the last paragraph of Section 5 (and before `\bibliographystyle{plainnat}`). The supplied full `.tex` file `Security_AI_Research_Project_with_Section6.tex` already has it inserted. The combined PDF is a presentation draft with Section 6 added; it does **not** imply that formal experiments have been completed.

Ensure you also include the new reference `watkins1992qlearning` in `references.bib`. The provided `references.bib` also updates Zhang et al. to the 2026 published journal record.

After the full experiment, add a *separate* **Section 7 Results**, followed by **Section 8 Discussion and Limitations** and **Section 9 Conclusion**. If your professor explicitly requires "Experiments and Results" inside Section 6 instead, add a subsection **only after real evaluation** and rename the main section consistently. Never insert placeholder outcomes as empirical findings.

### Why each subsection is organized this way

- **6.1 Attacker Adaptation**: answers how Red acts, what it sees, why/how it learns, how Blue acts independently, and how training/testing are separated.
- **6.2 Defensive Disruption and Attack Containment**: answers what Blue's interventions actually do, how legit work fails, how harm is attributed, what metrics are counted, and how policies are compared fairly.
- **6.3 Effect of Uncertain Evidence**: answers why alerts are ambiguous, how evidence noise is varied, how additional evidence remains imperfect, and how reproducibility and sensitivities are controlled.

## 6. Research protocol for the remaining project

### Scenarios and denominators

- **No-Red control:** all action selections are wait, so every failure from a Blue restriction is due to response rather than genuine attack. Used to validate incidental false responses.
- **Provocation-only:** may provoke Blue to block legitimate workers without directly compromising a resource.
- **Learned provocation-only:** Q-learning Red is limited to wait, probe, and provoke; compare it with the scripted provocation baseline to test adaptation without genuine attacks.
- **Guaranteed genuine-attack challenge:** scripted attacks are attempted; use this for baseline attack containment and calibration.
- **Mixed adaptive challenge:** trained Red chooses freely between waiting, probing, provoking and genuine attack, then observes consequences for later choices.

A no-Red or provocation-only episode has **undefined attack-containment rate**, not 100% containment. The compromise/no-compromise indicator applies only to episodes with at least one genuine attack attempt.

### Metrics

`attempted_work = successful_work + blue_only_loss + red_only_loss + overlap_loss`

Blue-only lost work is the number of employee requests denied by an active Blue restriction *that would otherwise succeed with the realized attack state held fixed*. Red-only and overlapping effects are logged separately. The paper must not present this as a proven long-horizon causal intervention decomposition; it is a per-turn model attribution.

For each genuine attack, report whether compromise occurred and the time to the first relevant restrictive response. Report nonresponses; avoid calculating a deceptively small delay only among fast responses. For evaluation, record both attack containment and defender-caused availability loss, not only a weighted sum.

### Fairness and non-obviousness

- Calibrate Blue thresholds on scripted development scenarios **before** evaluating adaptive Red.
- Keep the same environment rules, work arrivals, harm definitions, reward regimes and held-out scenario seeds across comparable conditions.
- If baseline attack containment cannot be matched, display the security/availability **trade-off curve** rather than declaring one policy superior.
- Vary noise and shared sensor bias, false attribution probability, attack progression speed, restriction duration, and relative availability costs as sensitivity studies.
- Hold the Q-learning reward coefficients fixed before the final run; an ablation with disruption reward disabled helps test whether disruption-seeking changes behavior.
- Train independently against each Blue strategy. Compare means and variation across **independent training seeds**, not just thousands of correlated episodes from one trained Red.
- Pilot and formal-study samples must not be mixed as if they were confirmatory results.

### Proposed formal training/evaluation budget

Start with 1,000 training episodes for each independently trained Red configuration, ~10 independent training seeds, and 200 held-out evaluation episodes per trained agent per scenario. There are three Blue policies and three evidence qualities; operational cost weights can be recomputed on the same trajectories when they change only reporting. Reduce or increase these **predeclared** counts after measuring convergence and execution time on both laptops. The runnable pilot uses much smaller counts.

### Remaining timetable

| Dates (2026) | Work | Deliverable |
|---|---|---|
| November 5–6 | Explain paper Section 6; run demo; get supervisor feedback | Methodology draft + runnable proof-of-concept |
| November 7–15 | Verify simulation assumptions, information barriers, and action effects | Unit tests and frozen threat-model definitions |
| November 16–25 | Q-state/reward sensitivity, scripted baseline and learning curves | Stable training workflow |
| November 26–December 5 | Calibrate Blue on development scenarios | Frozen policy configuration and limitations |
| December 6–15 | Independent Red training and held-out evaluations | Raw trajectories, CSVs, run metadata |
| December 16–23 | Statistical summaries, robustness analyses, plots | Interpretable evidence and uncertainty |
| December 24–31 | Results, Discussion, Limitations, Conclusion, bibliography proofread | Final paper and reproducibility archive |

## 7. Five-minute meeting plan

**0:00–0:40:** Explain attacker-induced *defender* disruption and why detection accuracy alone is insufficient.

**0:40–1:25:** Show the synthetic enterprise and clarify that Red, Blue, and the environment have different information access.

**1:25–2:05:** Explain the Q-table and why it is appropriate for personal laptops; show the update in `agents.py`.

**2:05–2:45:** Explain immediate, gather, and staged Blue policies. Point out why none is guaranteed superior.

**2:45–3:50:** Run `python3 demo.py --blue staged --red learned --train-episodes 250 --seed 1234`, describe one Red/Blue turn and a resulting availability outcome.

**3:50–4:25:** Show the seven current tests and the separate work-loss counters; point out that the Q-learning reward does not use private user-work metrics.

**4:25–5:00:** Show your proposed seed-separated comparison and ask for professor feedback on whether the scenario abstractions and chosen threat model are reasonable.

## 8. Questions you should be ready for

**Q: Is tabular Q-learning “real AI”?** It is reinforcement learning: the agent learns action values from sequential interactions. It is deliberately small to avoid opaque or GPU-intensive models.

**Q: Why does Blue not use Q-learning?** The experiment isolates adaptive attackers versus fixed defender rules. If both sides learned simultaneously, policy changes would be harder to attribute.

**Q: How do you know the simulated evidence is realistic?** You do not claim validated enterprise telemetry. You model plausible overlapping distributions and report conclusions conditional on them, with noise and correlation sensitivity studies.

**Q: Doesn't staged always win on availability?** No. Temporary restrictions cost work and may be repeatedly applied. Aggressive blocking can contain attacks quickly but also create disruptions. Calibration, attack-containment metrics and trade-off plots prevent declaring a winner in advance.

**Q: Why reward visible block status rather than actual business outage?** The attacker cannot see every employee's failed work request. Visible access loss is a proxy it can learn from; real operational loss is measured privately by the environment for evaluation.

**Q: What if the attacker never performs a genuine attack?** That's why genuine-attack, provocation-only, mixed, and no-Red scenario families are evaluated separately. Attack containment is undefined for attack-free episodes.

**Q: What's unfinished?** Corporate representativeness, calibrated policy fairness, multiple independent seeds, stable Q-learning diagnostics, sensitivity analyses, and formal results. A functioning demo is not proof of general effectiveness.

## 9. Validation checklist before making a scientific claim

- [ ] Seven current research-accounting and repeatability tests pass (add more as models evolve).
- [ ] No hidden truth leaks into Red or Blue observations or Red rewards.
- [ ] No fake compromise occurs in provocation-only scenarios.
- [ ] Work-loss cause partition always sums to work attempted.
- [ ] Evidence distributions overlap and secondary evidence is imperfect.
- [ ] Exact simulation assumptions/parameters are versioned and documented.
- [ ] No policy is chosen using held-out evaluation data.
- [ ] Baseline genuine-attack containment is matched or the mismatch is reported.
- [ ] Multiple independent trained Red seeds and learning curves are available.
- [ ] No-attack episodes are removed from containment denominators, not counted as perfect.
- [ ] Results are based on frozen runs with reproducible seeds and configurations.
- [ ] Manuscript distinguishes simulation outcomes from real-world efficacy.

## 10. Verified primary resources

These resources justify aspects of the methodology, **not** numerical simulator parameters:

- Baillie et al. (2020), CybORG: https://arxiv.org/abs/2002.10667
- CAGE Challenge 4 official repository/docs: https://github.com/cage-challenge/cage-challenge-4/blob/main/documentation/docs/pages/README.md
- Watkins & Dayan (1992), Q-Learning: https://doi.org/10.1007/BF00992698
- Yurcik (2002), Squealing: https://doi.org/10.1109/LCN.2002.1181776
- NIST SP 800-61r3: https://csrc.nist.gov/pubs/sp/800/61/r3/final
- da Silva (2026, **non-peer-reviewed concept**): https://www.preprints.org/manuscript/202609.1963
- Zhang et al. (2026), published journal version: https://doi.org/10.1016/j.eswa.2026.132741
- IEEE Author Center Journals, structure: https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-the-text-of-your-article/structure-your-article/
