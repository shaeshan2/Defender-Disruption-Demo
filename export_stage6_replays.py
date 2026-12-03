"""Stage 6: export two locked-seed researcher replays under outputs/blue_policy_v2/.

Illustration seeds were chosen and recorded BEFORE inspecting episode outcomes:
  provocation → seed 70123, target shared_service, quality medium
  genuine     → seed 70456, target shared_service, quality medium

Uses frozen Blue calibration and TargetedScriptedRed so all three Blues see the
same Red schedule and matched initial new-alert evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agents import TargetedScriptedRed
from blue_policy_protocol import (
    DEFAULT_OUT_DIR,
    ensure_safe_out_dir,
    load_frozen_calibration,
    matched_new_alert_evidence,
    red_schedule_fingerprint,
    source_revision,
    workload_fingerprint,
    write_json,
)
from experiment import run_episode
from policies import BLUE_POLICIES

# Locked a priori for Stage 6 illustration (do not retune after looking at outcomes).
ILLUSTRATION_SEEDS = {
    'provocation': {
        'seed': 70123,
        'target': 'shared_service',
        'quality': 'medium',
        'red_mode': 'scripted-provocation-shared_service',
        'scenario': 'provocation',
        'filename': 'replay_provocation_seed70123.json',
    },
    'genuine': {
        'seed': 70456,
        'target': 'shared_service',
        'quality': 'medium',
        'red_mode': 'scripted-genuine-shared_service',
        'scenario': 'genuine',
        'filename': 'replay_genuine_seed70456.json',
    },
}

POLICY_ORDER = ('immediate', 'gather', 'staged')


def export_locked_replay(case: str, calibration: dict) -> dict:
    spec = ILLUSTRATION_SEEDS[case]
    red = TargetedScriptedRed(spec['scenario'], target=spec['target'])
    runs = {}
    for blue_name in POLICY_ORDER:
        kwargs = calibration['policies'][blue_name]['parameters']
        metrics, turns = run_episode(
            blue_name, red, spec['seed'], quality=spec['quality'],
            blue_kwargs=kwargs,
        )
        runs[blue_name] = {
            'policy_parameters': kwargs,
            'metrics': metrics,
            'turns': turns,
        }

    schedules = [red_schedule_fingerprint(runs[name]['turns']) for name in POLICY_ORDER]
    workloads = [workload_fingerprint(runs[name]['turns']) for name in POLICY_ORDER]
    if schedules[0] != schedules[1] or schedules[1] != schedules[2]:
        raise RuntimeError(f'Red schedules diverged for {case}')
    if workloads[0] != workloads[1] or workloads[1] != workloads[2]:
        raise RuntimeError(f'Workloads diverged for {case}')
    if not matched_new_alert_evidence({name: runs[name]['turns'] for name in POLICY_ORDER}):
        raise RuntimeError(f'New-alert evidence diverged for {case}')

    if case == 'provocation':
        for name in POLICY_ORDER:
            if runs[name]['metrics']['attack_attempts'] != 0:
                raise RuntimeError('Provocation replay must have zero attack attempts')
            if runs[name]['metrics']['compromise_events'] != 0:
                raise RuntimeError('Provocation replay must have zero compromises')

    return {
        'schema_version': 1,
        'kind': 'synthetic_researcher_replay',
        'metadata': {
            'stage': 6,
            'case': case,
            'red_mode': spec['red_mode'],
            'quality': spec['quality'],
            'evaluation_seed': spec['seed'],
            'target': spec['target'],
            'seed_locked_before_outcome_inspection': True,
            'training_seed': None,
            'training_episodes': None,
            'policy_order': list(POLICY_ORDER),
            'comparison_note': (
                'Scripted Red action sequence and exogenous work schedule are identical '
                'across Immediate, Gather, and Staged; new-alert noise matches; Blue may '
                'diverge on restrictions and follow-ups afterward.'
            ),
            'source_revision': source_revision(),
            'calibration_path': 'outputs/blue_policy_v2/calibration.json',
        },
        'runs': {name: runs[name] for name in POLICY_ORDER},
        'fairness': {
            'matched_red_schedule': True,
            'matched_workload': True,
            'matched_new_alert_evidence': True,
        },
    }


def reconcile_replay(replay: dict) -> list[str]:
    """Return human-readable reconciliation notes; raise on hard failures."""
    notes = []
    for name, run in replay['runs'].items():
        metrics = run['metrics']
        turns = run['turns']
        attempted = sum(
            1 for turn in turns for event in turn['work_events'] if event['attempted']
        )
        blue_loss = sum(
            1 for turn in turns for event in turn['work_events']
            if event.get('outcome') == 'blue_loss'
        )
        red_loss = sum(
            1 for turn in turns for event in turn['work_events']
            if event.get('outcome') == 'red_loss'
        )
        overlap = sum(
            1 for turn in turns for event in turn['work_events']
            if event.get('outcome') == 'overlap'
        )
        success = sum(
            1 for turn in turns for event in turn['work_events']
            if event.get('outcome') == 'success'
        )
        if attempted != metrics['attempted_work']:
            raise RuntimeError(f'{name}: attempted work mismatch')
        if blue_loss != metrics['blue_lost_work']:
            raise RuntimeError(f'{name}: blue loss mismatch')
        if red_loss != metrics['red_lost_work']:
            raise RuntimeError(f'{name}: red loss mismatch')
        if overlap != metrics['overlap_work']:
            raise RuntimeError(f'{name}: overlap mismatch')
        if success != metrics.get('successful_work', success):
            raise RuntimeError(f'{name}: success mismatch')
        notes.append(
            f"{name}: attempted={attempted}, blue_loss={blue_loss}, "
            f"red_loss={red_loss}, overlap={overlap}, success={success}, "
            f"blocks={metrics['blocks']}, restrictions={metrics['restrictions']}"
        )
    return notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibration', type=Path,
                        default=DEFAULT_OUT_DIR / 'calibration.json')
    parser.add_argument('--out-dir', type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument('--viewer-dir', type=Path, default=Path('viewer'))
    args = parser.parse_args()

    out_dir = ensure_safe_out_dir(args.out_dir)
    calibration = load_frozen_calibration(args.calibration)

    # Record locked seeds before exporting outcomes.
    write_json(out_dir / 'stage6_illustration_seeds.json', {
        'locked_before_outcome_inspection': True,
        'seeds': ILLUSTRATION_SEEDS,
        'source_revision': source_revision(),
        'note': (
            'Seeds were fixed in export_stage6_replays.ILLUSTRATION_SEEDS prior to '
            'generating replay trajectories for Stage 6.'
        ),
    })

    manifests = {}
    for case in ('provocation', 'genuine'):
        replay = export_locked_replay(case, calibration)
        notes = reconcile_replay(replay)
        path = out_dir / ILLUSTRATION_SEEDS[case]['filename']
        path.write_text(json.dumps(replay, indent=2) + '\n', encoding='utf-8')
        # Also place copies the viewer can open conveniently.
        viewer_name = ('replay.json' if case == 'provocation'
                       else 'replay_genuine.json')
        viewer_path = args.viewer_dir / viewer_name
        viewer_path.write_text(json.dumps(replay, indent=2) + '\n', encoding='utf-8')
        manifests[case] = {
            'path': str(path),
            'viewer_path': str(viewer_path),
            'seed': ILLUSTRATION_SEEDS[case]['seed'],
            'reconciliation': notes,
            'fairness': replay['fairness'],
        }
        print(f'Wrote {path}')
        for note in notes:
            print(' ', note)

    write_json(out_dir / 'stage6_replay_manifest.json', {
        'protocol': 'stage6_replays',
        'source_revision': source_revision(),
        'replays': manifests,
    })
    print('Stage 6 replays exported with locked seeds and reconciliation OK.')


if __name__ == '__main__':
    main()
