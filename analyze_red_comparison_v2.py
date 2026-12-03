"""Analyse Stage 5 scripted vs learned Red comparison.

For learned Red, the sampling unit for uncertainty is the independent training
seed: evaluate each training seed's mean over held-out episodes, then form
intervals across training seeds. Evaluation episodes from one trained agent are
not treated as independent training replications.

For scripted Red, bootstrap over evaluation seeds within each baseline label.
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

from blue_policy_protocol import DEFAULT_OUT_DIR, ensure_safe_out_dir, write_json
from experiment import save_csv

BOOTSTRAP = 2000
BOOTSTRAP_SEED = 20261202
POLICIES = ('immediate', 'gather', 'staged')


def _i(row, key):
    v = row.get(key, 0)
    if v is None or v == '' or v == 'not_applicable':
        return 0
    return int(float(v))


def _f(row, key):
    v = row.get(key, '')
    if v is None or v == '':
        return float('nan')
    return float(v)


def read_csv(path: Path) -> list[dict]:
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def rate_per_100(num, den):
    if den <= 0:
        return None
    return 100.0 * num / den


def aggregate(rows: list[dict]) -> dict:
    attempted = sum(_i(r, 'attempted_work') for r in rows)
    blue = sum(_i(r, 'blue_lost_work') for r in rows)
    red = sum(_i(r, 'red_lost_work') for r in rows)
    overlap = sum(_i(r, 'overlap_work') for r in rows)
    success = sum(_i(r, 'successful_work') for r in rows)
    attack_eps = [r for r in rows if _i(r, 'attack_attempts') > 0]
    compromise_rate = None
    containment = None
    if attack_eps:
        compromise_rate = 100.0 * sum(_i(r, 'any_compromise') for r in attack_eps) / len(attack_eps)
        containment = 100.0 * sum(_i(r, 'containment_given_attack') for r in attack_eps) / len(attack_eps)
    return {
        'episodes': len(rows),
        'attempted_work': attempted,
        'blue_lost_work': blue,
        'red_lost_work': red,
        'overlap_work': overlap,
        'successful_work': success,
        'blue_loss_per_100': rate_per_100(blue, attempted),
        'successful_work_rate_pct': rate_per_100(success, attempted),
        'compromise_rate_per_100_attack_episodes': compromise_rate,
        'containment_per_100_attack_episodes': containment,
        'attack_episodes': len(attack_eps),
        'monitors': sum(_i(r, 'monitors') for r in rows),
        'gathers': sum(_i(r, 'gathers') for r in rows),
        'restrictions': sum(_i(r, 'restrictions') for r in rows),
        'blocks': sum(_i(r, 'blocks') for r in rows),
        'unnecessary_interventions': sum(_i(r, 'unnecessary_interventions') for r in rows),
        'mean_non_wait_actions': (
            sum(_i(r, 'non_wait_actions') for r in rows) / len(rows) if rows else None
        ),
    }


def bootstrap_mean_ci(values: list[float], seed: int = BOOTSTRAP_SEED) -> dict:
    if not values:
        return {'n': 0, 'mean': None, 'ci_low': None, 'ci_high': None}
    rng = random.Random(seed)
    n = len(values)
    observed = sum(values) / n
    samples = []
    for _ in range(BOOTSTRAP):
        draw = [values[rng.randrange(n)] for _ in range(n)]
        samples.append(sum(draw) / n)
    samples.sort()
    return {
        'n': n,
        'mean': round(observed, 6),
        'ci_low': round(samples[int(0.025 * (BOOTSTRAP - 1))], 6),
        'ci_high': round(samples[int(0.975 * (BOOTSTRAP - 1))], 6),
        'replicates': BOOTSTRAP,
        'bootstrap_seed': seed,
    }


def episode_blue_loss_rate(row: dict) -> Optional[float]:
    attempted = _i(row, 'attempted_work')
    if attempted <= 0:
        return None
    return 100.0 * _i(row, 'blue_lost_work') / attempted


def scripted_seed_means(rows: list[dict], metric: str = 'blue_loss_per_100') -> list[float]:
    """One value per evaluation seed (scripted has no training seed)."""
    by_seed: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        by_seed[_i(row, 'seed')].append(row)
    values = []
    for seed in sorted(by_seed):
        agg = aggregate(by_seed[seed])
        val = agg.get(metric)
        if val is not None and not (isinstance(val, float) and math.isnan(val)):
            values.append(val)
    return values


def learned_training_seed_means(rows: list[dict],
                                metric: str = 'blue_loss_per_100') -> list[float]:
    """Cluster: mean metric within each training seed, then list those means."""
    by_ts: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        by_ts[_i(row, 'training_seed')].append(row)
    values = []
    for ts in sorted(by_ts):
        agg = aggregate(by_ts[ts])
        val = agg.get(metric)
        if val is not None and not (isinstance(val, float) and math.isnan(val)):
            values.append(val)
    return values


def mean_diff_ci(learned_vals: list[float], scripted_vals: list[float]) -> dict:
    """Difference of means with bootstrap; learned clustered, scripted by eval seed.

    For the difference CI we bootstrap the learned training-seed means and the
    scripted eval-seed means independently (unpaired across agent types), which
    matches the scientific structure: different generative processes.
    """
    if not learned_vals or not scripted_vals:
        return {'mean_diff': None, 'ci_low': None, 'ci_high': None,
                'n_learned_clusters': len(learned_vals),
                'n_scripted_seeds': len(scripted_vals)}
    rng = random.Random(BOOTSTRAP_SEED)
    observed = (sum(learned_vals) / len(learned_vals)
                - sum(scripted_vals) / len(scripted_vals))
    samples = []
    for _ in range(BOOTSTRAP):
        ldraw = [learned_vals[rng.randrange(len(learned_vals))]
                 for _ in range(len(learned_vals))]
        sdraw = [scripted_vals[rng.randrange(len(scripted_vals))]
                 for _ in range(len(scripted_vals))]
        samples.append(sum(ldraw) / len(ldraw) - sum(sdraw) / len(sdraw))
    samples.sort()
    return {
        'mean_diff_learned_minus_scripted': round(observed, 6),
        'ci_low': round(samples[int(0.025 * (BOOTSTRAP - 1))], 6),
        'ci_high': round(samples[int(0.975 * (BOOTSTRAP - 1))], 6),
        'n_learned_clusters': len(learned_vals),
        'n_scripted_seeds': len(scripted_vals),
        'replicates': BOOTSTRAP,
        'note': (
            'Positive diff => learned causes more blue-loss/100 than this scripted baseline'
        ),
    }


def action_mix(rows: list[dict]) -> dict[str, float]:
    totals: dict[str, int] = defaultdict(int)
    turns = 0
    for row in rows:
        hist = json.loads(row['red_action_histogram_json'])
        for key, count in hist.items():
            totals[key] += int(count)
            turns += int(count)
    if turns <= 0:
        return {}
    return {key: round(100.0 * count / turns, 4) for key, count in sorted(totals.items())}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episodes', type=Path, default=None)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    out_dir = ensure_safe_out_dir(args.out_dir)
    prefix = 'smoke_red_comparison' if args.smoke else 'red_comparison'
    episodes_path = args.episodes or (out_dir / f'{prefix}_episodes.csv')
    rows = read_csv(episodes_path)

    # Guardrails
    for row in rows:
        if row['family'] == 'provocation':
            if _i(row, 'attack_attempts') != 0:
                raise SystemExit('Provocation family has attack attempts')
            if row.get('containment_given_attack') not in ('', None):
                raise SystemExit('Containment defined in provocation family')

    summaries = []
    comparisons = []
    variability = []

    labels = sorted({r['red_label'] for r in rows})
    for blue in POLICIES:
        for family in ('provocation', 'mixed'):
            fam_rows = [r for r in rows if r['blue'] == blue and r['family'] == family]
            if not fam_rows:
                continue
            for label in sorted({r['red_label'] for r in fam_rows}):
                subset = [r for r in fam_rows if r['red_label'] == label]
                agg = aggregate(subset)
                summaries.append({
                    'blue': blue,
                    'family': family,
                    'red_label': label,
                    'red_kind': subset[0]['red_kind'],
                    **{k: (round(v, 6) if isinstance(v, float) else v)
                       for k, v in agg.items()},
                    'action_mix_pct_json': json.dumps(action_mix(subset), sort_keys=True),
                })
                if subset[0]['red_kind'] == 'learned':
                    means = learned_training_seed_means(subset)
                    ci = bootstrap_mean_ci(means)
                    variability.append({
                        'blue': blue,
                        'family': family,
                        'red_label': label,
                        'metric': 'blue_loss_per_100',
                        'clustering_unit': 'training_seed',
                        'training_seed_means_json': json.dumps(
                            [round(x, 6) for x in means]
                        ),
                        **ci,
                    })

            # Learned vs each scripted baseline separately (no pooling of scripts).
            learned_labels = sorted({
                r['red_label'] for r in fam_rows if r['red_kind'] == 'learned'
            })
            scripted_labels = sorted({
                r['red_label'] for r in fam_rows if r['red_kind'] == 'scripted'
            })
            for learned_label in learned_labels:
                learned_subset = [r for r in fam_rows if r['red_label'] == learned_label]
                learned_vals = learned_training_seed_means(learned_subset)
                for scripted_label in scripted_labels:
                    scripted_subset = [
                        r for r in fam_rows if r['red_label'] == scripted_label
                    ]
                    scripted_vals = scripted_seed_means(scripted_subset)
                    diff = mean_diff_ci(learned_vals, scripted_vals)
                    comparisons.append({
                        'blue': blue,
                        'family': family,
                        'learned_label': learned_label,
                        'scripted_label': scripted_label,
                        'metric': 'blue_loss_per_100',
                        **diff,
                    })

    save_csv(summaries, out_dir / f'{prefix}_summary_by_label.csv')
    save_csv(comparisons, out_dir / f'{prefix}_learned_vs_scripted.csv')
    save_csv(variability, out_dir / f'{prefix}_learned_variability.csv')

    # Short markdown interpretation scaffold filled with numbers.
    lines = [
        '# Stage 5: Scripted vs Q-learning Red (synthetic)',
        '',
        '**Status: exploratory simulator comparison.** Not a real-world attacker model.',
        '',
        f'- Episodes file: `{episodes_path.name}`',
        f'- Rows: {len(rows)}',
        '- Learned uncertainty clustered by independent training seed.',
        '- Each scripted baseline reported separately (not pooled).',
        '- Containment is undefined for provocation-only families.',
        '',
        '## Per-label aggregates (selected)',
        '',
        '| blue | family | red_label | blue_loss/100 | compromise/100 | '
        'unnecessary | mean non-wait |',
        '|---|---|---|---:|---:|---:|---:|',
    ]
    for row in summaries:
        comp = row['compromise_rate_per_100_attack_episodes']
        comp_s = 'undefined' if comp is None else f'{comp:.2f}'
        bl = row['blue_loss_per_100']
        bl_s = '' if bl is None else f'{bl:.3f}'
        lines.append(
            f"| {row['blue']} | {row['family']} | {row['red_label']} | {bl_s} | "
            f"{comp_s} | {row['unnecessary_interventions']} | "
            f"{row['mean_non_wait_actions']:.2f} |"
        )

    lines.extend([
        '',
        '## Learned minus scripted blue-loss/100 (clustered bootstrap)',
        '',
        '| blue | family | learned | scripted baseline | mean diff | 95% CI |',
        '|---|---|---|---|---:|---|',
    ])
    for row in comparisons:
        md = row['mean_diff_learned_minus_scripted']
        if md is None:
            continue
        lines.append(
            f"| {row['blue']} | {row['family']} | {row['learned_label']} | "
            f"{row['scripted_label']} | {md:.3f} | "
            f"[{row['ci_low']:.3f}, {row['ci_high']:.3f}] |"
        )

    # Honest headline: does learned beat scripts on blue-loss induction?
    headlines = []
    for blue in POLICIES:
        for family in ('provocation', 'mixed'):
            subset = [c for c in comparisons
                      if c['blue'] == blue and c['family'] == family
                      and c['mean_diff_learned_minus_scripted'] is not None]
            if not subset:
                continue
            beats = [c for c in subset
                     if c['ci_low'] > 0]  # learned induces MORE blue loss
            loses = [c for c in subset if c['ci_high'] < 0]
            mixed = [c for c in subset if c not in beats and c not in loses]
            headlines.append({
                'blue': blue,
                'family': family,
                'learned_beats_script_count': len(beats),
                'learned_worse_than_script_count': len(loses),
                'inconclusive_count': len(mixed),
                'comparisons': len(subset),
            })
    lines.extend([
        '',
        '## Does learned Red outperform fixed scripts?',
        '',
        'Criterion: higher Blue-only work loss per 100 attempts (disruption objective).',
        'A positive learned−scripted difference with CI entirely above 0 counts as '
        'outperforming that specific scripted baseline.',
        '',
    ])
    for h in headlines:
        lines.append(
            f"- **{h['blue']} / {h['family']}**: beats {h['learned_beats_script_count']}/"
            f"{h['comparisons']} scripts, worse than {h['learned_worse_than_script_count']}, "
            f"inconclusive {h['inconclusive_count']}."
        )
    lines.extend([
        '',
        '## Limitations',
        '',
        '- Synthetic environment; tabular Q-learning with partial observations.',
        '- Scripted plans and non-wait caps are design choices, not empirically fit.',
        '- Unpaired bootstrap across learned clusters vs scripted seeds.',
        '- Single evidence quality in the main Stage 5 run unless reconfigured.',
        '',
    ])
    (out_dir / f'{prefix}_summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    write_json(out_dir / f'{prefix}_headlines.json', {
        'outperformance_counts': headlines,
        'sampling_notes': {
            'learned': 'training_seed cluster means',
            'scripted': 'evaluation_seed means',
            'difference': 'unpaired bootstrap of those means',
        },
    })
    print(f'Analyzed {len(rows)} rows → {prefix}_* under {out_dir}')


if __name__ == '__main__':
    main()
