"""Fair Blue-policy comparison protocol (Stage 3 research harness).

This module defines seed domains, experimental cases, and matched-run helpers.
It does not invent study conclusions: callers write smoke or evaluation outputs
under a dedicated directory such as outputs/blue_policy_v2/.

Seed domains are disjoint by construction:
  development/calibration  →  [DEV_SEED_START, ...)
  final evaluation         →  [EVAL_SEED_START, ...)
  Red training (reserved)  →  10_000_000 + training_seed * 100_000 + episode
                              (see experiment.train_red)

Calibration must never consume evaluation seeds. Evaluation must load only a
frozen calibration artifact produced on development seeds.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Iterable, Optional

from agents import TargetedScriptedRed
from experiment import run_episode
from policies import BLUE_POLICIES
from simcore import TARGETS

# --- Disjoint seed bands (Stage 3). Do not overlap these ranges. ---
DEV_SEED_START = 30_000
EVAL_SEED_START = 70_000
# Reserved marker for documentation / overlap checks with experiment.train_red.
RED_TRAIN_SEED_FLOOR = 10_000_000

DEFAULT_OUT_DIR = Path('outputs/blue_policy_v2')
PROTECTED_OUTPUT_PATHS = (
    Path('outputs/results_summary.md'),
    Path('outputs/results_summary.csv'),
    Path('outputs/seeded_episodes.csv'),
)

CASE_QUIET = 'quiet_work'
CASE_PROVOCATION = 'provocation'
CASE_GENUINE = 'genuine'
ALERT_CASES = (CASE_PROVOCATION, CASE_GENUINE)
ALL_CASES = (CASE_QUIET, CASE_PROVOCATION, CASE_GENUINE)
EVIDENCE_QUALITIES = ('low', 'medium', 'high')
# Thresholds are selected on this quality, then frozen for all qualities.
CALIBRATION_QUALITY = 'medium'
DEFAULT_TARGET_CONTAINMENT = 0.85


def seed_range(start: int, count: int) -> range:
    if count < 0:
        raise ValueError('seed count must be non-negative')
    return range(start, start + count)


def development_seeds(count: int) -> range:
    return seed_range(DEV_SEED_START, count)


def evaluation_seeds(count: int) -> range:
    return seed_range(EVAL_SEED_START, count)


def assert_disjoint_seed_domains(dev: Iterable[int], eval_seeds: Iterable[int],
                                 train_markers: Iterable[int] = ()) -> None:
    """Fail loudly if development / evaluation / training seed sets overlap."""
    dev_set = set(dev)
    eval_set = set(eval_seeds)
    train_set = set(train_markers)
    if dev_set & eval_set:
        raise ValueError('Development and evaluation seeds must be disjoint')
    if dev_set & train_set or eval_set & train_set:
        raise ValueError('Training markers must be disjoint from dev/eval seeds')
    if any(seed >= RED_TRAIN_SEED_FLOOR for seed in dev_set | eval_set):
        raise ValueError('Dev/eval seeds must stay below the Red-training floor')
    if any(seed < EVAL_SEED_START for seed in eval_set):
        raise ValueError('Evaluation seeds must start at EVAL_SEED_START or above')
    if any(seed >= EVAL_SEED_START for seed in dev_set):
        raise ValueError('Development seeds must stay below EVAL_SEED_START')


def source_revision() -> str:
    try:
        return subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return 'unknown'


def ensure_safe_out_dir(out_dir: Path) -> Path:
    """Create out_dir; refuse paths that would overwrite protected legacy results."""
    resolved = out_dir.resolve()
    for protected in PROTECTED_OUTPUT_PATHS:
        if resolved == protected.resolve():
            raise ValueError(
                f'Refusing to write to protected legacy result path: {protected}'
            )
        if resolved == protected.resolve().parent and out_dir.name == protected.name:
            raise ValueError(f'Refusing protected output name under outputs/: {protected.name}')
    # Also refuse writing files that collide with protected basenames if out_dir
    # is exactly outputs/ (caller must use a subdirectory such as blue_policy_v2).
    if resolved == Path('outputs').resolve():
        raise ValueError('Use a subdirectory under outputs/ (e.g. outputs/blue_policy_v2)')
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def make_red(case: str, target: Optional[str] = None) -> TargetedScriptedRed:
    if case == CASE_QUIET:
        return TargetedScriptedRed('no_red')
    if case == CASE_PROVOCATION:
        return TargetedScriptedRed('provocation', target=target or 'shared_service')
    if case == CASE_GENUINE:
        return TargetedScriptedRed('genuine', target=target or 'shared_service')
    raise ValueError(f'Unknown case: {case}')


def iter_evaluation_cells(*, qualities: Iterable[str] = EVIDENCE_QUALITIES,
                          targets: Iterable[str] = TARGETS,
                          include_quiet: bool = True):
    """Yield (case, target, quality) cells for the Stage 3 matrix."""
    if include_quiet:
        # Quiet work has no alert; quality is recorded for bookkeeping only.
        yield CASE_QUIET, None, CALIBRATION_QUALITY
    for case in ALERT_CASES:
        for target in targets:
            for quality in qualities:
                yield case, target, quality


def candidates(policy: str):
    """Pedagogical threshold grid (synthetic; not enterprise-tuned)."""
    for threshold in [0.40, 0.46, 0.52, 0.58, 0.64, 0.70, 0.76, 0.82]:
        if policy == 'immediate':
            yield {'threshold': threshold}
        elif policy == 'gather':
            yield {'low': max(0.0, threshold - 0.18),
                   'high': min(1.0, threshold + 0.19),
                   'secondary_threshold': min(1.0, threshold + 0.02)}
        elif policy == 'staged':
            for repeat_count in (0, 1, 2):
                yield {'low': max(0.0, threshold - 0.16),
                       'high': min(1.0, threshold + 0.13),
                       'repetition_required': repeat_count}


def new_alert_fingerprint(turn: dict) -> tuple:
    """Sensor fields for newly generated alerts (follow-ups may diverge)."""
    return (
        turn['alert_kind'],
        turn['severity'],
        turn['corroboration'],
        turn['evidence_target'],
        turn['repeated_alerts'],
        turn['red_kind'],
        turn['red_target'],
    )


def workload_fingerprint(trace: list[dict]) -> list[list[tuple]]:
    return [
        [(event['worker'], event['attempted'], event['task_type'])
         for event in turn['work_events']]
        for turn in trace
    ]


def red_schedule_fingerprint(trace: list[dict]) -> list[tuple[str, str]]:
    return [(turn['red_kind'], turn['red_target']) for turn in trace]


def matched_new_alert_evidence(traces: dict[str, list[dict]]) -> bool:
    """True if every policy saw the same new-alert noise on matching Red turns."""
    policies = list(traces)
    if not policies:
        return True
    reference = traces[policies[0]]
    for name in policies[1:]:
        other = traces[name]
        if len(other) != len(reference):
            return False
        for left, right in zip(reference, other):
            if left['alert_kind'] != 'new_alert' and right['alert_kind'] != 'new_alert':
                continue
            if left['alert_kind'] == 'new_alert' or right['alert_kind'] == 'new_alert':
                if new_alert_fingerprint(left) != new_alert_fingerprint(right):
                    return False
    return True


def run_matched_blue_episode(*, case: str, seed: int, quality: str,
                             target: Optional[str] = None,
                             calibration: dict | None = None,
                             horizon: int = 25) -> dict[str, dict]:
    """Run the same case/seed under all Blue policies; return per-policy payloads."""
    red = make_red(case, target)
    results = {}
    # Accept either a full frozen artifact ({'policies': {...}}) or a bare
    # {policy: {'parameters': ...}} mapping used in unit tests.
    policy_block = None
    if calibration is not None:
        policy_block = calibration.get('policies', calibration)
    for blue_name in BLUE_POLICIES:
        kwargs = {}
        if policy_block is not None:
            kwargs = policy_block[blue_name]['parameters']
        summary, trace = run_episode(blue_name, red, seed, quality=quality,
                                     horizon=horizon, blue_kwargs=kwargs)
        results[blue_name] = {
            'summary': summary,
            'trace': trace,
            'red_schedule': red_schedule_fingerprint(trace),
            'workload': workload_fingerprint(trace),
            'blue_kwargs': dict(kwargs),
        }
    return results


def load_frozen_calibration(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not data.get('frozen'):
        raise ValueError(f'Calibration is not frozen: {path}')
    if data.get('protocol') != 'blue_policy_v2':
        raise ValueError(f'Unexpected calibration protocol in {path}')
    dev = data.get('development_seeds') or []
    eval_meta = data.get('evaluation_seed_start')
    if eval_meta is None or eval_meta != EVAL_SEED_START:
        raise ValueError('Calibration must record evaluation_seed_start=EVAL_SEED_START')
    if any(seed >= EVAL_SEED_START for seed in dev):
        raise ValueError('Frozen calibration illegally used evaluation seeds')
    for policy in BLUE_POLICIES:
        if policy not in data.get('policies', {}):
            raise ValueError(f'Calibration missing policy {policy}')
    return data


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
