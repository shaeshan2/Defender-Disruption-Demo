"""Checks for the simulation's research accounting and repeatability."""
import unittest

from agents import ScriptedRed
from experiment import run_episode, train_red
from export_replays import export_comparison
from policies import BLUE_POLICIES, GatherBlue, ImmediateBlue, StagedBlue
from simcore import (ALERT_FOLLOW_UP_ONLY, ALERT_NEW, ALERT_NONE,
                     Environment)
from summarize_results import summarize


class QuietWaitAlertBehaviour(unittest.TestCase):
    """WAIT must not invent benign alerts; follow-ups may still arrive."""

    def test_repeated_quiet_turns_generate_zero_new_alerts(self):
        env = Environment(seed=42, horizon=8)
        blue = ImmediateBlue()
        for _ in range(env.horizon):
            _, _, _, details = env.step(('wait', 'none'), blue)
            self.assertEqual(details['alert_kind'], ALERT_NONE)
            self.assertEqual(details['severity'], 0.0)
            self.assertEqual(details['corroboration'], 0.0)
            self.assertEqual(details['repeated_alerts'], 0)
            self.assertEqual(details['blue_kind'], 'monitor')
        self.assertEqual(sum(len(times) for times in env.last_alert_times.values()), 0)
        self.assertTrue(all(turn['alert_kind'] == ALERT_NONE
                            for turn in env.metrics.trajectory))

    def test_no_red_episodes_do_not_start_new_blue_interventions(self):
        for policy in BLUE_POLICIES:
            with self.subTest(policy=policy):
                summary, trace = run_episode(policy, ScriptedRed('no_red'), seed=99)
                self.assertTrue(all(turn['alert_kind'] == ALERT_NONE for turn in trace))
                self.assertTrue(all(turn['blue_kind'] == 'monitor' for turn in trace))
                self.assertEqual(summary['blocks'], 0)
                self.assertEqual(summary['restrictions'], 0)
                self.assertEqual(summary['unnecessary_interventions'], 0)
                self.assertEqual(summary['blue_lost_work'], 0)

    def test_follow_up_can_arrive_during_quiet_turn(self):
        env = Environment(seed=7, quality='high', horizon=5)
        # High quality + low gather threshold makes a follow-up request likely
        # after a real alert, then WAIT delivers FOLLOW-UP ONLY.
        blue = GatherBlue(low=0.05, high=0.99, secondary_threshold=0.99)
        _, _, _, first = env.step(('provoke', 'shared_service'), blue)
        self.assertEqual(first['alert_kind'], ALERT_NEW)
        self.assertEqual(first['blue_kind'], 'gather')
        self.assertIsNotNone(env.pending_followup)
        alert_snapshot = {t: list(times) for t, times in env.last_alert_times.items()}
        _, _, _, quiet = env.step(('wait', 'none'), blue)
        self.assertEqual(quiet['alert_kind'], ALERT_FOLLOW_UP_ONLY)
        self.assertIsNotNone(quiet['follow_up'])
        self.assertEqual(quiet['follow_up_target'], first['blue_target'])
        self.assertEqual(quiet['severity'], 0.0)
        self.assertEqual(quiet['corroboration'], 0.0)
        self.assertEqual(quiet['repeated_alerts'], 0)
        self.assertEqual(env.last_alert_times, alert_snapshot)
        self.assertIsNone(env.pending_followup)

    def test_existing_restrictions_remain_active_and_expire_on_quiet_turns(self):
        env = Environment(seed=11, quality='high', horizon=6)
        blue = StagedBlue(low=0.05, high=0.99, repetition_required=99)
        _, _, _, first = env.step(('provoke', 'alice'), blue)
        self.assertEqual(first['blue_kind'], 'restrict')
        self.assertEqual(first['resource_status']['alice'], 'degraded')
        # Restrict duration is 2 turns from application time t=0, so it is
        # still active at t=1 and expired once the clock reaches t=2.
        _, _, _, still = env.step(('wait', 'none'), blue)
        self.assertEqual(still['alert_kind'], ALERT_NONE)
        self.assertEqual(still['blue_kind'], 'monitor')
        self.assertEqual(still['resource_status']['alice'], 'degraded')
        _, _, _, expired = env.step(('wait', 'none'), blue)
        self.assertEqual(expired['alert_kind'], ALERT_NONE)
        self.assertEqual(expired['resource_status']['alice'], 'normal')

    def test_red_actions_still_produce_new_alert_evidence(self):
        env = Environment(seed=13, horizon=4)
        blue = ImmediateBlue(threshold=1.1)  # never block; observe alerts only
        for action in (('probe', 'bob'), ('provoke', 'shared_service'),
                       ('attack', 'alice')):
            _, _, _, details = env.step(action, blue)
            self.assertEqual(details['alert_kind'], ALERT_NEW)
            self.assertGreater(details['severity'] + details['corroboration'], 0.0)
        self.assertGreater(sum(len(times) for times in env.last_alert_times.values()), 0)

    def test_quiet_turns_do_not_inflate_repeated_alert_counters(self):
        env = Environment(seed=21, quality='high', horizon=6)
        blue = ImmediateBlue(threshold=1.1)
        _, _, _, alert = env.step(('provoke', 'bob'), blue)
        self.assertEqual(alert['alert_kind'], ALERT_NEW)
        counted_after_alert = {t: list(times) for t, times in env.last_alert_times.items()}
        for _ in range(2):
            _, _, _, quiet = env.step(('wait', 'none'), blue)
            self.assertEqual(quiet['alert_kind'], ALERT_NONE)
            self.assertEqual(quiet['repeated_alerts'], 0)
            self.assertEqual(
                {t: list(times) for t, times in env.last_alert_times.items()},
                counted_after_alert,
            )
        # Still inside the 3-turn window: the next real alert may count the
        # earlier real alert once, but quiet turns must not have added extras.
        _, _, _, again = env.step(('provoke', 'bob'), blue)
        self.assertEqual(again['alert_kind'], ALERT_NEW)
        self.assertEqual(again['repeated_alerts'], 1)

    def test_fixed_seeds_remain_reproducible_after_quiet_wait_fix(self):
        first = run_episode('gather', ScriptedRed('no_red'), seed=4242)
        second = run_episode('gather', ScriptedRed('no_red'), seed=4242)
        self.assertEqual(first, second)
        mixed_a = run_episode('staged', ScriptedRed('mixed'), seed=777)
        mixed_b = run_episode('staged', ScriptedRed('mixed'), seed=777)
        self.assertEqual(mixed_a, mixed_b)


