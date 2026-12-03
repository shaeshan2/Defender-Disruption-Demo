"""Scripted baseline and model-free tabular Q-learning Red agent."""
from __future__ import annotations
from collections import defaultdict
import random
from simcore import ALL_RED_ACTIONS, TARGETS, RedObservation


class ScriptedRed:
    """Transparent fixed baselines: genuine, provocation, mixed, or no-red."""
    def __init__(self, scenario: str = 'mixed'):
        if scenario not in ('genuine', 'provocation', 'mixed', 'no_red'):
            raise ValueError(scenario)
        self.scenario = scenario

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        if self.scenario == 'no_red':
            return 'wait', 'none'
        if self.scenario == 'genuine':
            return ('attack', 'shared_service') if t < 9 else ('wait', 'none')
        if self.scenario == 'provocation':
            return ('provoke', 'shared_service') if t % 3 != 2 else ('wait', 'none')
        actions = (('probe', 'bob'), ('provoke', 'shared_service'),
                   ('attack', 'shared_service'), ('wait', 'none'))
        return actions[t % len(actions)]


class TargetedScriptedRed:
    """Fixed Red schedules for fair Blue-policy comparisons on one target.

    Timing mirrors ScriptedRed baselines; only the resource label changes so
    Alice / Bob / shared_service matrices stay comparable.
    """

    def __init__(self, scenario: str, target: str = 'shared_service'):
        if scenario not in ('genuine', 'provocation', 'no_red'):
            raise ValueError(scenario)
        if scenario == 'no_red':
            self.target = 'none'
        else:
            if target not in TARGETS:
                raise ValueError(f'Unknown target: {target}')
            self.target = target
        self.scenario = scenario

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        if self.scenario == 'no_red':
            return 'wait', 'none'
        if self.scenario == 'genuine':
            return ('attack', self.target) if t < 9 else ('wait', 'none')
        return ('provoke', self.target) if t % 3 != 2 else ('wait', 'none')


class FixedScheduleRed:
    """Plays a predetermined (kind, target) schedule; ignores observations."""

    def __init__(self, schedule: tuple[tuple[str, str], ...], name: str = 'fixed'):
        if not schedule:
            raise ValueError('schedule must be non-empty')
        self.schedule = tuple(schedule)
        self.name = name

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        if t < 0 or t >= len(self.schedule):
            raise IndexError(f'schedule index out of range: t={t}')
        return self.schedule[t]


class ActionBudgetRed:
    """Forces WAIT after max_non_wait non-wait actions in the current episode.

    Used so scripted and learned Red share the same non-wait budget. When the
    budget is exhausted the inner policy is not consulted.
    """

    def __init__(self, inner, max_non_wait: int):
        if max_non_wait < 0:
            raise ValueError('max_non_wait must be non-negative')
        self.inner = inner
        self.max_non_wait = max_non_wait
        self.non_wait_used = 0

    def reset_episode(self) -> None:
        self.non_wait_used = 0

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        if self.non_wait_used >= self.max_non_wait:
            return 'wait', 'none'
        action = self.inner.act(obs, t)
        if action[0] != 'wait':
            self.non_wait_used += 1
        return action

    def __getattr__(self, name: str):
        return getattr(self.inner, name)


class QLearningRed:
    """No hidden-state fields; state keys use RedObservation only."""
    def __init__(self, seed: int, alpha: float = 0.16, gamma: float = 0.93,
                 epsilon: float = 0.30,
                 allowed_actions: tuple[tuple[str, str], ...] | None = None):
        self.rng = random.Random(seed)
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.actions = (ALL_RED_ACTIONS if allowed_actions is None
                        else tuple(allowed_actions))
        if (not self.actions or len(set(self.actions)) != len(self.actions)
                or any(action not in ALL_RED_ACTIONS for action in self.actions)):
            raise ValueError('allowed_actions must be distinct valid Red actions')
        self.action_index = {action: i for i, action in enumerate(self.actions)}
        self.q = defaultdict(lambda: [0.0] * len(self.actions))
        self.training = True

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        values = (self.q[obs.state_key()] if self.training else
                  self.q.get(obs.state_key(), [0.0] * len(self.actions)))
        if self.training and self.rng.random() < self.epsilon:
            idx = self.rng.randrange(len(values))
        else:
            max_q = max(values)
            # Deterministic tie-breaking to keep evaluation reproducible.
            idx = next(i for i, val in enumerate(values) if val == max_q)
        return self.actions[idx]

    def update(self, old: RedObservation, action: tuple[str, str],
               reward: float, new: RedObservation, done: bool) -> None:
        i = self.action_index[action]
        current = self.q[old.state_key()][i]
        bootstrapped = 0.0 if done else self.gamma * max(self.q[new.state_key()])
        self.q[old.state_key()][i] = current + self.alpha * (reward + bootstrapped - current)

    def freeze(self) -> None:
        self.training = False
        self.epsilon = 0.0

    def qtable_stats(self) -> dict:
        return {'observed_states': len(self.q),
                'state_action_entries': len(self.q) * len(self.actions)}
