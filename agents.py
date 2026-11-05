"""Scripted baseline and model-free tabular Q-learning Red agent."""
from __future__ import annotations
from collections import defaultdict
import random
from simcore import ALL_RED_ACTIONS, RedObservation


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


class QLearningRed:
    """No hidden-state fields; state keys use RedObservation only."""
    def __init__(self, seed: int, alpha: float = 0.16, gamma: float = 0.93,
                 epsilon: float = 0.30):
        self.rng = random.Random(seed)
        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.q = defaultdict(lambda: [0.0] * len(ALL_RED_ACTIONS))
        self.training = True

    def act(self, obs: RedObservation, t: int) -> tuple[str, str]:
        values = (self.q[obs.state_key()] if self.training else
                  self.q.get(obs.state_key(), [0.0] * len(ALL_RED_ACTIONS)))
        if self.training and self.rng.random() < self.epsilon:
            idx = self.rng.randrange(len(values))
        else:
            max_q = max(values)
            # Deterministic tie-breaking to keep evaluation reproducible.
            idx = next(i for i, val in enumerate(values) if val == max_q)
        return ALL_RED_ACTIONS[idx]

    def update(self, old: RedObservation, action: tuple[str, str],
               reward: float, new: RedObservation, done: bool) -> None:
        i = ALL_RED_ACTIONS.index(action)
        current = self.q[old.state_key()][i]
        bootstrapped = 0.0 if done else self.gamma * max(self.q[new.state_key()])
        self.q[old.state_key()][i] = current + self.alpha * (reward + bootstrapped - current)

    def freeze(self) -> None:
        self.training = False
        self.epsilon = 0.0

    def qtable_stats(self) -> dict:
        return {'observed_states': len(self.q),
                'state_action_entries': len(self.q) * len(ALL_RED_ACTIONS)}
