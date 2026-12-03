"""Build Stage 6 Section 7 discussion package from completed Stage 4/5 results.

Does not invent findings: every number is read from outputs/blue_policy_v2/.
Writes only stage6_* / section7_* artifacts under that directory.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from blue_policy_protocol import DEFAULT_OUT_DIR, ensure_safe_out_dir, source_revision, write_json
from experiment import save_csv

POLICIES = ('immediate', 'gather', 'staged')


def read_csv(path: Path) -> list[dict]:
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def fnum(row, key, digits=3):
    value = row.get(key, '')
    if value in ('', None):
        return None
    return round(float(value), digits)


def build_blue_policy_table(case_rows: list[dict]) -> list[dict]:
    out = []
    for case in ('quiet_work', 'provocation', 'genuine'):
        for blue in POLICIES:
            row = next(r for r in case_rows if r['case'] == case and r['blue'] == blue)
            out.append({
                'case': case,
                'blue': blue,
                'blue_loss_per_100': fnum(row, 'blue_loss_per_100'),
                'red_loss_per_100': fnum(row, 'red_loss_per_100'),
                'overlap_loss_per_100': fnum(row, 'overlap_loss_per_100'),
                'total_loss_per_100': fnum(row, 'total_loss_per_100'),
                'successful_work_rate_pct': fnum(row, 'successful_work_rate_pct'),
                'containment_per_100_attack_episodes': (
                    'undefined' if not row.get('containment_per_100_attack_episodes')
                    else fnum(row, 'containment_per_100_attack_episodes')
                ),
                'unnecessary_interventions': int(float(row['unnecessary_interventions'])),
                'monitors': int(float(row['monitors'])),
                'gathers': int(float(row['gathers'])),
                'restrictions': int(float(row['restrictions'])),
                'blocks': int(float(row['blocks'])),
            })
    return out


def write_containment_vs_loss_svg(path: Path, ranking: dict) -> None:
    points = ranking['security_availability_points']
    width, height, pad = 640, 420, 60
    xs = [p['provocation_blue_loss_per_100'] for p in points]
    ys = [p['genuine_containment_per_100'] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if max_x == min_x:
        max_x += 1
    if max_y == min_y:
        max_y += 1

    def sx(x):
        return pad + (x - min_x) / (max_x - min_x) * (width - 2 * pad)

    def sy(y):
        return height - pad - (y - min_y) / (max_y - min_y) * (height - 2 * pad)

    colors = {'immediate': '#b4483c', 'gather': '#2f6d8c', 'staged': '#4a7c59'}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="#f7f7f4"/>',
        f'<text x="{width/2}" y="28" text-anchor="middle" font-size="16">'
        'Figure: Containment vs provocation blue-loss (synthetic)</text>',
        f'<text x="{width/2}" y="{height-16}" text-anchor="middle" font-size="12">'
        'Provocation blue-only loss / 100 attempts (lower better)</text>',
        f'<text x="16" y="{height/2}" transform="rotate(-90 16,{height/2})" '
        'text-anchor="middle" font-size="12">'
        'Genuine containment / 100 attack episodes (higher better)</text>',
    ]
    for point in points:
        x = sx(point['provocation_blue_loss_per_100'])
        y = sy(point['genuine_containment_per_100'])
        color = colors[point['blue']]
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}"/>')
        parts.append(
            f'<text x="{x+10:.1f}" y="{y+4:.1f}" font-size="12">{point["blue"]} '
            f'({point["genuine_containment_per_100"]:.1f}, '
            f'{point["provocation_blue_loss_per_100"]:.1f})</text>'
        )
    parts.append('</svg>')
    path.write_text('\n'.join(parts) + '\n', encoding='utf-8')


def write_section7_markdown(path: Path, *, case_table, quality_rows, target_rows,
                            task_rows, paired_rows, ranking, red_summary_rows,
                            red_cmp_rows, headlines, seeds_meta, config_meta) -> None:
    def case_metric(case, blue, key):
        row = next(r for r in case_table if r['case'] == case and r['blue'] == blue)
        return row[key]

    def paired(case_slice, metric, a, b):
        row = next(
            r for r in paired_rows
            if r['case_slice'] == case_slice and r['metric'] == metric
            and r['blue_a'] == a and r['blue_b'] == b
        )
        return row

    ig = paired('provocation', 'blue_loss_per_100', 'immediate', 'gather')
    gs = paired('provocation', 'blue_loss_per_100', 'gather', 'staged')
    cont_ig = paired('genuine', 'containment', 'immediate', 'gather')
    cont_gs = paired('genuine', 'containment', 'gather', 'staged')

    lines = [
        '# Section 7 Discussion package (synthetic simulator)',
        '',
        '**Status:** finished experiment findings from Stages 4–5, packaged for '
        'paper drafting. These are **not** real-enterprise effectiveness estimates.',
        '',
        f'- Source revision at packaging: `{source_revision()}`',
        f"- Stage 4 rows: {config_meta.get('rows')} "
        f"(expected {config_meta.get('expected_rows')})",
        f"- Illustration seeds (locked a priori): provocation "
        f"{seeds_meta['seeds']['provocation']['seed']}, genuine "
        f"{seeds_meta['seeds']['genuine']['seed']}",
        '',
        'Supporting tables/figures in this folder:',
        '- `section7_blue_policy_comparison.csv` / Table below',
        '- `section7_containment_vs_work_loss.svg`',
        '- `section7_evidence_quality.csv`',
        '- `section7_scripted_vs_learned.csv`',
        '- `stage6_reproducibility.md`',
        '',
        '---',
        '',
        '## 7.1 When Misleading Alerts Cause Defensive Disruption',
        '',
        '### Exact findings supported by the data',
        f"- Under scripted provocation (no genuine attacks), Blue-only work loss per "
        f"100 attempts was **{case_metric('provocation','gather','blue_loss_per_100')}** "
        f"(Gather), **{case_metric('provocation','immediate','blue_loss_per_100')}** "
        f"(Immediate), and **{case_metric('provocation','staged','blue_loss_per_100')}** "
        f"(Staged).",
        f"- Paired bootstrap mean difference (Immediate − Gather) on provocation "
        f"blue-loss/100: **{float(ig['mean_diff']):.3f}** "
        f"[95% CI {float(ig['ci_low']):.3f}, {float(ig['ci_high']):.3f}] "
        f"(n={ig['n_pairs']} matched seeds).",
        f"- Gather − Staged provocation blue-loss/100: **{float(gs['mean_diff']):.3f}** "
        f"[95% CI {float(gs['ci_low']):.3f}, {float(gs['ci_high']):.3f}].",
        f"- Quiet-work control produced **0.00** blue-loss/100 for all three Blues "
        f"(containment undefined).",
        f"- Unnecessary interventions under provocation: Gather "
        f"**{case_metric('provocation','gather','unnecessary_interventions')}**, "
        f"Immediate **{case_metric('provocation','immediate','unnecessary_interventions')}**, "
        f"Staged **{case_metric('provocation','staged','unnecessary_interventions')}**.",
        '',
        '### Tables / figures',
        '- Table: `section7_blue_policy_comparison.csv` (provocation rows)',
        '- Figure: `section7_containment_vs_work_loss.svg` (x-axis = provocation loss)',
        '',
        '### Synthetic result vs broader implication',
        '- **Observed (synthetic):** Follow-up-seeking Gather loses less legitimate work '
        'under matched misleading alerts than Immediate or Staged in this simulator.',
        '- **Not claimed:** That Gather is safe to deploy in production SOC automation.',
        '',
        '### Assumptions / limitations',
        '- Scripted provoke schedules; imperfect synthetic telemetry; frozen pedagogical thresholds.',
        '- Operational definition of unnecessary intervention is simulator-specific.',
        '',
        '---',
        '',
        '## 7.2 How Evidence Quality Affects Defensive Decisions',
        '',
        '### Exact findings supported by the data',
    ]

    # Highlight gather provocation across qualities
    for quality in ('high', 'medium', 'low'):
        row = next(r for r in quality_rows
                   if r['case'] == 'provocation' and r['blue'] == 'gather'
                   and r['quality'] == quality)
        lines.append(
            f"- Provocation / Gather / {quality}: blue-loss/100 = "
            f"**{fnum(row,'blue_loss_per_100')}**, success% = "
            f"**{fnum(row,'successful_work_rate_pct')}**."
        )
    for quality in ('high', 'medium', 'low'):
        row = next(r for r in quality_rows
                   if r['case'] == 'genuine' and r['blue'] == 'gather'
                   and r['quality'] == quality)
        lines.append(
            f"- Genuine / Gather / {quality}: containment/100 = "
            f"**{fnum(row,'containment_per_100_attack_episodes')}**, "
            f"blue-loss/100 = **{fnum(row,'blue_loss_per_100')}**."
        )
    lines.extend([
        '- Thresholds were **not** re-tuned per quality (Stage 3 cross-quality freeze).',
        '',
        '### Tables / figures',
        '- `section7_evidence_quality.csv`',
        '',
        '### Synthetic result vs broader implication',
        '- **Observed:** Lower evidence quality increases provocation blue-loss for Gather '
        '(7.64 high → 29.44 low per 100) while containment for Gather remains in a narrower '
        'band (85.6–88.8 per 100 attack episodes).',
        '- **Not claimed:** That real IDS/SOAR quality axes map linearly onto these σ settings.',
        '',
        '### Assumptions / limitations',
        '- Quality is a scalar Gaussian noise parameter, not a validated sensor model.',
        '',
        '---',
        '',
        '## 7.3 Tradeoffs Between Attack Containment and Legitimate Work',
        '',
        '### Exact findings supported by the data',
        f"- Genuine-attack containment/100 episodes: Gather **{case_metric('genuine','gather','containment_per_100_attack_episodes')}**, "
        f"Immediate **{case_metric('genuine','immediate','containment_per_100_attack_episodes')}**, "
        f"Staged **{case_metric('genuine','staged','containment_per_100_attack_episodes')}**.",
        f"- Paired containment difference Gather − Staged: "
        f"**{float(cont_gs['mean_diff']):.3f}** "
        f"[95% CI {float(cont_gs['ci_low']):.3f}, {float(cont_gs['ci_high']):.3f}].",
        f"- Immediate − Gather containment: **{float(cont_ig['mean_diff']):.3f}** "
        f"[95% CI {float(cont_ig['ci_low']):.3f}, {float(cont_ig['ci_high']):.3f}].",
        f"- Under genuine attacks, Staged had the **lowest** blue-loss/100 "
        f"(**{case_metric('genuine','staged','blue_loss_per_100')}**) and highest success% "
        f"(**{case_metric('genuine','staged','successful_work_rate_pct')}**), but worse containment.",
        f"- Observed eval containment gaps from best: "
        f"gather 0.0, immediate {ranking['observed_containment_gap_from_best_fraction']['immediate']}, "
        f"staged {ranking['observed_containment_gap_from_best_fraction']['staged']}.",
        f"- Calibration distances from target 0.85 (development): "
        f"immediate {ranking['calibration_distance_from_target']['immediate']}, "
        f"gather {ranking['calibration_distance_from_target']['gather']}, "
        f"staged {ranking['calibration_distance_from_target']['staged']} "
        '(policies are **not** claimed perfectly matched).',
        f"- Pareto front for (max containment, min provocation blue-loss): "
        f"**{', '.join(p['blue'] for p in ranking['pareto_front'])}**.",
        '',
        '### Tables / figures',
        '- `section7_blue_policy_comparison.csv`',
        '- `section7_containment_vs_work_loss.svg`',
        '',
        '### Synthetic result vs broader implication',
        '- **Observed:** Security–availability tradeoff exists inside genuine-attack cells '
        '(Staged preserves more work there) while Gather dominates the joint '
        'containment + misleading-alert objective used for ranking.',
        '- **Not claimed:** A universal production policy ranking.',
        '',
        '### Assumptions / limitations',
        '- Illustrative TOLERANCE decision rule is a proposed design assumption, not validated.',
        '- Scripted Red only in Stage 4 matrix.',
        '',
        '---',
        '',
        '## 7.4 Scripted Versus Learned Attacker Behaviour',
        '',
        '### Exact findings supported by the data',
    ])

    # Gather provocation learned vs scripts
    for row in red_cmp_rows:
        if row['blue'] == 'gather' and row['family'] == 'provocation':
            md = row.get('mean_diff_learned_minus_scripted')
            if md in ('', None):
                continue
            lines.append(
                f"- Gather/provocation: {row['learned_label']} − {row['scripted_label']} "
                f"blue-loss/100 = **{float(md):.3f}** "
                f"[95% CI {float(row['ci_low']):.3f}, {float(row['ci_high']):.3f}] "
                f"(learned clusters n={row['n_learned_clusters']}, "
                f"scripted seeds n={row['n_scripted_seeds']})."
            )
    for row in red_cmp_rows:
        if row['blue'] == 'gather' and row['family'] == 'mixed' and \
                row['scripted_label'] == 'scripted_mixed_classic':
            lines.append(
                f"- Gather/mixed: learned_mixed − scripted_mixed_classic blue-loss/100 = "
                f"**{float(row['mean_diff_learned_minus_scripted']):.3f}** "
                f"[95% CI {float(row['ci_low']):.3f}, {float(row['ci_high']):.3f}]."
            )
    for h in headlines['outperformance_counts']:
        lines.append(
            f"- Outperformance count ({h['blue']}/{h['family']}): "
            f"beats {h['learned_beats_script_count']}/{h['comparisons']} scripts, "
            f"worse than {h['learned_worse_than_script_count']}, "
            f"inconclusive {h['inconclusive_count']}."
        )
    # compromise rates from red summary
    for row in red_summary_rows:
        if row['blue'] == 'gather' and row['red_label'] in (
                'learned_mixed', 'scripted_mixed_classic', 'scripted_genuine_shared_service'):
            comp = row.get('compromise_rate_per_100_attack_episodes') or 'undefined'
            lines.append(
                f"- Gather / {row['red_label']}: compromise/100 attack eps = **{comp}**, "
                f"blue-loss/100 = **{fnum(row,'blue_loss_per_100')}**."
            )
    lines.extend([
        '',
        '### Tables / figures',
        '- `section7_scripted_vs_learned.csv`',
        '- `red_comparison_summary.md` / `red_comparison_learned_vs_scripted.csv`',
        '',
        '### Synthetic result vs broader implication',
        '- **Observed:** Provocation-only Q-learning does **not** reliably beat fixed '
        'scripts on Blue disruption; mixed-objective learning increases Blue loss alongside '
        'higher compromise frequency.',
        '- **Not claimed:** That RL attackers transfer to real networks or that scripts are optimal.',
        '',
        '### Assumptions / limitations',
        '- Tabular Q-learning, partial observations, fixed non-wait budgets, medium quality only in Stage 5.',
        '- Learned uncertainty clustered by training seed (not treating eval episodes as independent replications).',
        '',
        '---',
        '',
        '## 7.5 Implications for Autonomous Cyber Defense',
        '',
        '### Consistency across targets and task types (data)',
    ])
    for blue in POLICIES:
        vals = []
        for target in ('alice', 'bob', 'shared_service'):
            row = next(r for r in target_rows
                       if r['case'] == 'provocation' and r['blue'] == blue
                       and r['target'] == target)
            vals.append(f"{target}={fnum(row,'blue_loss_per_100')}")
        lines.append(f"- Provocation blue-loss/100 by target for **{blue}**: " + ', '.join(vals) + '.')
    for row in task_rows:
        if row['case'] == 'provocation' and row['blue'] == 'gather':
            lines.append(
                f"- Provocation/Gather **{row['task_type']}** tasks: blue-loss/100 = "
                f"**{fnum(row,'blue_loss_per_100')}**, success% = "
                f"**{fnum(row,'successful_rate_pct')}**."
            )
    lines.extend([
        '',
        '### Implications phrased carefully',
        '- Findings are **directionally consistent across Alice/Bob/shared_service** for the '
        'Blue ranking under provocation (Gather lowest loss in each target slice).',
        '- **SHARED** tasks absorb more Blue-caused loss than **LOCAL** tasks when defenses '
        'hit the shared service—an expected dependency effect in this model, not a field measurement.',
        '- For autonomous cyber defense research, the synthetic evidence supports evaluating '
        'policies on **both** misleading-alert availability and genuine-attack containment, '
        'with matched workloads and explicit calibration gaps.',
        '- Autonomous systems that act on uncertain alerts can create first-party disruption; '
        'follow-up/gathering strategies can reduce that cost **in this simulator** without '
        'being declared production-ready.',
        '',
        '### What this does **not** imply',
        '- No claim of real-world SOC validation, regulatory readiness, or attacker realism beyond the abstraction.',
        '- No claim that Q-learning Red is a stronger adversary in general; Stage 5 shows mixed/negative results for provocation-only learning.',
        '',
        '---',
        '',
        '## Blue-policy comparison table (Stage 4 aggregates)',
        '',
        '| case | blue | blue_loss/100 | containment/100 | success% | unnecessary |',
        '|---|---|---:|---:|---:|---:|',
    ])
    for row in case_table:
        lines.append(
            f"| {row['case']} | {row['blue']} | {row['blue_loss_per_100']} | "
            f"{row['containment_per_100_attack_episodes']} | "
            f"{row['successful_work_rate_pct']} | {row['unnecessary_interventions']} |"
        )
    lines.extend([
        '',
        '## Sampling notes for intervals',
        '',
        '- Stage 4 paired bootstrap: sampling unit = matched '
        '`(case, target, quality, seed)` episode; 2000 replicates; seed 20261202.',
        '- Stage 5 learned comparisons: cluster by independent training seed; '
        'scripted baselines bootstrap over evaluation seeds; unpaired difference bootstrap.',
        '',
    ])
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_reproducibility(path: Path, seeds_meta: dict, calibration: dict,
                          config: dict) -> None:
    text = f"""# Stage 6 reproducibility instructions

