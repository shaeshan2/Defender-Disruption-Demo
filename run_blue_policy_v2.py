"""Stage 3 fair Blue-policy evaluation matrix (scripted Red only).

Requires a frozen calibration from calibrate_blue_policy_v2.py. Writes only
under --out-dir (default outputs/blue_policy_v2/). Never overwrites legacy
outputs/results_summary.md or outputs/seeded_episodes.csv.

Use --smoke for a tiny matrix; the full held-out evaluation is a later stage.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from blue_policy_protocol import (
    ALERT_CASES,
    ALL_CASES,
    CALIBRATION_QUALITY,
    CASE_QUIET,
    DEFAULT_OUT_DIR,
    EVIDENCE_QUALITIES,
    EVAL_SEED_START,
    TARGETS,
    assert_disjoint_seed_domains,
    ensure_safe_out_dir,
    evaluation_seeds,
    iter_evaluation_cells,
    load_frozen_calibration,
    make_red,
    matched_new_alert_evidence,
    run_matched_blue_episode,
    source_revision,
    write_json,
)
from experiment import save_csv
from policies import BLUE_POLICIES


def build_rows(*, calibration: dict, eval_count: int,
               smoke: bool) -> tuple[list[dict], list[dict]]:
    if smoke:
        qualities = (CALIBRATION_QUALITY,)
        targets = ('shared_service',)
        include_quiet = True
    else:
        qualities = EVIDENCE_QUALITIES
        targets = TARGETS
        include_quiet = True

    seeds = list(evaluation_seeds(eval_count))
    assert_disjoint_seed_domains(calibration['development_seeds'], seeds)

    rows: list[dict] = []
    fairness_checks = []
    for case, target, quality in iter_evaluation_cells(
            qualities=qualities, targets=targets, include_quiet=include_quiet):
        for seed in seeds:
            matched = run_matched_blue_episode(
                case=case, seed=seed, quality=quality, target=target,
                calibration=calibration,
            )
            schedules = [matched[name]['red_schedule'] for name in BLUE_POLICIES]
            workloads = [matched[name]['workload'] for name in BLUE_POLICIES]
            if schedules[0] != schedules[1] or schedules[1] != schedules[2]:
                raise RuntimeError('Red schedules diverged across Blue policies')
            if workloads[0] != workloads[1] or workloads[1] != workloads[2]:
                raise RuntimeError('Workloads diverged across Blue policies')
            alerts_ok = matched_new_alert_evidence(
                {name: matched[name]['trace'] for name in BLUE_POLICIES}
            )
            if not alerts_ok:
                raise RuntimeError('New-alert evidence diverged across Blue policies')
            fairness_checks.append({
                'case': case, 'target': target, 'quality': quality, 'seed': seed,
                'matched_red': True, 'matched_workload': True,
                'matched_new_alert_evidence': True,
            })
            for blue_name, payload in matched.items():
                row = {
                    'protocol': 'blue_policy_v2',
                    'case': case,
                    'target': target if target is not None else 'none',
                    'quality': quality,
                    'blue': blue_name,
                    'seed': seed,
                    'seed_band': 'evaluation',
                    'calibration_quality': calibration['calibration_quality'],
                    'frozen_thresholds': True,
                    'blue_parameters_json': json.dumps(payload['blue_kwargs'],
                                                       sort_keys=True),
                    'source_revision': source_revision(),
                    **payload['summary'],
                }
                rows.append(row)
    return rows, fairness_checks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibration', type=Path,
                        default=DEFAULT_OUT_DIR / 'calibration.json')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--evaluation-episodes', type=int, default=50,
                        help='Held-out evaluation seeds per cell (use --smoke for 2)')
    parser.add_argument('--smoke', action='store_true',
                        help='Tiny matrix: 2 eval seeds, shared_service, medium quality')
    parser.add_argument('--episodes-name', default='evaluation_episodes.csv')
    args = parser.parse_args()

    out_dir = ensure_safe_out_dir(args.out_dir)
    calibration = load_frozen_calibration(args.calibration)
    eval_count = 2 if args.smoke else args.evaluation_episodes
    mode = 'smoke' if args.smoke else 'evaluation'

    rows, fairness_checks = build_rows(
        calibration=calibration, eval_count=eval_count, smoke=args.smoke,
    )
    csv_path = out_dir / (f'smoke_{args.episodes_name}' if args.smoke
                          else args.episodes_name)
    save_csv(rows, csv_path)

    config = {
        'protocol': 'blue_policy_v2',
        'mode': mode,
        'calibration_path': str(args.calibration),
        'calibration_source_revision': calibration.get('source_revision'),
        'run_source_revision': source_revision(),
        'evaluation_seed_start': EVAL_SEED_START,
        'evaluation_episodes': eval_count,
        'evaluation_seeds': list(evaluation_seeds(eval_count)),
        'development_seeds_used_in_calibration': calibration['development_seeds'],
        'cases': list(ALL_CASES),
        'alert_cases': list(ALERT_CASES),
        'quiet_case': CASE_QUIET,
        'targets': list(TARGETS) if not args.smoke else ['shared_service'],
        'qualities': list(EVIDENCE_QUALITIES) if not args.smoke else [CALIBRATION_QUALITY],
        'blue_policies': list(BLUE_POLICIES),
        'thresholds_frozen_across_qualities': True,
        'fairness_rules': [
            'Identical TargetedScriptedRed schedule per case/target/seed',
            'Identical exogenous work attempts and task types',
            'Identical new-alert severity/corroboration/attribution noise',
            'Blue may diverge on restrictions and follow-up evidence afterward',
        ],
        'rows': len(rows),
        'output_csv': str(csv_path),
    }
    write_json(out_dir / ('smoke_experiment_config.json' if args.smoke
                          else 'experiment_config.json'), config)
    write_json(out_dir / ('smoke_fairness_checks.json' if args.smoke
                          else 'fairness_checks.json'), {
        'checks': fairness_checks,
        'all_matched': all(
            item['matched_red'] and item['matched_workload']
            and item['matched_new_alert_evidence']
            for item in fairness_checks
        ),
    })
    # Refresh seed list artifact without touching legacy outputs/.
    write_json(out_dir / 'seed_lists.json', {
        'development_seeds': calibration['development_seeds'],
        'evaluation_seeds': config['evaluation_seeds'],
        'evaluation_seed_start': EVAL_SEED_START,
        'source_revision': source_revision(),
        'mode': mode,
    })
    write_json(out_dir / 'source_revision.json', {
        'run_source_revision': source_revision(),
        'calibration_source_revision': calibration.get('source_revision'),
        'mode': mode,
    })

    print(f'Wrote {csv_path} ({len(rows)} rows, mode={mode}).')
    print('Fairness checks: matched Red, workloads, and new-alert evidence for every cell.')
    print('Simulator outputs only — not final study conclusions.')


if __name__ == '__main__':
    main()
