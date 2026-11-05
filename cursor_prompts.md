# Cursor guide and copy/paste prompts — Section 6 experiment

**This is a scientifically scoped simulation, not a penetration-testing system.** Work in one local project folder. For the professor meeting, make the code run, explain what each part does, and openly state what remains unfinished.

## A. Before opening Cursor (your laptop)
1. Install Python 3.11+ (Python 3.10 or newer is acceptable if available). Check `python --version` or `python3 --version` / `py -3 --version`.
2. Create or unzip the project folder. Do **not** create real usernames or use enterprise/cloud accounts; the sample names are fictional.
3. Open that folder in Cursor: **File → Open Folder**.
4. Read `AGENTS.md` and `README.md`; the project rules persist across Cursor chats.
5. Open Cursor Agent from the editor. The official Cursor guide describes Agent as able to edit files, run terminal commands and fix test failures. Use Plan/Ask to understand the project before allowing edits.
6. Open Cursor's integrated terminal. Run `python -m unittest discover -s tests -v`. Fix any environment issues before asking Agent to add features.
7. Use source control (Git commit) before each major change. Review diffs and generated commands. Keep control of execution approvals.

## B. Prompts, in order

### Prompt 0 — explain the design and audit the existing project, WITHOUT modifying files

> You are helping two student researchers build a controlled experiment for a paper called "Evaluating Uncertainty-Aware Response Strategies Against Attacker-Induced Defensive Disruption." Read AGENTS.md, README.md, section6_methodology.tex, and the current Python files. Do not modify any files yet. Explain (1) the simulation's hidden state, (2) what Red is allowed to observe, (3) what Blue is allowed to observe, (4) the Q-learning update and action-value state, (5) why the attacker reward does NOT use private green-work metrics, (6) the three Blue policies, (7) the no-red, provocation, genuine-attack and mixed scenario families, and (8) gaps between the current prototype and publishable experiments. Give an ordered implementation/test plan with acceptance criteria and laptop-only resource requirements. Explicitly distinguish current working demo from formal study results.

**Check:** Cursor should identify the latent truth/observations separation and calibration as an unresolved research requirement.

### Prompt 1 — create a new repository from scratch (SKIP if using the supplied code)

> Create a local CPU-only Python project for a tiny simulated enterprise: two fictional users (alice and bob), a shared service, legitimate work requests, a Red attacker, and a Blue automated defender. Do not create sockets, HTTP requests, packet-level exploits, production integrations, external APIs or actual cyberattack tooling. Start with simcore.py, agents.py, policies.py, experiment.py, tests/test_sim.py, demo.py and README.md. Use the standard library first, with stable seeds. Implement hidden attack progress, Red actions wait/probe/provoke/attack, two employee workloads, logging of attempted/completed work, and a 25-turn episode. First write unit tests that prove provocation never directly compromises a resource and a Blue block can deny legitimate service. Stop and show files and test results before implementing learning.

**Check:** A fake attack must advance *simulated* state; a fake provocation must generate suspicious telemetry but not itself break a service.

### Prompt 2 — enforce information boundaries and ambiguous evidence

> Implement separate immutable observation objects for Red and Blue. Red gets only the last target, its observed access result (normal/degraded/blocked), its own attack success/progress feedback and a coarse turn indicator. Blue gets alert severity, corroboration, resource attribution, recent alert repetition and delayed secondary evidence. Blue must not get true action labels or hidden attack progress. Red must not get Blue's risk score, action decision internals, green work loss, or true activity label. Implement overlapping synthetic score distributions for benign, probe, provoke and genuine attack, with high/medium/low evidence quality and occasional misattribution of targets. Model shared sensor bias so second evidence is still imperfect. Add tests demonstrating overlap, nonzero misattribution and no privileged observation fields. Explain each assumption in README and do not claim the parameter values are from enterprise datasets.

**Check:** There should be no `true_kind` or `blue_internal_state` in Red and Blue observation data structures; those should exist only inside the environment or researcher logs.

### Prompt 3 — implement three independently deciding Blue policies

