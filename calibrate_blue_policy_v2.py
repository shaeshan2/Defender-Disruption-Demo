"""Development-only Blue threshold selection for Stage 3.

Calibration uses DEV_SEED_START.. only, genuine attacks at medium evidence
quality, and a quiet-work secondary objective. Thresholds are then frozen and
reused across low/medium/high evaluation qualities.

Never pass evaluation seeds into this script. Outputs default to
outputs/blue_policy_v2/ and refuse protected legacy result paths.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from agents import TargetedScriptedRed
from blue_policy_protocol import (
    CALIBRATION_QUALITY,
    CASE_GENUINE,
    CASE_QUIET,
    DEFAULT_OUT_DIR,
    DEFAULT_TARGET_CONTAINMENT,
    DEV_SEED_START,
    EVAL_SEED_START,
    assert_disjoint_seed_domains,
    candidates,
    development_seeds,
    ensure_safe_out_dir,
    evaluation_seeds,
    source_revision,
    write_json,
)
from experiment import evaluate
from policies import BLUE_POLICIES


def calibrate_policies(*, development_episodes: int,
                       target_containment: float) -> dict:
    dev = development_seeds(development_episodes)
    # Document the held-out eval band without consuming any eval seeds here.
    held_out = evaluation_seeds(1)
    assert_disjoint_seed_domains(dev, held_out)

    results = {}
    for policy in BLUE_POLICIES:
        ranking = []
        for kwargs in candidates(policy):
            attack_rows = evaluate(
                policy,
                TargetedScriptedRed('genuine', target='shared_service'),
                seeds=dev,
                quality=CALIBRATION_QUALITY,
                blue_kwargs=kwargs,
            )
            containment = (
                sum(row['containment_given_attack'] for row in attack_rows)
                / len(attack_rows)
            )
            quiet_rows = evaluate(
                policy,
                TargetedScriptedRed('no_red'),
                seeds=dev,
                quality=CALIBRATION_QUALITY,
                blue_kwargs=kwargs,
            )
            benign_loss = (
                sum(row['weighted_blue_loss'] for row in quiet_rows) / len(quiet_rows)
            )
            ranking.append((
                abs(containment - target_containment),
                benign_loss,
                kwargs,
                containment,
            ))
        distance, benign_loss, kwargs, containment = min(
            ranking, key=lambda item: (item[0], item[1])
        )
        results[policy] = {
            'parameters': kwargs,
            'development_containment': round(containment, 4),
            'development_benign_loss': round(benign_loss, 4),
            'distance_from_target': round(distance, 4),
            'containment_gap': round(containment - target_containment, 4),
        }
        print(
            f'{policy:9} containment={containment:.3f} '
            f'(target={target_containment:.3f}, |gap|={distance:.3f}), '
            f'quiet weighted blue loss={benign_loss:.3f}; params={kwargs}'
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target-containment', type=float,
                        default=DEFAULT_TARGET_CONTAINMENT)
    parser.add_argument('--development-episodes', type=int, default=40)
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR,
                        help='Directory for Stage 3 artifacts (not legacy outputs/)')
    parser.add_argument('--calibration-name', default='calibration.json')
    args = parser.parse_args()

    out_dir = ensure_safe_out_dir(args.out_dir)
    policies = calibrate_policies(
        development_episodes=args.development_episodes,
        target_containment=args.target_containment,
    )
    payload = {
        'protocol': 'blue_policy_v2',
        'frozen': True,
        'calibration_objective': {
            'primary': (
                'Approximate genuine-attack containment on development seeds '
                f'near target_containment={args.target_containment} '
                f'using TargetedScriptedRed genuine→shared_service at '
                f'quality={CALIBRATION_QUALITY}.'
            ),
            'secondary': (
                'Among near-matched containment candidates, prefer lower '
                'weighted_blue_loss on quiet-work (no_red) development episodes.'
            ),
            'cross_quality_rule': (
                'Selected thresholds are frozen and reused for low/medium/high '
                'evaluation; they are not re-tuned per evidence quality.'
            ),
            'note': (
                'Grid is pedagogical/synthetic. Remaining containment gaps are '
                'recorded; policies are not guaranteed to be perfectly matched.'
            ),
        },
        'calibration_quality': CALIBRATION_QUALITY,
        'target_containment': args.target_containment,
        'development_seed_start': DEV_SEED_START,
        'development_episodes': args.development_episodes,
        'development_seeds': list(development_seeds(args.development_episodes)),
        'evaluation_seed_start': EVAL_SEED_START,
        'red_training_seed_floor': 10_000_000,
        'cases_used_for_selection': [CASE_GENUINE, CASE_QUIET],
        'source_revision': source_revision(),
        'policies': policies,
    }
    calibration_path = out_dir / args.calibration_name
    write_json(calibration_path, payload)
    write_json(out_dir / 'seed_lists.json', {
        'development_seeds': payload['development_seeds'],
        'evaluation_seed_start': EVAL_SEED_START,
        'note': 'Final evaluation seeds begin at evaluation_seed_start and are never used here.',
        'source_revision': payload['source_revision'],
    })
    print(f'Wrote frozen calibration: {calibration_path}')
    print('WARNING: not containment-matched if distance_from_target values are large.')
    print('Do not retune using final evaluation seeds.')


if __name__ == '__main__':
    main()
