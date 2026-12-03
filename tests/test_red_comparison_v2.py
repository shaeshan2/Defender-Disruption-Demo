"""Stage 5 fairness checks for scripted vs learned Red comparison."""
from __future__ import annotations

import unittest

from agents import ActionBudgetRed, FixedScheduleRed, QLearningRed
from experiment import run_episode
from red_comparison_protocol import (
    FAMILY_MIXED,
    FAMILY_PROVOCATION,
    HORIZON,
    MIXED_MAX_NON_WAIT,
    PROVOCATION_MAX_NON_WAIT,
    SCRIPTED_PLANS,
    assert_stage5_seed_disjoint,
    count_non_wait,
    family_allowed_actions,
    family_max_non_wait,
    non_wait_count_from_trace,
    plan_family,
    provocation_allowed_actions,
    red_cmp_evaluation_seeds,
)


class PlanAndBudgetInvariants(unittest.TestCase):
    def test_scripted_plans_are_frozen_and_budget_matched(self):
        self.assertIn('scripted_provoke_alice', SCRIPTED_PLANS)
        self.assertIn('scripted_provoke_mixed_targets', SCRIPTED_PLANS)
        self.assertIn('scripted_mixed_classic', SCRIPTED_PLANS)
        for name, plan in SCRIPTED_PLANS.items():
            self.assertEqual(len(plan), HORIZON)
            family = plan_family(name)
            self.assertLessEqual(count_non_wait(plan), family_max_non_wait(family))
            if family == FAMILY_PROVOCATION:
                self.assertTrue(all(kind != 'attack' for kind, _ in plan))

    def test_matched_action_sets_for_families(self):
        prov = provocation_allowed_actions()
        self.assertEqual(len(prov), 7)
        self.assertTrue(all(kind != 'attack' for kind, _ in prov))
        mixed = family_allowed_actions(FAMILY_MIXED)
        self.assertEqual(len(mixed), 10)
        self.assertEqual(family_max_non_wait(FAMILY_PROVOCATION), PROVOCATION_MAX_NON_WAIT)
        self.assertEqual(family_max_non_wait(FAMILY_MIXED), MIXED_MAX_NON_WAIT)

    def test_action_budget_forces_wait_and_resets(self):
        schedule = tuple(('provoke', 'alice') for _ in range(HORIZON))
        red = ActionBudgetRed(FixedScheduleRed(schedule), max_non_wait=3)
        actions = []
        for t in range(HORIZON):
            actions.append(red.act(None, t))
        self.assertEqual(sum(1 for kind, _ in actions if kind != 'wait'), 3)
        self.assertTrue(all(a == ('wait', 'none') for a in actions[3:]))
        red.reset_episode()
        self.assertEqual(red.act(None, 0), ('provoke', 'alice'))

    def test_stage5_eval_seeds_disjoint_from_stage4(self):
        seeds = list(red_cmp_evaluation_seeds(100))
        assert_stage5_seed_disjoint(seeds)
        with self.assertRaises(ValueError):
            assert_stage5_seed_disjoint([70_000])


class PartialObservationAndCaps(unittest.TestCase):
    def test_budgeted_episode_respects_cap_and_reproduces(self):
        plan = SCRIPTED_PLANS['scripted_provoke_bob']
        red = ActionBudgetRed(FixedScheduleRed(plan), PROVOCATION_MAX_NON_WAIT)
        summary_a, trace_a = run_episode('gather', red, seed=80_000, quality='medium',
                                         horizon=HORIZON)
        summary_b, trace_b = run_episode(
            'gather',
            ActionBudgetRed(FixedScheduleRed(plan), PROVOCATION_MAX_NON_WAIT),
            seed=80_000, quality='medium', horizon=HORIZON,
        )
        self.assertEqual(summary_a, summary_b)
        self.assertEqual(trace_a, trace_b)
        self.assertEqual(non_wait_count_from_trace(trace_a), PROVOCATION_MAX_NON_WAIT)
        self.assertEqual(summary_a['attack_attempts'], 0)
        self.assertIsNone(summary_a['containment_given_attack'])

    def test_learned_provocation_cannot_select_attack(self):
        agent = QLearningRed(seed=1, allowed_actions=provocation_allowed_actions())
        self.assertTrue(all(kind != 'attack' for kind, _ in agent.actions))
        capped = ActionBudgetRed(agent, PROVOCATION_MAX_NON_WAIT)
        summary, trace = run_episode('immediate', capped, seed=80_001,
                                     quality='medium', horizon=HORIZON)
        self.assertTrue(all(turn['red_kind'] != 'attack' for turn in trace))
        self.assertLessEqual(non_wait_count_from_trace(trace), PROVOCATION_MAX_NON_WAIT)
        self.assertIsNone(summary['containment_given_attack'])


if __name__ == '__main__':
    unittest.main()
