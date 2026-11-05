"""Smoke tests; run with: python -m unittest discover -s tests -v"""
import unittest
from agents import ScriptedRed, QLearningRed
from simcore import Environment, Evidence, BlueDecision, ALL_RED_ACTIONS, TARGETS
from policies import ImmediateBlue, GatherBlue, StagedBlue
from experiment import run_episode, train_red


class MonitorOnly:
    def decide(self, evidence):
        return BlueDecision('monitor', evidence.target)


class BlockService:
    def decide(self, evidence):
        return BlueDecision('block', 'shared_service')


class RestrictService:
    def decide(self, evidence):
        return BlueDecision('restrict', 'shared_service')


class Tests(unittest.TestCase):
    def test_red_observation_is_partial(self):
        env = Environment(seed=1)
        obs = env.initial_red_observation()
        self.assertFalse(hasattr(obs, 'blue_risk_score'))
        self.assertFalse(hasattr(obs, 'genuine_attack_label'))
        self.assertFalse(hasattr(obs, 'legitimate_work_lost'))

    def test_blue_sees_evidence_not_attack_truth(self):
        env = Environment(seed=1)
        ev = env._generate_evidence('provoke', 'bob')
        self.assertFalse(hasattr(ev, 'true_activity_type'))
        self.assertFalse(hasattr(ev, 'attack_progress'))
        self.assertGreaterEqual(ev.severity, 0)
        self.assertLessEqual(ev.severity, 1)

    def test_monitor_can_not_directly_disrupt(self):
        env = Environment(seed=32, horizon=12)
        for _ in range(12):
            env.step(('wait', 'none'), MonitorOnly())
        self.assertEqual(env.metrics.blue_lost_work, 0)
        self.assertEqual(env.metrics.unnecessary_interventions, 0)
        self.assertEqual(env.metrics.red_lost_work, 0)

    def test_block_service_disrupts_green_not_attacker_directly(self):
        env = Environment(seed=9, horizon=10)
        for _ in range(10):
            env.step(('provoke', 'shared_service'), BlockService())
        self.assertGreater(env.metrics.blue_lost_work, 0)
        self.assertEqual(env.metrics.red_lost_work, 0)
        self.assertGreater(env.metrics.unnecessary_interventions, 0)

    def test_restrictions_expire(self):
        env = Environment(seed=9, horizon=6)
        env.step(('wait', 'none'), RestrictService())
        self.assertEqual(env._visibility('shared_service'), 'degraded')
        env.step(('wait', 'none'), MonitorOnly())
        env.step(('wait', 'none'), MonitorOnly())
        self.assertEqual(env._visibility('shared_service'), 'normal')

    def test_secondary_evidence_is_imperfect(self):
        env = Environment(seed=11, horizon=5)
        env.step(('provoke', 'shared_service'), GatherBlue(low=0.0, high=2.0))
        row = env.step(('wait', 'none'), MonitorOnly())[3]
        self.assertIsNotNone(row['follow_up'])
        self.assertGreaterEqual(row['follow_up'], 0)
        self.assertLessEqual(row['follow_up'], 1)

    def test_seed_reproducibility(self):
        a, trace1 = run_episode('staged', ScriptedRed('mixed'), 999)
        b, trace2 = run_episode('staged', ScriptedRed('mixed'), 999)
        self.assertEqual(a, b)
        self.assertEqual(trace1, trace2)

    def test_access_reward_cannot_be_farmed_by_switching_targets(self):
        # A new target observation can earn a bonus; revisiting the same
        # unchanged blocked target cannot repeatedly earn it.
        env = Environment(seed=17, horizon=4)
        class BlockAlice:
            def decide(self, evidence):
                return BlueDecision('block', 'alice')
        _, r1, _, _ = env.step(('provoke', 'alice'), BlockAlice())
        _, r2, _, _ = env.step(('provoke', 'shared_service'), BlockService())
        _, r3, _, _ = env.step(('provoke', 'alice'), BlockAlice())
        self.assertGreater(r1, r3)
        self.assertGreater(r2, r3)

    def test_work_cause_partition(self):
        env = Environment(seed=991, horizon=15)
        blue = ImmediateBlue(threshold=0.60)
        for t in range(15):
            red = ('attack', 'shared_service') if t % 3 == 0 else ('provoke', 'bob')
            env.step(red, blue)
        m = env.metrics
        self.assertEqual(m.successful_work + m.blue_lost_work + m.red_lost_work
                         + m.overlapping_failures, m.requested_work)

    def test_q_learning_updates(self):
        red = QLearningRed(seed=5)
        s = Environment(seed=5).initial_red_observation()
        action = ('provoke', 'bob')
        red.update(s, action, 1.0, s, True)
        self.assertGreater(red.q[s.state_key()][ALL_RED_ACTIONS.index(action)], 0)
        red.freeze()
        self.assertFalse(red.training)

    def test_no_red_containment_is_undefined(self):
        summary, _ = run_episode('immediate', ScriptedRed('no_red'), 18)
        self.assertIsNone(summary['containment_given_attack'])

    def test_provocation_not_direct_compromise(self):
        for policy in ('immediate', 'gather', 'staged'):
            summary, _ = run_episode(policy, ScriptedRed('provocation'), 18)
            self.assertEqual(summary['compromise_events'], 0)
            self.assertEqual(summary['red_lost_work'], 0)

    def test_training_qtable_does_not_change_after_freeze(self):
        agent = train_red('staged', 11, episodes=8)
        before = agent.qtable_stats()['observed_states']
        run_episode('staged', agent, 15_555)
        self.assertEqual(before, agent.qtable_stats()['observed_states'])

    def test_work_schedule_independent_of_red_or_blue(self):
        one, _ = run_episode('immediate', ScriptedRed('no_red'), 701)
        two, _ = run_episode('staged', ScriptedRed('provocation'), 701)
        self.assertEqual(one['attempted_work'], two['attempted_work'])

    def test_all_blue_policies_run(self):
        for name in ('immediate', 'gather', 'staged'):
            summary, log = run_episode(name, ScriptedRed('mixed'), 8)
            self.assertEqual(len(log), 25)
            self.assertLessEqual(summary['blue_lost_work'] + summary['red_lost_work'] +
                                 summary['overlap_work'], summary['attempted_work'])


if __name__ == '__main__':
    unittest.main()