> Implement and test three autonomous non-RL Blue policies: ImmediateBlue (risk threshold leads to block), GatherBlue (monitor for low risk, request one delayed imperfect extra observation for ambiguous risk, possibly block for high risk), and StagedBlue (monitor for low risk, apply short reversible restriction for moderate risk, escalate to block for high/repeated risk). The action space must include monitor, gather, restrict and block. Temporary restriction and block must expire after explicit durations. Restriction reduces benign throughput and genuine attack progression; block prevents both. When Blue selects a target it must use evidence only; it cannot query hidden attack truth. All three strategies share the same simulated physical action effects. Add tests for expiration, investigative delay, and direct user-service impact. Use configurable thresholds; do not predeclare which strategy performs best.

**Check:** A `block` on the shared service interrupts requests from both fictional employees. `gather` does not instantly reveal true activity.

### Prompt 4 — implement tabular Q-learning for Red

> Implement a small tabular Q-learning Red agent with epsilon-greedy exploration, learning rate alpha, discount gamma, and a dictionary mapping discretized attacker-visible observations to action values. Keep Red actions discrete: wait, probe(target), provoke(target), and attack(target). Implement Q(s,a) <- Q(s,a)+alpha*(r+gamma*max Q(s',a')-Q(s,a)). The disruption-oriented reward must derive from *attacker-visible* changes in reachability/degradation and Red's own attack success, minus activity cost. It must NOT use the private fields blue_lost_work, weighted_blue_loss, whether Blue was correct, or the true evidence label. Provide a separate conventional-attack reward ablation and a scripted Red baseline. Add a unit test proving a Q-value changes after rewarded experience and that evaluation uses epsilon=0 and frozen Q-values.

**Check:** Be able to open agents.py and explain every term in the Q update to a professor, with no neural networks, CUDA or GPUs.

### Prompt 5 — implement operational outcomes and avoid misleading denominators

> Implement accounting for legitimate work requests with three disjoint failure categories: direct Red-only failure, Blue-only access-restriction failure (holding realized attack state constant), and overlap where both would prevent work. Log weighted work loss separately. An intervention is labelled operationally unnecessary only if it restricts a resource with no ongoing genuine attack or active foothold at that resource. Record attack attempts, genuine compromise events, attacks prevented on that step, time to first relevant response, and nonresponse count. Do not define 'attack containment' as 100% when an episode contains no genuine attacks; report it as undefined for no-red and provocation-only scenarios. Add tests that monitoring cannot directly cause Blue loss, a provocation-only episode has zero direct Red compromise, and Red+Blue effects are not double counted.

**Check:** Sum of successful work + Blue-only loss + Red-only loss + overlap equals attempted work for each episode.

### Prompt 6 — calibrate for a fair comparison

> Before training adaptive Red, implement a development-only threshold calibration tool for the three Blue strategies. Using only scripted genuine-attack episodes and a fixed development seed range, search interpretable Blue thresholds to approximately match baseline genuine-attack containment across policies. Freeze and save the chosen parameters in JSON before any adaptive Red training. No red/test outcomes may influence thresholds. Report the achieved containment level and how far it is from the target for each policy. If matching is not feasible, warn and prefer a containment-versus-defensive-disruption trade-off plot to claiming one strategy 'wins'. Add a test that development and held-out evaluation seed ranges do not overlap.

**Check:** Calibration output says whether the policies are actually comparable; similar-sounding strategy names are not enough.

### Prompt 7 — build the full experimental matrix

> Build a command-line experiment runner. For each Blue policy and evidence-quality setting, train a new Red Q-table separately for multiple random training seeds. Evaluate each frozen Q-table on previously unseen held-out scenario seeds; include scripted no-Red, provocation-only, guaranteed genuine attack, and mixed scripted baselines, plus two learning objectives (attack-only and disruption-aware). Reuse matching exogenous seeds when comparing Blue policies, while acknowledging trajectories diverge as agents choose different actions. Write a CSV with one row per episode and configuration, including seed, Blue, Red objective, evidence quality, target criticality, attack containment conditional on attack occurrence, defensive disruption, attack harm, unnecessary actions and response delays. Use a very small pilot setting first and make full-study counts configurable. Do not put pilot outputs into the manuscript Results section.