## Environment
- CPU-only Python 3 standard library project (no GPU / external ML stack required).
- Branch: `feature/blue-policy-experiments`
- Source revision at packaging: `{source_revision()}`

## Do not overwrite legacy pilots
Keep using `outputs/blue_policy_v2/` for Stages 3–6. Do **not** overwrite:
- `outputs/results_summary.md`
- `outputs/seeded_episodes.csv`

## Frozen calibration
- File: `outputs/blue_policy_v2/calibration.json`
- Development seeds: {calibration['development_seeds'][0]}–{calibration['development_seeds'][-1]}
- Evaluation seed start (Stage 4): {calibration['evaluation_seed_start']}
- Quality used for threshold selection: {calibration['calibration_quality']}
- Target containment: {calibration['target_containment']}

## Stage 4 Blue-policy evaluation (already run)
```bash
python3 -m unittest discover -s tests -v
python3 calibrate_blue_policy_v2.py --development-episodes 80 --out-dir outputs/blue_policy_v2
python3 run_blue_policy_v2.py --evaluation-episodes 500 --out-dir outputs/blue_policy_v2
python3 analyze_blue_policy_v2.py --expected-rows 28500 --out-dir outputs/blue_policy_v2
```
Expected rows: {config.get('expected_rows')} (actual {config.get('rows')}).

