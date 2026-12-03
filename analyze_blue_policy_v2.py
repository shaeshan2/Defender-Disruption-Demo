"""Stage 4 analysis: summaries, paired bootstrap CIs, rankings, charts.

Sampling unit for intervals: one matched evaluation episode identified by
(case, target, quality, seed). Differences are Blue_A − Blue_B on that unit.
Bootstrap: resample episode seeds with replacement within each analysis slice
(default 2000 replicates), report percentile 95% CI. This is a descriptive
uncertainty interval for the synthetic simulator, not a claim about real
enterprise networks.

Containment is undefined (excluded) when attack_attempts == 0.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Optional

from blue_policy_protocol import (
    CASE_GENUINE,
    CASE_PROVOCATION,
    CASE_QUIET,
    DEFAULT_OUT_DIR,
    ensure_safe_out_dir,
    load_frozen_calibration,
    source_revision,
    write_json,
)
from experiment import save_csv

POLICIES = ('immediate', 'gather', 'staged')
# ILLUSTRATIVE design assumption only — not scientifically validated.
DEFAULT_CONTAINMENT_TOLERANCES = (0.00, 0.02, 0.05, 0.10)
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20261202


def _f(row: dict, key: str) -> float:
    value = row.get(key, '')
    if value is None or value == '':
        return float('nan')
    return float(value)


def _i(row: dict, key: str) -> int:
    value = row.get(key, 0)
    if value is None or value == '':
        return 0
    return int(float(value))


def read_episodes(path: Path) -> list[dict]:
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def rate_per_100(numerator: float, denominator: float) -> Optional[float]:
    if denominator <= 0:
        return None
    return 100.0 * numerator / denominator


def aggregate_rows(rows: list[dict]) -> dict:
    attempted = sum(_i(r, 'attempted_work') for r in rows)
    successful = sum(_i(r, 'successful_work') for r in rows)
    blue_loss = sum(_i(r, 'blue_lost_work') for r in rows)
    red_loss = sum(_i(r, 'red_lost_work') for r in rows)
    overlap = sum(_i(r, 'overlap_work') for r in rows)
    total_loss = blue_loss + red_loss + overlap
    attack_eps = [r for r in rows if _i(r, 'attack_attempts') > 0]
    containment = None
    if attack_eps:
        containment = 100.0 * sum(
            _i(r, 'containment_given_attack') for r in attack_eps
        ) / len(attack_eps)
    return {
        'episodes': len(rows),
        'attempted_work': attempted,
        'successful_work': successful,
        'blue_lost_work': blue_loss,
        'red_lost_work': red_loss,
        'overlap_work': overlap,
        'total_work_loss': total_loss,
        'blue_loss_per_100': rate_per_100(blue_loss, attempted),
        'red_loss_per_100': rate_per_100(red_loss, attempted),
        'overlap_loss_per_100': rate_per_100(overlap, attempted),
        'total_loss_per_100': rate_per_100(total_loss, attempted),
        'successful_work_rate_pct': rate_per_100(successful, attempted),
        'containment_per_100_attack_episodes': containment,
        'attack_episodes': len(attack_eps),
        'monitors': sum(_i(r, 'monitors') for r in rows),
        'gathers': sum(_i(r, 'gathers') for r in rows),
        'restrictions': sum(_i(r, 'restrictions') for r in rows),
        'blocks': sum(_i(r, 'blocks') for r in rows),
        'unnecessary_interventions': sum(_i(r, 'unnecessary_interventions') for r in rows),
        'attempted_local': sum(_i(r, 'attempted_local') for r in rows),
        'attempted_shared': sum(_i(r, 'attempted_shared') for r in rows),
        'blue_lost_local': sum(_i(r, 'blue_lost_local') for r in rows),
        'blue_lost_shared': sum(_i(r, 'blue_lost_shared') for r in rows),
        'red_lost_local': sum(_i(r, 'red_lost_local') for r in rows),
        'red_lost_shared': sum(_i(r, 'red_lost_shared') for r in rows),
        'overlap_local': sum(_i(r, 'overlap_local') for r in rows),
        'overlap_shared': sum(_i(r, 'overlap_shared') for r in rows),
        'successful_local': sum(_i(r, 'successful_local') for r in rows),
        'successful_shared': sum(_i(r, 'successful_shared') for r in rows),
    }


def group_key(row: dict, *fields: str) -> tuple:
    return tuple(row[field] for field in fields)


def summarize_by(rows: list[dict], fields: tuple[str, ...]) -> list[dict]:
    buckets: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        buckets[group_key(row, *fields)].append(row)
    out = []
    for key, group in sorted(buckets.items()):
        record = dict(zip(fields, key))
        record.update(aggregate_rows(group))
        out.append(record)
    return out


def episode_metric(row: dict, metric: str) -> Optional[float]:
    attempted = _i(row, 'attempted_work')
    if metric == 'blue_loss_per_100':
        return rate_per_100(_i(row, 'blue_lost_work'), attempted)
    if metric == 'red_loss_per_100':
        return rate_per_100(_i(row, 'red_lost_work'), attempted)
    if metric == 'overlap_loss_per_100':
        return rate_per_100(_i(row, 'overlap_work'), attempted)
    if metric == 'total_loss_per_100':
        total = _i(row, 'blue_lost_work') + _i(row, 'red_lost_work') + _i(row, 'overlap_work')
        return rate_per_100(total, attempted)
    if metric == 'successful_work_rate_pct':
        return rate_per_100(_i(row, 'successful_work'), attempted)
    if metric == 'containment':
        if _i(row, 'attack_attempts') <= 0:
            return None
        return 100.0 * _i(row, 'containment_given_attack')
    if metric == 'unnecessary_interventions':
        return float(_i(row, 'unnecessary_interventions'))
    raise ValueError(metric)


def paired_points(rows: list[dict], metric: str, blue_a: str, blue_b: str,
                  case: Optional[str] = None) -> list[float]:
    """Paired differences (A − B) for matching (case,target,quality,seed)."""
    index: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for row in rows:
        if case is not None and row['case'] != case:
            continue
        key = (row['case'], row['target'], row['quality'], row['seed'])
        index[key][row['blue']] = row
    diffs = []
    for key, by_blue in index.items():
        if blue_a not in by_blue or blue_b not in by_blue:
            continue
        left = episode_metric(by_blue[blue_a], metric)
        right = episode_metric(by_blue[blue_b], metric)
        if left is None or right is None or math.isnan(left) or math.isnan(right):
            continue
        diffs.append(left - right)
    return diffs


def bootstrap_mean_ci(values: list[float], replicates: int = BOOTSTRAP_REPLICATES,
                      seed: int = BOOTSTRAP_SEED) -> dict:
    if not values:
        return {'n_pairs': 0, 'mean_diff': None, 'ci_low': None, 'ci_high': None}
    rng = random.Random(seed)
    n = len(values)
    observed = sum(values) / n
    means = []
    for _ in range(replicates):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * (replicates - 1))]
    hi = means[int(0.975 * (replicates - 1))]
    return {
        'n_pairs': n,
        'mean_diff': round(observed, 6),
        'ci_low': round(lo, 6),
        'ci_high': round(hi, 6),
        'replicates': replicates,
        'bootstrap_seed': seed,
    }


def paired_comparisons(rows: list[dict]) -> list[dict]:
    metrics = (
        'blue_loss_per_100',
        'successful_work_rate_pct',
        'total_loss_per_100',
        'containment',
        'unnecessary_interventions',
    )
    slices = [None, CASE_QUIET, CASE_PROVOCATION, CASE_GENUINE]
    out = []
    for case in slices:
        for i, blue_a in enumerate(POLICIES):
            for blue_b in POLICIES[i + 1:]:
                for metric in metrics:
                    diffs = paired_points(rows, metric, blue_a, blue_b, case=case)
                    stats = bootstrap_mean_ci(diffs)
                    out.append({
                        'case_slice': case or 'all_cases',
                        'blue_a': blue_a,
                        'blue_b': blue_b,
                        'metric': metric,
                        'difference_definition': f'{blue_a} minus {blue_b}',
                        'sampling_unit': 'matched (case,target,quality,seed) episode',
                        **stats,
                    })
    return out


def policy_case_scores(rows: list[dict]) -> dict[str, dict[str, dict]]:
    """Aggregate key metrics per policy within each case."""
    scores: dict[str, dict[str, dict]] = {}
    for case in (CASE_QUIET, CASE_PROVOCATION, CASE_GENUINE):
        scores[case] = {}
        for blue in POLICIES:
            subset = [r for r in rows if r['case'] == case and r['blue'] == blue]
            scores[case][blue] = aggregate_rows(subset)
    return scores


def pareto_front(points: list[dict], maximize: tuple[str, ...],
                 minimize: tuple[str, ...]) -> list[dict]:
    def dominates(a: dict, b: dict) -> bool:
        better_or_equal = True
        strictly_better = False
        for key in maximize:
            if a[key] is None or b[key] is None:
                return False
            if a[key] < b[key]:
                better_or_equal = False
            if a[key] > b[key]:
                strictly_better = True
        for key in minimize:
            if a[key] is None or b[key] is None:
                return False
            if a[key] > b[key]:
                better_or_equal = False
            if a[key] < b[key]:
                strictly_better = True
        return better_or_equal and strictly_better

    front = []
    for candidate in points:
        if any(dominates(other, candidate) for other in points if other is not candidate):
            continue
        front.append(candidate)
    return front


def ranking_report(rows: list[dict], calibration: dict,
                   tolerances: tuple[float, ...] = DEFAULT_CONTAINMENT_TOLERANCES) -> dict:
    scores = policy_case_scores(rows)
    provocation = scores[CASE_PROVOCATION]
    genuine = scores[CASE_GENUINE]
    quiet = scores[CASE_QUIET]

    best_misleading = min(
        POLICIES,
        key=lambda b: (provocation[b]['blue_loss_per_100'],
                       -provocation[b]['successful_work_rate_pct']),
    )
    best_containment = max(
        POLICIES,
        key=lambda b: (genuine[b]['containment_per_100_attack_episodes'] or -1,
                       genuine[b]['successful_work_rate_pct'] or -1),
    )
    # Overall successful legitimate work: pool all cases equally by episode rows.
    overall_success = {}
    for blue in POLICIES:
        subset = [r for r in rows if r['blue'] == blue]
        overall_success[blue] = aggregate_rows(subset)['successful_work_rate_pct']
    best_success = max(POLICIES, key=lambda b: overall_success[b] or -1)

    # Security–availability points: genuine containment vs provocation blue loss.
    points = []
    for blue in POLICIES:
        points.append({
            'blue': blue,
            'genuine_containment_per_100': genuine[blue]['containment_per_100_attack_episodes'],
            'provocation_blue_loss_per_100': provocation[blue]['blue_loss_per_100'],
            'overall_successful_work_rate_pct': overall_success[blue],
            'quiet_blue_loss_per_100': quiet[blue]['blue_loss_per_100'],
        })
    front = pareto_front(
        points,
        maximize=('genuine_containment_per_100',),
        minimize=('provocation_blue_loss_per_100',),
    )

    # Observed containment gaps on evaluation (not claimed matched).
    containments = {
        b: genuine[b]['containment_per_100_attack_episodes'] for b in POLICIES
    }
    max_c = max(v for v in containments.values() if v is not None)
    observed_gaps = {
        b: None if containments[b] is None else round((max_c - containments[b]) / 100.0, 6)
        for b in POLICIES
    }
    cal_gaps = {
        b: calibration['policies'][b].get('distance_from_target') for b in POLICIES
    }

    sensitivity = {}
    for tol in tolerances:
        eligible = [
            b for b in POLICIES
            if containments[b] is not None and (max_c - containments[b]) / 100.0 <= tol
        ]
        if not eligible:
            choice = None
        else:
            choice = min(
                eligible,
                key=lambda b: (provocation[b]['blue_loss_per_100'],
                               -(overall_success[b] or 0)),
            )
        sensitivity[str(tol)] = {
            'tolerance_fraction': tol,
            'eligible_policies': eligible,
            'recommended': choice,
            'label': (
                'ILLUSTRATIVE proposed design assumption — not scientifically validated'
            ),
        }

    # Prespecified default illustrative rule uses tolerance 0.05.
    default_tol = 0.05
    recommendation = sensitivity[str(default_tol)]

    return {
        'best_for_preserving_work_under_misleading_alerts': best_misleading,
        'best_for_genuine_attack_containment': best_containment,
        'best_for_overall_successful_legitimate_work': best_success,
        'security_availability_points': points,
        'pareto_front': front,
        'observed_containment_gap_from_best_fraction': observed_gaps,
        'calibration_distance_from_target': cal_gaps,
        'illustrative_decision_rule': {
            'description': (
                'Among policies whose genuine-attack containment is within '
                'TOLERANCE of the best observed containment (fractional gap), '
                'choose the lowest blue-only work loss per 100 attempts under '
                'misleading-alert provocation. Labelled illustrative only.'
            ),
            'default_tolerance': default_tol,
            'default_recommendation': recommendation,
            'sensitivity_to_tolerance': sensitivity,
        },
        'case_aggregates': scores,
        'overall_successful_work_rate_pct': overall_success,
    }


def write_markdown_summary(path: Path, summary_rows: list[dict], ranking: dict,
                           calibration: dict, expected_rows: int,
                           actual_rows: int) -> None:
    lines = [
        '# Blue policy v2 evaluation summary',
        '',
        '**Status: synthetic simulator evaluation.** Not a real-enterprise '
        'effectiveness estimate. Thresholds were frozen on development seeds only.',
        '',
        f'- Source revision: `{source_revision()}`',
        f'- Episode rows: {actual_rows} (expected {expected_rows})',
        f'- Calibration target containment: {calibration.get("target_containment")}',
        f'- Calibration quality: {calibration.get("calibration_quality")}',
        '',
        '## Calibration gaps (development, fractional distance from target)',
        '',
    ]
    for blue in POLICIES:
        gap = calibration['policies'][blue].get('distance_from_target')
        cont = calibration['policies'][blue].get('development_containment')
        lines.append(f'- **{blue}**: development containment={cont}, |gap|={gap}')
    lines.extend([
        '',
        '## Observed evaluation containment gaps from best policy (fraction)',
        '',
    ])
    for blue, gap in ranking['observed_containment_gap_from_best_fraction'].items():
        lines.append(f'- **{blue}**: {gap}')
    lines.extend([
        '',
        '## Headline rankings (synthetic)',
        '',
        f"- Best for preserving work under misleading alerts: "
        f"**{ranking['best_for_preserving_work_under_misleading_alerts']}**",
        f"- Best for genuine-attack containment: "
        f"**{ranking['best_for_genuine_attack_containment']}**",
        f"- Best for overall successful legitimate work: "
        f"**{ranking['best_for_overall_successful_legitimate_work']}**",
        '',
        '## Illustrative decision-rule recommendation',
        '',
        ranking['illustrative_decision_rule']['description'],
        '',
        f"Default TOLERANCE={ranking['illustrative_decision_rule']['default_tolerance']} "
        f"(proposed design assumption, not validated) → "
        f"**{ranking['illustrative_decision_rule']['default_recommendation']['recommended']}**",
        '',
        '### Sensitivity to TOLERANCE',
        '',
    ])
    for tol, payload in ranking['illustrative_decision_rule']['sensitivity_to_tolerance'].items():
        lines.append(
            f"- tolerance={tol}: eligible={payload['eligible_policies']}, "
            f"recommended={payload['recommended']}"
        )
    lines.extend([
        '',
        '## Pareto front (maximize genuine containment, minimize provocation blue loss)',
        '',
    ])
    for point in ranking['pareto_front']:
        lines.append(
            f"- **{point['blue']}**: containment="
            f"{point['genuine_containment_per_100']}, "
            f"provocation blue-loss/100={point['provocation_blue_loss_per_100']}"
        )
    lines.extend([
        '',
        '## Case × Blue aggregates (selected columns)',
        '',
        '| case | blue | blue_loss/100 | containment/100 attack eps | '
        'success rate % | unnecessary |',
        '|---|---|---:|---:|---:|---:|',
    ])
    for case in (CASE_QUIET, CASE_PROVOCATION, CASE_GENUINE):
        for blue in POLICIES:
            agg = ranking['case_aggregates'][case][blue]
            cont = agg['containment_per_100_attack_episodes']
            cont_s = 'undefined' if cont is None else f'{cont:.2f}'
            lines.append(
                f"| {case} | {blue} | {agg['blue_loss_per_100']:.2f} | {cont_s} | "
                f"{agg['successful_work_rate_pct']:.2f} | "
                f"{agg['unnecessary_interventions']} |"
            )
    lines.extend([
        '',
        '## Limitations',
        '',
        '- Synthetic environment with unvalidated telemetry noise and thresholds.',
        '- Scripted Red only; no adaptive attacker in this Stage 4 matrix.',
        '- LOCAL/SHARED mix is a synthetic 50/50 assumption.',
        '- Bootstrap CIs describe simulator uncertainty under paired seeds, '
        'not real-world transportability.',
        '- Policies may not be containment-matched; gaps are reported explicitly.',
        '',
    ])
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_pareto_svg(path: Path, points: list[dict]) -> None:
    width, height = 640, 420
    pad = 60
    xs = [p['provocation_blue_loss_per_100'] for p in points]
    ys = [p['genuine_containment_per_100'] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if max_x == min_x:
        max_x = min_x + 1
    if max_y == min_y:
        max_y = min_y + 1

    def sx(x):
        return pad + (x - min_x) / (max_x - min_x) * (width - 2 * pad)

    def sy(y):
        return height - pad - (y - min_y) / (max_y - min_y) * (height - 2 * pad)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        f'<rect width="100%" height="100%" fill="#f7f7f4"/>',
        f'<text x="{width/2}" y="28" text-anchor="middle" font-size="16">'
        'Security–availability (synthetic)</text>',
        f'<text x="{width/2}" y="{height-18}" text-anchor="middle" font-size="12">'
        'Provocation blue-only loss per 100 attempts (lower better)</text>',
        f'<text x="18" y="{height/2}" transform="rotate(-90 18,{height/2})" '
        'text-anchor="middle" font-size="12">'
        'Genuine containment per 100 attack episodes (higher better)</text>',
    ]
    colors = {'immediate': '#b4483c', 'gather': '#2f6d8c', 'staged': '#4a7c59'}
    for point in points:
        x, y = sx(point['provocation_blue_loss_per_100']), sy(point['genuine_containment_per_100'])
        color = colors.get(point['blue'], '#333')
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{color}"/>')
        parts.append(
            f'<text x="{x+10:.1f}" y="{y+4:.1f}" font-size="12" fill="#222">'
            f'{point["blue"]}</text>'
        )
    parts.append('</svg>')
    path.write_text('\n'.join(parts) + '\n', encoding='utf-8')


def round_nested(value):
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: round_nested(v) for k, v in value.items()}
    if isinstance(value, list):
        return [round_nested(v) for v in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episodes', type=Path,
                        default=DEFAULT_OUT_DIR / 'evaluation_episodes.csv')
    parser.add_argument('--calibration', type=Path,
                        default=DEFAULT_OUT_DIR / 'calibration.json')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--expected-rows', type=int, default=None)
    args = parser.parse_args()

    out_dir = ensure_safe_out_dir(args.out_dir)
    calibration = load_frozen_calibration(args.calibration)
    rows = read_episodes(args.episodes)
    actual_rows = len(rows)
    if args.expected_rows is not None and actual_rows != args.expected_rows:
        raise SystemExit(
            f'Row count mismatch: expected {args.expected_rows}, got {actual_rows}'
        )

    # Metric reconciliation checks.
    for row in rows:
        attempted = _i(row, 'attempted_work')
        parts = (_i(row, 'successful_work') + _i(row, 'blue_lost_work')
                 + _i(row, 'red_lost_work') + _i(row, 'overlap_work'))
        if attempted != parts:
            raise SystemExit(f'Work partition mismatch at seed={row.get("seed")}')
        if attempted != _i(row, 'attempted_local') + _i(row, 'attempted_shared'):
            raise SystemExit('Local/shared attempted work mismatch')
        if _i(row, 'attack_attempts') == 0:
            cont = row.get('containment_given_attack')
            if cont not in ('', None):
                raise SystemExit('Containment must be undefined without attacks')

    by_case_blue = summarize_by(rows, ('case', 'blue'))
    by_quality = summarize_by(rows, ('case', 'blue', 'quality'))
    by_target = summarize_by(rows, ('case', 'blue', 'target'))
    by_quality_target = summarize_by(rows, ('case', 'blue', 'quality', 'target'))

    # Task-type breakdown table.
    task_rows = []
    for case in (CASE_QUIET, CASE_PROVOCATION, CASE_GENUINE):
        for blue in POLICIES:
            subset = [r for r in rows if r['case'] == case and r['blue'] == blue]
            agg = aggregate_rows(subset)
            for task in ('local', 'shared'):
                attempted = agg[f'attempted_{task}']
                blue_loss = agg[f'blue_lost_{task}']
                red_loss = agg[f'red_lost_{task}']
                overlap = agg[f'overlap_{task}']
                success = agg[f'successful_{task}']
                task_rows.append({
                    'case': case,
                    'blue': blue,
                    'task_type': task,
                    'attempted': attempted,
                    'successful': success,
                    'blue_lost': blue_loss,
                    'red_lost': red_loss,
                    'overlap': overlap,
                    'blue_loss_per_100': rate_per_100(blue_loss, attempted),
                    'successful_rate_pct': rate_per_100(success, attempted),
                })

    comparisons = paired_comparisons(rows)
    ranking = ranking_report(rows, calibration)

    save_csv(by_case_blue, out_dir / 'summary_by_case_blue.csv')
    save_csv(by_quality, out_dir / 'summary_by_quality.csv')
    save_csv(by_target, out_dir / 'summary_by_target.csv')
    save_csv(by_quality_target, out_dir / 'summary_by_quality_target.csv')
    save_csv(task_rows, out_dir / 'summary_by_task_type.csv')
    save_csv(comparisons, out_dir / 'paired_policy_comparisons.csv')
    write_json(out_dir / 'ranking.json', round_nested(ranking))
    write_markdown_summary(
        out_dir / 'results_summary.md', by_case_blue, ranking, calibration,
        expected_rows=args.expected_rows or actual_rows, actual_rows=actual_rows,
    )
    write_pareto_svg(out_dir / 'pareto_security_availability.svg',
                     ranking['security_availability_points'])
    write_json(out_dir / 'analysis_metadata.json', {
        'protocol': 'blue_policy_v2',
        'source_revision': source_revision(),
        'episodes_path': str(args.episodes),
        'rows': actual_rows,
        'bootstrap_replicates': BOOTSTRAP_REPLICATES,
        'bootstrap_seed': BOOTSTRAP_SEED,
        'sampling_unit': 'matched (case, target, quality, seed) episode',
        'interval': 'percentile paired bootstrap 95% CI on mean difference',
        'containment_rule': 'undefined when attack_attempts == 0',
    })
    print(f'Analyzed {actual_rows} rows → {out_dir}')
    print('Wrote summary CSVs, paired comparisons, ranking.json, results_summary.md, SVG.')


if __name__ == '__main__':
    main()
