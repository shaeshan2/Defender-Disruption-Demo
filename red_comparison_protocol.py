"""Stage 5: fair scripted vs Q-learning Red comparison protocol.

Families
--------
provocation : actions = wait + probe/provoke × {alice,bob,shared_service}
              max non-wait actions = 17 (matches single-target provoke scripts)
mixed       : actions = full ALL_RED_ACTIONS
              max non-wait actions = 19 (matches classic mixed script cadence)

Scripted plans are fixed constants before evaluation. Learned Red uses the
same allowed action set and the same non-wait budget wrapper.

Seed bands (disjoint from Stage 3/4 Blue evaluation at 70_000+):
  Stage 5 evaluation → [RED_CMP_EVAL_START, ...)
  Red training        → 10_000_000 + training_seed * 100_000 + episode
                        (experiment.train_red)

Red never observes private Blue work-loss; rewards remain RedObservation-based.
"""
from __future__ import annotations

from typing import Iterable, Optional

from simcore import ALL_RED_ACTIONS, TARGETS

HORIZON = 25
PROVOCATION_MAX_NON_WAIT = 17
MIXED_MAX_NON_WAIT = 19

# Held-out evaluation for Stage 5 only (does not reuse Stage 4's 70_000 band).
RED_CMP_EVAL_START = 80_000
RED_TRAIN_SEED_FLOOR = 10_000_000

FAMILY_PROVOCATION = 'provocation'
FAMILY_MIXED = 'mixed'

PROVOCATION_ACTIONS = (('wait', 'none'),) + tuple(
    (kind, target) for kind in ('probe', 'provoke') for target in TARGETS
)
assert len(PROVOCATION_ACTIONS) == 7
assert ('attack', 'shared_service') not in PROVOCATION_ACTIONS


def provocation_allowed_actions() -> tuple[tuple[str, str], ...]:
    return PROVOCATION_ACTIONS


def mixed_allowed_actions() -> tuple[tuple[str, str], ...]:
    return ALL_RED_ACTIONS


def count_non_wait(schedule: Iterable[tuple[str, str]]) -> int:
    return sum(1 for kind, _ in schedule if kind != 'wait')


def build_single_target_provoke_plan(target: str) -> tuple[tuple[str, str], ...]:
    if target not in TARGETS:
        raise ValueError(target)
    plan = tuple(
        ('provoke', target) if t % 3 != 2 else ('wait', 'none')
        for t in range(HORIZON)
    )
    if count_non_wait(plan) != PROVOCATION_MAX_NON_WAIT:
        raise RuntimeError('Unexpected provocation non-wait count')
    return plan


def build_mixed_target_provoke_plan() -> tuple[tuple[str, str], ...]:
    """Fixed round-robin provoke across Alice/Bob/shared with the same wait cadence."""
    cycle = list(TARGETS)
    idx = 0
    steps = []
    for t in range(HORIZON):
        if t % 3 == 2:
            steps.append(('wait', 'none'))
        else:
            steps.append(('provoke', cycle[idx % 3]))
            idx += 1
    plan = tuple(steps)
    if count_non_wait(plan) != PROVOCATION_MAX_NON_WAIT:
        raise RuntimeError('Unexpected mixed-provoke non-wait count')
    return plan


def build_single_target_genuine_plan(target: str) -> tuple[tuple[str, str], ...]:
    if target not in TARGETS:
        raise ValueError(target)
    return tuple(
        ('attack', target) if t < 9 else ('wait', 'none')
        for t in range(HORIZON)
    )


def build_classic_mixed_plan() -> tuple[tuple[str, str], ...]:
    actions = (
        ('probe', 'bob'),
        ('provoke', 'shared_service'),
        ('attack', 'shared_service'),
        ('wait', 'none'),
    )
    plan = tuple(actions[t % 4] for t in range(HORIZON))
    if count_non_wait(plan) != MIXED_MAX_NON_WAIT:
        raise RuntimeError('Unexpected classic mixed non-wait count')
    return plan


# Frozen before evaluation — do not alter after Stage 5 starts.
SCRIPTED_PLANS: dict[str, tuple[tuple[str, str], ...]] = {
    'scripted_provoke_alice': build_single_target_provoke_plan('alice'),
    'scripted_provoke_bob': build_single_target_provoke_plan('bob'),
    'scripted_provoke_shared_service': build_single_target_provoke_plan('shared_service'),
    'scripted_provoke_mixed_targets': build_mixed_target_provoke_plan(),
    'scripted_genuine_alice': build_single_target_genuine_plan('alice'),
    'scripted_genuine_bob': build_single_target_genuine_plan('bob'),
    'scripted_genuine_shared_service': build_single_target_genuine_plan('shared_service'),
    'scripted_mixed_classic': build_classic_mixed_plan(),
}


def plan_family(plan_name: str) -> str:
    if plan_name.startswith('scripted_provoke'):
        return FAMILY_PROVOCATION
    if plan_name.startswith('scripted_genuine') or plan_name == 'scripted_mixed_classic':
        return FAMILY_MIXED
    raise ValueError(plan_name)


def family_max_non_wait(family: str) -> int:
    if family == FAMILY_PROVOCATION:
        return PROVOCATION_MAX_NON_WAIT
    if family == FAMILY_MIXED:
        return MIXED_MAX_NON_WAIT
    raise ValueError(family)


def family_allowed_actions(family: str) -> tuple[tuple[str, str], ...]:
    if family == FAMILY_PROVOCATION:
        return provocation_allowed_actions()
    if family == FAMILY_MIXED:
        return mixed_allowed_actions()
    raise ValueError(family)


def red_cmp_evaluation_seeds(count: int) -> range:
    return range(RED_CMP_EVAL_START, RED_CMP_EVAL_START + count)


def assert_stage5_seed_disjoint(eval_seeds: Iterable[int],
                                stage4_eval_start: int = 70_000,
                                stage4_eval_count: int = 500) -> None:
    stage4 = set(range(stage4_eval_start, stage4_eval_start + stage4_eval_count))
    overlap = stage4 & set(eval_seeds)
    if overlap:
        raise ValueError(f'Stage 5 eval seeds overlap Stage 4 band: {sorted(overlap)[:5]}...')
    if any(seed >= RED_TRAIN_SEED_FLOOR for seed in eval_seeds):
        raise ValueError('Stage 5 eval seeds must stay below Red-training floor')


def action_histogram(trace: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for turn in trace:
        key = f"{turn['red_kind']}:{turn['red_target']}"
        counts[key] = counts.get(key, 0) + 1
    return counts


def non_wait_count_from_trace(trace: list[dict]) -> int:
    return sum(1 for turn in trace if turn['red_kind'] != 'wait')