**Check:** Training, calibration, and evaluation seeds must be disjoint; run twice with identical configuration to confirm the same outputs.

### Prompt 8 — audit, test and make the demonstration readable

> Review the experiment end-to-end for unrealistic information leakage, accidental policy advantage, inconsistent action effects, erroneous reward shaping, bad response-delay denominators, and confounded attacker/defender work loss. Fix bugs with tests. Add a simple 25-turn CLI demonstration printing time, Red activity/target, Blue-observed severity/corroboration, Blue action/target, and attacker-visible access consequence. Label the complete trace 'researcher/debug view', because Red must not have access to it. Print the Q-table size and a simulation-only episode summary. Give me exact cross-platform terminal commands and a five-minute explanation of the demo. Keep it CPU-only and dependency-light.

**Check:** A live demo should show two independent agent choices, but not make claims about which defender is statistically superior.

### Prompt 9 — prepare scientifically honest manuscript and presentation materials

> Compare code against section6_methodology.tex sentence by sentence. Build a table classifying each statement as (1) implemented and tested, (2) planned but not yet implemented, (3) assumption, or (4) literature-supported fact. Flag any unsupported claims, especially results that have not been collected. Generate a one-page methods summary explaining why Python simulation, why tabular Q-learning instead of deep RL, why fixed Blue policies, why synthetic corporate users, why separate training per policy and why matched evaluation seeds. Draft concise professor Q&A, including threats to external validity and the risk of finding the expected result by construction. Do not fabricate outcome numbers, p-values, charts, or claims of convergence.

**Check:** Every paper claim either matches checked implementation, carries 'proposed' wording, or has an original literature source.

### Prompt 10 — AFTER full runs only: generate Results and Discussion

> Use only validated results CSVs from the frozen preregistered experiment; never invent data. Verify sample sizes, training seed independence, baseline policy calibration, and correct denominators. Report per-policy and per-evidence-quality attack containment conditional on attack occurrence and Blue-only work loss. For uncertainty intervals, bootstrap at the independent training-seed level or present variability across independently trained agents; do not misrepresent thousands of correlated episodes as independent learning replications. Plot containment versus Blue disruption with visible uncertainty. Compare attack-only Red and disruption-aware Red and scripted baselines. Report negative or inconclusive results and deviations from the planned protocol. Draft Section 7 Results and Section 8 Discussion only after data validation.

**Check:** Have a provenance manifest with commit hash, exact parameters, CSV checksums, package versions, and machine information.

## C. What to run for the professor tomorrow

```bash
python -m unittest discover -s tests -v
python demo.py --blue immediate --red scripted --seed 1234
python demo.py --blue staged --red scripted --seed 1234
python demo.py --blue staged --red learned --train-episodes 250 --seed 1234
```

Point out: same visible source code and same seed for scripted comparisons; changes to Blue actions can cause divergent state trajectories. Show `simcore.py` → `agents.py` → `policies.py` → `experiment.py`. If no time to calibrate, **explicitly state** that Blue thresholds are provisional and no comparative result is being claimed.

## D. What to implement in November and December

1. Nov 6: show coherent design and small functioning simulation; record professor feedback.
2. Nov 7–15: confirm security model and validate information access, evidence distributions and work accounting.
3. Nov 16–25: refine Q state/reward, scripted baselines, learning diagnostics and test coverage.
4. Nov 26–Dec 5: calibrate Blue thresholds using development-only seeds; freeze configs.
5. Dec 6–15: train/evaluate across independent seeds, high/medium/low evidence, and target criticality; record trajectories.
6. Dec 16–23: check robustness, convergence, confidence intervals, trade-off curves and threats to validity.
7. Dec 24–31: write actual Results, Discussion, Limitations and Conclusion; audit bibliography, ensure every chart has a reproducible source.

Keep the exact dates flexible if the professor narrows or expands the scope. Prioritize validation before scaling episode counts.