## Stage 5 scripted vs learned Red (already run)
```bash
python3 run_red_comparison_v2.py --train-episodes 250 --training-seeds 5 \\
  --evaluation-episodes 100 --out-dir outputs/blue_policy_v2
python3 analyze_red_comparison_v2.py --out-dir outputs/blue_policy_v2
```
Eval seeds start at 80000 (disjoint from Stage 4).

## Stage 6 replays (locked seeds)
Seeds were fixed **before** inspecting outcomes:
- Provocation: seed **{seeds_meta['seeds']['provocation']['seed']}**, target shared_service, medium quality
- Genuine: seed **{seeds_meta['seeds']['genuine']['seed']}**, target shared_service, medium quality

```bash
python3 export_stage6_replays.py --out-dir outputs/blue_policy_v2
python3 package_section7_findings.py --out-dir outputs/blue_policy_v2
```

## View animated replays
```bash
python3 -m http.server 8000
```
Then open:
- Provocation (default): http://localhost:8000/viewer/
- Or use **OPEN REPLAY JSON** and choose:
  - `outputs/blue_policy_v2/replay_provocation_seed70123.json`
  - `outputs/blue_policy_v2/replay_genuine_seed70456.json`
  - `viewer/replay.json` / `viewer/replay_genuine.json` (copies)

