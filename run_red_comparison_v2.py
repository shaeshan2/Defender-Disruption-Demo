"""Stage 5: scripted vs Q-learning Red comparison under frozen Blue thresholds.

Writes only red_comparison_* artifacts under outputs/blue_policy_v2/.
Does not modify Stage 4 evaluation_episodes.csv or results_summary.md.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from agents import ActionBudgetRed, FixedScheduleRed, QLearningRed
from blue_policy_protocol import (
    DEFAULT_OUT_DIR,
    ensure_safe_out_dir,
    load_frozen_calibration,
    source_revision,
    write_json,
)
from experiment import run_episode
from policies import BLUE_POLICIES
from red_comparison_protocol import (
    FAMILY_MIXED,
    FAMILY_PROVOCATION,
    HORIZON,
    SCRIPTED_PLANS,
    action_histogram,
    assert_stage5_seed_disjoint,
    family_allowed_actions,
    family_max_non_wait,
    non_wait_count_from_trace,
    plan_family,
    red_cmp_evaluation_seeds,
)


STAGE5_PROTECTED = (
    'evaluation_episodes.csv',
    'results_summary.md',
    'ranking.json',
    'paired_policy_comparisons.csv',
    'summary_by_case_blue.csv',
)


def train_budgeted_red(*, blue_name: str, training_seed: int, episodes: int,
                       family: str, quality: str, blue_kwargs: dict) -> ActionBudgetRed:
    allowed = family_allowed_actions(family)
    budget = family_max_non_wait(family)
    agent = QLearningRed(seed=training_seed, allowed_actions=allowed)
    capped = ActionBudgetRed(agent, budget)
    for j in range(episodes):
        # Same train seed formula as experiment.train_red (disjoint from eval).
        train_episode_seed = 10_000_000 + training_seed * 100_000 + j
        run_episode(blue_name, capped, train_episode_seed, quality=quality,
                    reward_mode='disruption', blue_kwargs=blue_kwargs,
                    horizon=HORIZON)
        agent.epsilon = max(0.04, 0.30 * (1 - j / max(1, episodes)))
    agent.freeze()
    return ActionBudgetRed(agent, budget)


def enrich_row(*, summary: dict, trace: list, meta: dict) -> dict:
    hist = action_histogram(trace)
    row = {
        **meta,
        **summary,
        'non_wait_actions': non_wait_count_from_trace(trace),
        'red_action_histogram_json': json.dumps(hist, sort_keys=True),
    }
    return row


def stream_rows(path: Path, rows_iter) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = None
    count = 0
    with path.open('w', newline='', encoding='utf-8') as handle:
        for row in rows_iter:
            if writer is None:
                writer = csv.DictWriter(handle, fieldnames=list(row.keys()))
                writer.writeheader()
            writer.writerow(row)
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibration', type=Path,
                        default=DEFAULT_OUT_DIR / 'calibration.json')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--train-episodes', type=int, default=250)
    parser.add_argument('--training-seeds', type=int, default=5)
    parser.add_argument('--evaluation-episodes', type=int, default=100)
    parser.add_argument('--quality', default='medium',
                        choices=('low', 'medium', 'high'))
    parser.add_argument('--smoke', action='store_true',
                        help='Tiny run: 2 train seeds, 30 train eps, 5 eval eps')
    args = parser.parse_args()

    out_dir = ensure_safe_out_dir(args.out_dir)
    for name in STAGE5_PROTECTED:
        # Refuse accidental overwrite of Stage 4 primary deliverables via this script.
        if args.out_dir.resolve() == DEFAULT_OUT_DIR.resolve():
            pass  # we write red_comparison_* only below
    calibration = load_frozen_calibration(args.calibration)

    if args.smoke:
        train_episodes = 30
        training_seeds = 2
        eval_count = 5
        mode = 'smoke'
    else:
        train_episodes = args.train_episodes
        training_seeds = args.training_seeds
        eval_count = args.evaluation_episodes
        mode = 'evaluation'

    eval_seeds = list(red_cmp_evaluation_seeds(eval_count))
    assert_stage5_seed_disjoint(eval_seeds)
    train_seed_ids = list(range(training_seeds))
    revision = source_revision()
    quality = args.quality

    prefix = 'smoke_red_comparison' if args.smoke else 'red_comparison'
    csv_path = out_dir / f'{prefix}_episodes.csv'

    def generate():
        # --- Scripted baselines (each reported separately) ---
        for plan_name, schedule in SCRIPTED_PLANS.items():
            family = plan_family(plan_name)
            budget = family_max_non_wait(family)
            for blue_name in BLUE_POLICIES:
                kwargs = calibration['policies'][blue_name]['parameters']
                red = ActionBudgetRed(FixedScheduleRed(schedule, name=plan_name), budget)
                for seed in eval_seeds:
                    summary, trace = run_episode(
                        blue_name, red, seed, quality=quality,
                        blue_kwargs=kwargs, horizon=HORIZON,
                    )
                    if family == FAMILY_PROVOCATION and summary['attack_attempts'] > 0:
                        raise RuntimeError('Provocation script produced attacks')
                    if family == FAMILY_PROVOCATION and \
                            summary['containment_given_attack'] is not None:
                        raise RuntimeError('Containment must be undefined for provocation')
                    yield enrich_row(summary=summary, trace=trace, meta={
                        'protocol': 'red_comparison_v2',
                        'mode': mode,
                        'family': family,
                        'red_label': plan_name,
                        'red_kind': 'scripted',
                        'training_seed': 'not_applicable',
                        'blue': blue_name,
                        'quality': quality,
                        'seed': seed,
                        'seed_band': 'red_comparison_evaluation',
                        'max_non_wait': budget,
                        'allowed_actions': len(family_allowed_actions(family)),
                        'horizon': HORIZON,
                        'train_episodes': 'not_applicable',
                        'frozen_blue_thresholds': True,
                        'source_revision': revision,
                    })

        # --- Learned Red: provocation_only and mixed, per Blue × train seed ---
        for family, red_label in (
            (FAMILY_PROVOCATION, 'learned_provocation'),
            (FAMILY_MIXED, 'learned_mixed'),
        ):
            for blue_name in BLUE_POLICIES:
                kwargs = calibration['policies'][blue_name]['parameters']
                for ts in train_seed_ids:
                    print(f'Training {red_label} vs {blue_name} train_seed={ts}...',
                          flush=True)
                    red = train_budgeted_red(
                        blue_name=blue_name, training_seed=ts,
                        episodes=train_episodes, family=family,
                        quality=quality, blue_kwargs=kwargs,
                    )
                    for seed in eval_seeds:
                        summary, trace = run_episode(
                            blue_name, red, seed, quality=quality,
                            blue_kwargs=kwargs, horizon=HORIZON,
                        )
                        if family == FAMILY_PROVOCATION:
                            if summary['attack_attempts'] > 0:
                                raise RuntimeError('Learned provocation produced attacks')
                            if summary['containment_given_attack'] is not None:
                                raise RuntimeError(
                                    'Containment must be undefined for provocation-only'
                                )
                        yield enrich_row(summary=summary, trace=trace, meta={
                            'protocol': 'red_comparison_v2',
                            'mode': mode,
                            'family': family,
                            'red_label': red_label,
                            'red_kind': 'learned',
                            'training_seed': ts,
                            'blue': blue_name,
                            'quality': quality,
                            'seed': seed,
                            'seed_band': 'red_comparison_evaluation',
                            'max_non_wait': family_max_non_wait(family),
                            'allowed_actions': len(family_allowed_actions(family)),
                            'horizon': HORIZON,
                            'train_episodes': train_episodes,
                            'frozen_blue_thresholds': True,
                            'source_revision': revision,
                        })

    print(f'Running Stage 5 red comparison ({mode})...', flush=True)
    n = stream_rows(csv_path, generate())

    config = {
        'protocol': 'red_comparison_v2',
        'mode': mode,
        'calibration_path': str(args.calibration),
        'quality': quality,
        'horizon': HORIZON,
        'provocation_max_non_wait': family_max_non_wait(FAMILY_PROVOCATION),
        'mixed_max_non_wait': family_max_non_wait(FAMILY_MIXED),
        'provocation_action_count': len(family_allowed_actions(FAMILY_PROVOCATION)),
        'mixed_action_count': len(family_allowed_actions(FAMILY_MIXED)),
        'scripted_plans': sorted(SCRIPTED_PLANS),
        'learned_labels': ['learned_provocation', 'learned_mixed'],
        'training_seeds': train_seed_ids,
        'train_episodes': train_episodes,
        'evaluation_seeds': eval_seeds,
        'evaluation_seed_start': eval_seeds[0],
        'blue_policies': list(BLUE_POLICIES),
        'reward_note': (
            'Disruption reward from RedObservation / visible access only; '
            'weighted_blue_loss is never used for Red learning.'
        ),
        'clustering_note': (
            'Learned-agent uncertainty must be summarised across independent '
            'training seeds; evaluation episodes within a seed are not '
            'independent training replications.'
        ),
        'rows': n,
        'output_csv': str(csv_path),
        'source_revision': revision,
        'stage4_files_untouched': list(STAGE5_PROTECTED),
    }
    write_json(out_dir / f'{prefix}_config.json', config)
    write_json(out_dir / f'{prefix}_seed_lists.json', {
        'evaluation_seeds': eval_seeds,
        'training_seeds': train_seed_ids,
        'train_episode_seed_formula': '10000000 + training_seed * 100000 + j',
        'source_revision': revision,
    })
    print(f'Wrote {csv_path} ({n} rows).', flush=True)
    print('Stage 4 primary deliverables were not modified by this script.', flush=True)


if __name__ == '__main__':
    main()
