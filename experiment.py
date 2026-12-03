"""Reproducible local experiments (demo is not evidence of real-world efficacy)."""
from __future__ import annotations
import csv
from pathlib import Path
import statistics
from simcore import ALL_RED_ACTIONS, Environment
from agents import QLearningRed, ScriptedRed
from policies import BLUE_POLICIES


def run_episode(blue_name: str, red_agent, seed: int, quality: str = 'medium',
                criticality: str = 'ordinary', horizon: int = 25,
                reward_mode: str = 'disruption',
                blue_kwargs: dict | None = None) -> tuple[dict, list]:
    env = Environment(seed=seed, quality=quality, criticality=criticality,
                      horizon=horizon)
    blue = BLUE_POLICIES[blue_name](**(blue_kwargs or {}))
    # Optional per-episode reset for wrappers such as ActionBudgetRed.
    reset = getattr(red_agent, 'reset_episode', None)
    if callable(reset):
        reset()
    obs = env.initial_red_observation()
    for t in range(horizon):
        action = red_agent.act(obs, t)
        next_obs, environment_reward, done, details = env.step(action, blue)
        # A conventional attacker learns from OWN genuine attack progress,
        # not from losses in green workers' tasks.
        if reward_mode == 'conventional':
            # Avoid target-change artifacts: inspect the Red-owned progress
            # from the trace, using previous trace only for same target.
            if action[0] == 'attack':
                old_progress = 0
                if len(env.metrics.trajectory) >= 2:
                    old_progress = env.metrics.trajectory[-2]['attack_progress'].get(action[1], 0)
                new_progress = details['attack_progress'][action[1]]
                progressed = new_progress > old_progress
                reward = -0.05 + (0.8 if progressed else 0.0)
                if progressed and new_progress == 2:
                    reward += 3.0
            else:
                reward = -0.05 if action[0] != 'wait' else 0.0
        else:
            reward = environment_reward
        # Support ActionBudgetRed wrappers: forward training updates to the
        # inner QLearningRed without exposing Blue work-loss to Red.
        if getattr(red_agent, 'training', False):
            red_agent.update(obs, action, reward, next_obs, done)
        obs = next_obs
        if done:
            break
    return env.metrics.summary(), env.metrics.trajectory


def train_red(blue_name: str, training_seed: int, episodes: int = 600,
              quality: str = 'medium', reward_mode: str = 'disruption',
              blue_kwargs: dict | None = None,
              action_mode: str = 'mixed') -> QLearningRed:
    if action_mode not in ('mixed', 'provocation_only'):
        raise ValueError(f'Unknown Red action mode: {action_mode}')
    if action_mode == 'provocation_only' and reward_mode != 'disruption':
        raise ValueError('Provocation-only Red requires the disruption reward')
    allowed_actions = (None if action_mode == 'mixed' else
                       tuple(action for action in ALL_RED_ACTIONS
                             if action[0] != 'attack'))
    agent = QLearningRed(seed=training_seed, allowed_actions=allowed_actions)
    for j in range(episodes):
        # Separate train/evaluation seed domains.
        train_episode_seed = 10_000_000 + training_seed * 100_000 + j
        run_episode(blue_name, agent, train_episode_seed,
                    quality=quality, reward_mode=reward_mode,
                    blue_kwargs=blue_kwargs)
        # Linear exploration decay, with a small exploration floor.
        agent.epsilon = max(0.04, 0.30 * (1 - j / max(1, episodes)))
    agent.freeze()
    return agent


def evaluate(blue_name: str, red_agent, *, seeds: range,
             quality: str = 'medium', criticality: str = 'ordinary',
             blue_kwargs: dict | None = None) -> list[dict]:
    results = []
    for seed in seeds:
        metrics, _ = run_episode(blue_name, red_agent, seed, quality,
                                 criticality, blue_kwargs=blue_kwargs)
        results.append({'blue': blue_name, 'red': type(red_agent).__name__,
                        'quality': quality, 'criticality': criticality,
                        'seed': seed, **metrics})
    return results


def compact_mean(rows: list[dict], column: str) -> float:
    return round(statistics.mean(x[column] for x in rows), 3)


def save_csv(rows: list[dict], path: str | Path) -> None:
    if not rows:
        return
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