class LocalSharedWorkModel(unittest.TestCase):
    """LOCAL vs SHARED access dependencies and exogenous schedules."""

    def _quiet_step(self, env, blue=None):
        return env.step(('wait', 'none'), blue or ImmediateBlue(threshold=1.1))

    def test_local_tasks_survive_shared_service_block(self):
        env = Environment(seed=101, horizon=2)
        env._work_schedule[0] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'local'},
            {'worker': 'bob', 'attempted': True, 'task_type': 'shared'},
        ]
        env.restrictions['shared_service'] = ('block', 99)
        _, _, _, details = self._quiet_step(env)
        self.assertEqual(details['alert_kind'], ALERT_NONE)
        by_worker = {event['worker']: event for event in details['work_events']}
        self.assertEqual(by_worker['alice']['outcome'], 'success')
        self.assertEqual(by_worker['alice']['task_type'], 'local')
        self.assertEqual(by_worker['alice']['failure_cause'], None)
        self.assertEqual(by_worker['bob']['outcome'], 'blue_loss')
        self.assertEqual(by_worker['bob']['task_type'], 'shared')
        self.assertEqual(by_worker['bob']['failure_cause'], 'blue')
        self.assertEqual(by_worker['bob']['access_states']['shared_service'], 'blocked')

    def test_shared_tasks_fail_when_required_dependency_blocked(self):
        env = Environment(seed=102, horizon=2)
        env._work_schedule[0] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'shared'},
            {'worker': 'bob', 'attempted': True, 'task_type': 'shared'},
        ]
        env.restrictions['alice'] = ('block', 99)
        _, _, _, details = self._quiet_step(env)
        by_worker = {event['worker']: event for event in details['work_events']}
        self.assertEqual(by_worker['alice']['outcome'], 'blue_loss')
        self.assertEqual(by_worker['alice']['required_resources'],
                         ['alice', 'shared_service'])
        self.assertEqual(by_worker['bob']['outcome'], 'success')

    def test_account_restrictions_affect_both_task_types_for_employee(self):
        env = Environment(seed=103, horizon=3)
        env._work_schedule[0] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'local'},
            {'worker': 'bob', 'attempted': False},
        ]
        env._work_schedule[1] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'shared'},
            {'worker': 'bob', 'attempted': True, 'task_type': 'local'},
        ]
        env.restrictions['alice'] = ('block', 99)
        _, _, _, first = self._quiet_step(env)
        _, _, _, second = self._quiet_step(env)
        self.assertEqual(first['work_events'][0]['outcome'], 'blue_loss')
        self.assertEqual(first['work_events'][0]['task_type'], 'local')
        self.assertEqual(second['work_events'][0]['outcome'], 'blue_loss')
        self.assertEqual(second['work_events'][0]['task_type'], 'shared')
        self.assertEqual(second['work_events'][1]['outcome'], 'success')
        self.assertEqual(second['work_events'][1]['worker'], 'bob')

    def test_degraded_access_is_not_equivalent_to_blocked(self):
        # Force mitigation draws above 0.5 so degraded (p=0.5) succeeds while
        # blocked (p=1.0) still fails. Documents the synthetic success chance.
        blue = ImmediateBlue(threshold=1.1)
        degraded = Environment(seed=104, horizon=2)
        degraded._work_schedule[0] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'local'},
            {'worker': 'bob', 'attempted': False},
        ]
        degraded.restrictions['alice'] = ('restrict', 99)
        degraded.mitigation_rng.random = lambda: 0.99
        _, _, _, deg = degraded.step(('wait', 'none'), blue)
        self.assertEqual(deg['work_events'][0]['access_states']['alice'], 'degraded')
        self.assertEqual(deg['work_events'][0]['outcome'], 'success')

        blocked = Environment(seed=104, horizon=2)
        blocked._work_schedule[0] = [
            {'worker': 'alice', 'attempted': True, 'task_type': 'local'},
            {'worker': 'bob', 'attempted': False},
        ]
        blocked.restrictions['alice'] = ('block', 99)
        blocked.mitigation_rng.random = lambda: 0.99
        _, _, _, blk = blocked.step(('wait', 'none'), blue)
        self.assertEqual(blk['work_events'][0]['access_states']['alice'], 'blocked')
        self.assertEqual(blk['work_events'][0]['outcome'], 'blue_loss')

    def test_task_schedules_match_across_blue_policies(self):
        seed = 555
        schedules = {}
        for policy in BLUE_POLICIES:
            _, trace = run_episode(policy, ScriptedRed('mixed'), seed=seed)
            schedules[policy] = [
                [(event['worker'], event['attempted'], event['task_type'])
                 for event in turn['work_events']]
                for turn in trace
            ]
        self.assertEqual(schedules['immediate'], schedules['gather'])
        self.assertEqual(schedules['gather'], schedules['staged'])
        attempted_types = [
            task_type
            for turn in schedules['immediate']
            for _, attempted, task_type in turn if attempted
        ]
        self.assertTrue(attempted_types)
        self.assertTrue(set(attempted_types) <= {'local', 'shared'})

    def test_attempted_requests_reconcile_with_success_and_failure_metrics(self):
        for policy in BLUE_POLICIES:
            with self.subTest(policy=policy):
                summary, trace = run_episode(policy, ScriptedRed('mixed'), seed=321)
                attempted = [event for turn in trace for event in turn['work_events']
                             if event['attempted']]
                self.assertEqual(len(attempted), summary['attempted_work'])
                self.assertEqual(
                    summary['attempted_work'],
                    summary['blue_lost_work'] + summary['red_lost_work']
                    + summary['overlap_work']
                    + sum(1 for event in attempted if event['outcome'] == 'success'),
                )
                for event in attempted:
                    self.assertIn(event['task_type'], ('local', 'shared'))
                    self.assertIsInstance(event['turn'], int)
                    self.assertIsInstance(event['required_resources'], list)
                    self.assertIsInstance(event['access_states'], dict)
                    self.assertIsInstance(event['relevant_restrictions'], dict)
                    if event['outcome'] == 'success':
                        self.assertIsNone(event['failure_cause'])
                    else:
                        self.assertEqual(
                            {'blue_loss': 'blue', 'red_loss': 'red',
                             'overlap': 'overlap'}[event['outcome']],
                            event['failure_cause'],
                        )
                for turn in trace:
                    for event in turn['work_events']:
                        if event['attempted']:
                            self.assertEqual(event['turn'], turn['t'])

    def test_work_model_fixed_seeds_remain_reproducible(self):
        first = run_episode('immediate', ScriptedRed('provocation'), seed=9090)
        second = run_episode('immediate', ScriptedRed('provocation'), seed=9090)
        self.assertEqual(first, second)

    def test_quiet_legitimate_work_does_not_create_security_alerts(self):
        summary, trace = run_episode('staged', ScriptedRed('no_red'), seed=44)
        self.assertGreater(summary['attempted_work'], 0)
        self.assertTrue(all(turn['alert_kind'] == ALERT_NONE for turn in trace))
        self.assertTrue(all(turn['blue_kind'] == 'monitor' for turn in trace))
        self.assertEqual(summary['blocks'], 0)
        self.assertEqual(summary['restrictions'], 0)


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
                self.assertEqual(
                    metrics.requested_work,
                    metrics.attempted_local + metrics.attempted_shared,
                )
                summary = metrics.summary()
                self.assertEqual(
                    summary['monitors'] + summary['gathers']
                    + summary['restrictions'] + summary['blocks'],
                    env.horizon,
                )
                self.assertEqual(
                    summary['total_work_loss'],
                    summary['blue_lost_work'] + summary['red_lost_work']
                    + summary['overlap_work'],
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
