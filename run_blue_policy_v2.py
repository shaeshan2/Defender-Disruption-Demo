"""Stage 3/4 fair Blue-policy evaluation matrix (scripted Red only).

Requires a frozen calibration from calibrate_blue_policy_v2.py. Writes only
under --out-dir (default outputs/blue_policy_v2/). Never overwrites legacy
outputs/results_summary.md or outputs/seeded_episodes.csv.

Use --smoke for a tiny matrix; Stage 4 uses --evaluation-episodes 500.
"""
from __future__ import annotations

import argparse
import csv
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
    matched_new_alert_evidence,
    run_matched_blue_episode,
    source_revision,
    write_json,
)
from policies import BLUE_POLICIES


def expected_row_count(eval_count: int, smoke: bool) -> int:
    """Quiet (1 cell) + alert cases×targets×qualities, each × seeds × 3 Blues."""
    if smoke:
        cells = 1 + 2  # quiet + provocation/genuine at shared_service/medium
    else:
        cells = 1 + len(ALERT_CASES) * len(TARGETS) * len(EVIDENCE_QUALITIES)
    return cells * eval_count * len(BLUE_POLICIES)


def iter_episode_rows(*, calibration: dict, eval_count: int, smoke: bool):
    """Yield episode rows while verifying matched fairness per unit."""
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
    revision = source_revision()
    cells = list(iter_evaluation_cells(
        qualities=qualities, targets=targets, include_quiet=include_quiet))
    total_units = len(cells) * len(seeds)
    matched_units = 0
    for cell_index, (case, target, quality) in enumerate(cells):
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
            matched_units += 1
            if matched_units % 500 == 0 or matched_units == total_units:
                print(f'  matched units {matched_units}/{total_units} '
                      f'(cell {cell_index + 1}/{len(cells)}, seed={seed})',
                      flush=True)
            for blue_name, payload in matched.items():
                summary = payload['summary']
                if summary['attack_attempts'] == 0 and \
                        summary['containment_given_attack'] is not None:
                    raise RuntimeError('Containment defined without attack attempts')
                yield {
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
                    'source_revision': revision,
                    **summary,
                }
            # Drop traces promptly after the unit is written.
            del matched
    yield {'_fairness_summary': {
        'matched_units_checked': matched_units,
        'all_matched_red': True,
        'all_matched_workload': True,
        'all_matched_new_alert_evidence': True,
        'note': 'Every matched unit verified; per-unit dump omitted for large runs.',
    }}


def stream_csv(path: Path, row_iter) -> tuple[int, dict]:
    """Write rows to CSV as they are produced; return count and fairness summary."""
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = None
    count = 0
    fairness_summary = None
    with path.open('w', newline='', encoding='utf-8') as handle:
        for item in row_iter:
            if '_fairness_summary' in item:
                fairness_summary = item['_fairness_summary']
                continue
            if writer is None:
                writer = csv.DictWriter(handle, fieldnames=list(item.keys()))
                writer.writeheader()
            writer.writerow(item)
            count += 1
    if fairness_summary is None:
        raise RuntimeError('Fairness summary missing from evaluation stream')
    return count, fairness_summary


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

    expected = expected_row_count(eval_count, args.smoke)
    csv_path = out_dir / (f'smoke_{args.episodes_name}' if args.smoke
                          else args.episodes_name)
    print(f'Running {mode}: expected episode rows={expected}', flush=True)
    count, fairness_summary = stream_csv(
        csv_path,
        iter_episode_rows(calibration=calibration, eval_count=eval_count,
                          smoke=args.smoke),
    )
    if count != expected:
        raise SystemExit(f'Row count mismatch: expected {expected}, got {count}')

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
        'expected_rows': expected,
        'rows': count,
        'output_csv': str(csv_path),
    }
    write_json(out_dir / ('smoke_experiment_config.json' if args.smoke
                          else 'experiment_config.json'), config)
    write_json(out_dir / ('smoke_fairness_checks.json' if args.smoke
                          else 'fairness_checks.json'), fairness_summary)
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

    print(f'Wrote {csv_path} ({count} rows, mode={mode}).', flush=True)
    print('Fairness checks passed for every matched unit.', flush=True)
    print('Simulator outputs only — not final study conclusions.', flush=True)


if __name__ == '__main__':
    main()
