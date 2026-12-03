"""Checks for the simulation's research accounting and repeatability."""
import unittest

from agents import ScriptedRed
from experiment import run_episode, train_red
from export_replays import export_comparison
from policies import BLUE_POLICIES
from simcore import Environment
from summarize_results import summarize


class SimulationInvariants(unittest.TestCase):
    def test_work_outcomes_partition_attempted_requests(self):
        for policy in BLUE_POLICIES:
            with self.subTest(policy=policy):
                env = Environment(seed=1234)
                blue = BLUE_POLICIES[policy]()
                red = ScriptedRed('mixed')
                obs = env.initial_red_observation()
                for turn in range(env.horizon):
                    obs, _, _, _ = env.step(red.act(obs, turn), blue)
                metrics = env.metrics
                self.assertEqual(
                    metrics.requested_work,
                    metrics.successful_work + metrics.blue_lost_work
                    + metrics.red_lost_work + metrics.overlapping_failures,
                )

    def test_provocation_never_compromises_and_interventions_are_unnecessary(self):
        for policy in BLUE_POLICIES:
            with self.subTest(policy=policy):
                summary, _ = run_episode(policy, ScriptedRed('provocation'), seed=1234)
                self.assertEqual(summary['attack_attempts'], 0)
                self.assertEqual(summary['compromise_events'], 0)
                self.assertEqual(summary['red_lost_work'], 0)
                self.assertIsNone(summary['containment_given_attack'])
                self.assertEqual(
                    summary['unnecessary_interventions'],
                    summary['blocks'] + summary['restrictions'],
                )

    def test_same_configuration_and_seed_reproduce_the_same_trajectory(self):
        first = run_episode('gather', ScriptedRed('mixed'), seed=5678)
        second = run_episode('gather', ScriptedRed('mixed'), seed=5678)
        self.assertEqual(first, second)

    def test_learned_provocation_cannot_use_genuine_attacks(self):
        for policy in BLUE_POLICIES:
            with self.subTest(policy=policy):
                red = train_red(policy, training_seed=5, episodes=20,
                                action_mode='provocation_only')
                self.assertEqual(len(red.actions), 7)
                self.assertTrue(all(kind != 'attack' for kind, _ in red.actions))
                for seed in (5678, 5679, 5680):
                    summary, trace = run_episode(policy, red, seed=seed)
                    self.assertTrue(all(turn['red_kind'] != 'attack' for turn in trace))
                    self.assertEqual(summary['attack_attempts'], 0)
                    self.assertEqual(summary['compromise_events'], 0)
                    self.assertIsNone(summary['containment_given_attack'])
                    self.assertEqual(
                        summary['unnecessary_interventions'],
                        summary['blocks'] + summary['restrictions'],
                    )

    def test_existing_mixed_learner_keeps_genuine_attack_option(self):
        red = train_red('immediate', training_seed=5, episodes=2)
        self.assertEqual(len(red.actions), 10)
        self.assertIn(('attack', 'shared_service'), red.actions)

    def test_replay_work_events_reconcile_with_episode_metrics(self):
        replay = export_comparison(red_mode='scripted-provocation',
                                   quality='low', seed=1234)
        red_actions = []
        for name, run in replay['runs'].items():
            with self.subTest(blue=name):
                turns = run['turns']
                red_actions.append([(f['red_kind'], f['red_target']) for f in turns])
                outcomes = [event['outcome'] for f in turns
                            for event in f['work_events'] if event['attempted']]
                self.assertEqual(len(outcomes), run['metrics']['attempted_work'])
                self.assertEqual(outcomes.count('blue_loss'), run['metrics']['blue_lost_work'])
                self.assertEqual(outcomes.count('red_loss'), run['metrics']['red_lost_work'])
                self.assertEqual(outcomes.count('overlap'), run['metrics']['overlap_work'])
                self.assertTrue(all(set(f['resource_status']) ==
                                    {'alice', 'bob', 'shared_service'} for f in turns))
        self.assertEqual(red_actions[0], red_actions[1])
        self.assertEqual(red_actions[1], red_actions[2])

    def test_summary_separates_no_attack_and_genuine_attack_outcomes(self):
        def row(scenario, loss, contained=None, training_seed='not_applicable'):
            return {'quality':'low', 'blue':'staged', 'criticality':'ordinary',
                    'scenario':scenario, 'attempted_work':10, 'blue_lost_work':loss,
                    'attack_attempts':1 if scenario == 'genuine' else 0,
                    'containment_given_attack':contained,
                    'training_seed':training_seed}
        rows = [row('no_red',0), row('provocation',2),
                row('adaptive_provocation',3,training_seed=0),
                row('adaptive_provocation',5,training_seed=1),
                row('genuine',0,contained=1)]
        result = summarize(rows)[0]
        self.assertEqual(result['learned_blue_loss_pct'],40)
        self.assertEqual(result['learned_minus_scripted_pp'],20)
        self.assertEqual(result['genuine_containment_pct'],100)
        self.assertEqual(result['learned_training_seeds'],2)


if __name__ == '__main__':
    unittest.main()