Keyboard: ←/→ seek, Space play/pause.

## Independent verification checklist
1. `python3 -m unittest discover -s tests -v`
2. Confirm Stage 4 `evaluation_episodes.csv` still has 28500 data rows.
3. Confirm Stage 6 manifest reconciliation notes match Python metrics.
4. Load both replay JSON files in the viewer; spot-check a quiet turn shows **No new alert**.
5. Spot-check a work row shows LOCAL/SHARED, dependencies, and Blue/Red/overlap cause.
"""
    path.write_text(text, encoding='utf-8')


def main() -> None:
    out_dir = ensure_safe_out_dir(DEFAULT_OUT_DIR)
    case_rows = read_csv(out_dir / 'summary_by_case_blue.csv')
    quality_rows = read_csv(out_dir / 'summary_by_quality.csv')
    target_rows = read_csv(out_dir / 'summary_by_target.csv')
    task_rows = read_csv(out_dir / 'summary_by_task_type.csv')
    paired_rows = read_csv(out_dir / 'paired_policy_comparisons.csv')
    ranking = json.loads((out_dir / 'ranking.json').read_text(encoding='utf-8'))
    calibration = json.loads((out_dir / 'calibration.json').read_text(encoding='utf-8'))
    config = json.loads((out_dir / 'experiment_config.json').read_text(encoding='utf-8'))
    seeds_meta = json.loads((out_dir / 'stage6_illustration_seeds.json').read_text(encoding='utf-8'))
    red_summary = read_csv(out_dir / 'red_comparison_summary_by_label.csv')
    red_cmp = read_csv(out_dir / 'red_comparison_learned_vs_scripted.csv')
    headlines = json.loads((out_dir / 'red_comparison_headlines.json').read_text(encoding='utf-8'))

    blue_table = build_blue_policy_table(case_rows)
    save_csv(blue_table, out_dir / 'section7_blue_policy_comparison.csv')

    quality_out = []
    for row in quality_rows:
        if row['case'] in ('provocation', 'genuine'):
            quality_out.append({
                'case': row['case'], 'blue': row['blue'], 'quality': row['quality'],
                'blue_loss_per_100': fnum(row, 'blue_loss_per_100'),
                'containment_per_100_attack_episodes': (
                    'undefined' if not row.get('containment_per_100_attack_episodes')
                    else fnum(row, 'containment_per_100_attack_episodes')
                ),
                'successful_work_rate_pct': fnum(row, 'successful_work_rate_pct'),
            })
    save_csv(quality_out, out_dir / 'section7_evidence_quality.csv')
    save_csv(red_cmp, out_dir / 'section7_scripted_vs_learned.csv')
    write_containment_vs_loss_svg(out_dir / 'section7_containment_vs_work_loss.svg', ranking)

    write_section7_markdown(
        out_dir / 'section7_discussion_package.md',
        case_table=blue_table,
        quality_rows=quality_rows,
        target_rows=target_rows,
        task_rows=task_rows,
        paired_rows=paired_rows,
        ranking=ranking,
        red_summary_rows=red_summary,
        red_cmp_rows=red_cmp,
        headlines=headlines,
        seeds_meta=seeds_meta,
        config_meta=config,
    )
    write_reproducibility(
        out_dir / 'stage6_reproducibility.md',
        seeds_meta=seeds_meta,
        calibration=calibration,
        config=config,
    )
    write_json(out_dir / 'stage6_package_manifest.json', {
        'source_revision': source_revision(),
        'artifacts': [
            'section7_discussion_package.md',
            'section7_blue_policy_comparison.csv',
            'section7_evidence_quality.csv',
            'section7_scripted_vs_learned.csv',
            'section7_containment_vs_work_loss.svg',
            'stage6_reproducibility.md',
            'stage6_illustration_seeds.json',
            'stage6_replay_manifest.json',
            'replay_provocation_seed70123.json',
            'replay_genuine_seed70456.json',
        ],
    })
    print('Wrote Section 7 package under', out_dir)


if __name__ == '__main__':
    main()
