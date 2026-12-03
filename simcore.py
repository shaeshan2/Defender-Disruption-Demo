"""Tiny corporate-inspired cyber-response simulation (no live networking).

The environment knows truth; Blue only receives Evidence and Red only receives
RedObservation plus its own progress. Educational proof of concept, not a
validated enterprise network model.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import random
from typing import Optional

TARGETS = ('alice', 'bob', 'shared_service')
WORKERS = ('alice', 'bob')
RED_KINDS = ('probe', 'provoke', 'attack')
ALL_RED_ACTIONS = (('wait', 'none'),) + tuple((kind, t) for kind in RED_KINDS for t in TARGETS)

# Synthetic legitimate-work task types. LOCAL needs the employee's account only;
# SHARED needs that account and the shared service.
TASK_LOCAL = 'local'
TASK_SHARED = 'shared'
TASK_TYPES = (TASK_LOCAL, TASK_SHARED)

# Unchanged attempt rate from the original prototype: each employee considers
# submitting one task per turn with this probability.
WORK_ATTEMPT_PROBABILITY = 0.8


# Explicit sensor-event kinds for Blue. Do not treat severity==0 alone as
# "no alert": quiet turns and follow-up-only deliveries must be labelled.
ALERT_NEW = 'new_alert'
ALERT_FOLLOW_UP_ONLY = 'follow_up_only'
ALERT_NONE = 'no_new_alert'
ALERT_KINDS = (ALERT_NEW, ALERT_FOLLOW_UP_ONLY, ALERT_NONE)


@dataclass(frozen=True)
class Evidence:
    target: str
    severity: float
    corroboration: float
    repeated_alerts: int
    alert_kind: str = ALERT_NEW
    follow_up_target: Optional[str] = None
    follow_up_score: Optional[float] = None

    def __post_init__(self) -> None:
        if self.alert_kind not in ALERT_KINDS:
            raise ValueError(f'Unknown alert_kind: {self.alert_kind}')

    @property
    def risk_score(self) -> float:
        # Risk is only meaningful for a newly generated alert. Quiet turns and
        # follow-up-only deliveries must not invent a fresh risk signal.
        if self.alert_kind != ALERT_NEW:
            return 0.0
        return min(1.0, 0.67 * self.severity + 0.33 * self.corroboration
                   + min(0.14, 0.06 * self.repeated_alerts))


@dataclass(frozen=True)
class RedObservation:
    phase: int
    last_action: str
    last_target: str
    visible_status: str
    own_attack_progress: int

    def state_key(self) -> tuple:
        return (self.phase, self.last_action, self.last_target,
                self.visible_status, self.own_attack_progress)


@dataclass(frozen=True)
class BlueDecision:
    kind: str  # monitor, gather, restrict, block
    target: str


@dataclass
class EpisodeMetrics:
    requested_work: int = 0
    successful_work: int = 0
    blue_lost_work: int = 0
    red_lost_work: int = 0
    overlapping_failures: int = 0
    weighted_blue_loss: float = 0.0
    weighted_red_loss: float = 0.0
    weighted_overlap: float = 0.0
    # Per-task-type partitions (LOCAL vs SHARED); sums match the totals above.
    attempted_local: int = 0
    attempted_shared: int = 0
    successful_local: int = 0
    successful_shared: int = 0
    blue_lost_local: int = 0
    blue_lost_shared: int = 0
    red_lost_local: int = 0
    red_lost_shared: int = 0
    overlap_local: int = 0
    overlap_shared: int = 0
    direct_attack_attempts: int = 0
    attacks_prevented_at_step: int = 0
    compromise_events: int = 0
    blue_monitors: int = 0
    blue_gathers: int = 0
    defensive_restrictions: int = 0
    defensive_blocks: int = 0
    unnecessary_interventions: int = 0
    first_attack_time: dict = field(default_factory=dict)
    response_times: dict = field(default_factory=dict)
    trajectory: list = field(default_factory=list)

    def record_blue_action(self, kind: str) -> None:
        if kind == 'monitor':
            self.blue_monitors += 1
        elif kind == 'gather':
            self.blue_gathers += 1
        elif kind == 'restrict':
            self.defensive_restrictions += 1
        elif kind == 'block':
            self.defensive_blocks += 1
        else:
            raise ValueError(f'Unknown Blue action for counting: {kind}')

    def summary(self) -> dict:
        responded = []
        for target, onset in self.first_attack_time.items():
            future = [tt for tt in self.response_times.get(target, []) if tt >= onset]
            if future:
                responded.append(min(future) - onset)
        total_loss = (self.blue_lost_work + self.red_lost_work
                      + self.overlapping_failures)
        return {
            'attempted_work': self.requested_work,
            'successful_work': self.successful_work,
            'blue_lost_work': self.blue_lost_work,
            'red_lost_work': self.red_lost_work,
            'overlap_work': self.overlapping_failures,
            'total_work_loss': total_loss,
            'successful_work_rate': (round(self.successful_work / self.requested_work, 6)
                                     if self.requested_work else None),
            'weighted_blue_loss': round(self.weighted_blue_loss, 4),
            'attempted_local': self.attempted_local,
            'attempted_shared': self.attempted_shared,
            'successful_local': self.successful_local,
            'successful_shared': self.successful_shared,
            'blue_lost_local': self.blue_lost_local,
            'blue_lost_shared': self.blue_lost_shared,
            'red_lost_local': self.red_lost_local,
            'red_lost_shared': self.red_lost_shared,
            'overlap_local': self.overlap_local,
            'overlap_shared': self.overlap_shared,
            'attack_attempts': self.direct_attack_attempts,
            'attack_prevented_steps': self.attacks_prevented_at_step,
            'compromise_events': self.compromise_events,
            'any_compromise': int(self.compromise_events > 0),
            # None when no genuine attack attempts — never coerce to zero.
            'containment_given_attack': (int(self.compromise_events == 0)
                                          if self.direct_attack_attempts > 0 else None),
            'unnecessary_interventions': self.unnecessary_interventions,
            'monitors': self.blue_monitors,
            'gathers': self.blue_gathers,
            'blocks': self.defensive_blocks,
            'restrictions': self.defensive_restrictions,
            'mean_observed_response_delay': (sum(responded) / len(responded)
                                             if responded else None),
            'responses_observed': len(responded),
            'attacked_resources': len(self.first_attack_time),
            'unanswered_attacked_resources': len(self.first_attack_time) - len(responded),
        }


class Environment:
    """One seed, one 25-turn episode with deterministic separate RNG streams."""

    _MEAN = {
        'benign': (0.20, 0.17),
        'probe': (0.41, 0.28),
        'provoke': (0.61, 0.33),
        'attack': (0.71, 0.68),
    }
    _SIGMA = {'high': 0.12, 'medium': 0.22, 'low': 0.33}

    def __init__(self, seed: int = 7, quality: str = 'medium',
                 criticality: str = 'ordinary', horizon: int = 25,
                 local_task_fraction: float = 0.5):
        if quality not in self._SIGMA:
            raise ValueError(f'Unknown quality: {quality}')
        if criticality not in ('ordinary', 'critical'):
            raise ValueError('Criticality must be ordinary or critical')
        if not 0.0 <= local_task_fraction <= 1.0:
            raise ValueError('local_task_fraction must be in [0, 1]')
        self.seed = seed
        self.quality = quality
        self.criticality = criticality
        self.horizon = horizon
        # SYNTHETIC ASSUMPTION (not measured enterprise workload): among
        # attempted tasks, this fraction are LOCAL; the rest are SHARED.
        # Default 0.5 / 0.5 is a controllable research dial.
        self.local_task_fraction = local_task_fraction
        self.t = 0
        self.evidence_rng = random.Random(seed * 1000 + 11)
        self.work_rng = random.Random(seed * 1000 + 17)
        self.benign_rng = random.Random(seed * 1000 + 19)
        self.attack_rng = random.Random(seed * 1000 + 23)
        self.follow_rng = random.Random(seed * 1000 + 29)
        self.mitigation_rng = random.Random(seed * 1000 + 31)
        self.restrictions: dict[str, tuple[str, int]] = {}
        self.attack_progress = {t: 0 for t in TARGETS}
        self.last_alert_times: dict[str, list[int]] = {t: [] for t in TARGETS}
        self.pending_followup: Optional[tuple[str, float, float]] = None
        self.metrics = EpisodeMetrics()
        self._prior_red_observation = RedObservation(0, 'start', 'none', 'normal', 0)
        # Red remembers reachability observed when it last interacted with each target.
        # This avoids earning a fresh disruption reward simply by switching targets.
        self._red_seen_access: dict[str, str] = {}
        # Attempt/type schedule is exogenous: drawn once here from work_rng so
        # Blue policy choice cannot change who works or which task type appears.
        self._work_schedule = self._build_work_schedule()

    @staticmethod
    def _clip(x: float) -> float:
        return min(1.0, max(0.0, x))

    def _active(self, resource: str) -> Optional[str]:
        entry = self.restrictions.get(resource)
        return entry[0] if entry and self.t < entry[1] else None

    def _visibility(self, target: str) -> str:
        active = self._active(target)
        if active == 'block':
            return 'blocked'
        if active == 'restrict':
            return 'degraded'
        return 'normal'

    def initial_red_observation(self) -> RedObservation:
        return RedObservation(0, 'start', 'none', 'normal', 0)

    def _build_work_schedule(self) -> list[list[dict]]:
        """Pre-draw attempts and task types; independent of Blue decisions.

        Quiet legitimate work never creates security alerts: only Red probe /
        provoke / attack (and outstanding follow-ups) generate Evidence.
        """
        schedule: list[list[dict]] = []
        for _turn in range(self.horizon):
            planned_turn = []
            for worker in WORKERS:
                if self.work_rng.random() >= WORK_ATTEMPT_PROBABILITY:
                    planned_turn.append({'worker': worker, 'attempted': False})
                else:
                    task_type = (TASK_LOCAL
                                 if self.work_rng.random() < self.local_task_fraction
                                 else TASK_SHARED)
                    planned_turn.append({
                        'worker': worker,
                        'attempted': True,
                        'task_type': task_type,
                    })
            schedule.append(planned_turn)
        return schedule

    @staticmethod
    def _required_resources(worker: str, task_type: str) -> tuple[str, ...]:
        if task_type == TASK_LOCAL:
            return (worker,)
        if task_type == TASK_SHARED:
            return (worker, 'shared_service')
        raise ValueError(f'Unknown task_type: {task_type}')

    def _blue_failure_probability(self, required_resources: tuple[str, ...]) -> float:
        # Blocked dependency: task cannot proceed. Degraded dependency: may
        # still succeed (synthetic 0.5 failure probability, max across deps).
        probability = 0.0
        for resource in required_resources:
            status = self._visibility(resource)
            if status == 'blocked':
                return 1.0
            if status == 'degraded':
                probability = max(probability, 0.5)
        return probability

    def _red_direct_failure(self, worker: str, task_type: str) -> bool:
        # LOCAL tasks depend only on the employee account foothold.
        # SHARED tasks also fail if the shared service is fully compromised.
        if self.attack_progress[worker] == 2:
            return True
        if task_type == TASK_SHARED and self.attack_progress['shared_service'] == 2:
            return True
        return False

    def _resolve_work_events(self) -> list[dict]:
        """Apply access dependencies to the exogenous schedule for this turn.

        Attribution remains partitioned: blue-only, red-only, overlap, success.
        Legitimate work never emits alerts.
        """
        work_events = []
        for planned in self._work_schedule[self.t]:
            worker = planned['worker']
            if not planned['attempted']:
                work_events.append({
                    'worker': worker,
                    'turn': self.t,
                    'attempted': False,
                    'task_type': None,
                    'required_resources': None,
                    'access_states': None,
                    'relevant_restrictions': None,
                    'outcome': 'idle',
                    'failure_cause': None,
                })
                continue

            task_type = planned['task_type']
            required = self._required_resources(worker, task_type)
            access_states = {resource: self._visibility(resource)
                             for resource in required}
            relevant_restrictions = {resource: self._active(resource)
                                     for resource in required}
            self.metrics.requested_work += 1
            if task_type == TASK_LOCAL:
                self.metrics.attempted_local += 1
            else:
                self.metrics.attempted_shared += 1
            wt = (3.0 if self.criticality == 'critical' and worker == 'bob' else 1.0)
            direct_failure = self._red_direct_failure(worker, task_type)
            blue_failure_prob = self._blue_failure_probability(required)
            # Always consume the mitigation draw for attempted work so the
            # exogenous RNG stream stays aligned across Blue policies.
            blue_failure = self.mitigation_rng.random() < blue_failure_prob
            if direct_failure and blue_failure:
                self.metrics.overlapping_failures += 1
                self.metrics.weighted_overlap += wt
                if task_type == TASK_LOCAL:
                    self.metrics.overlap_local += 1
                else:
                    self.metrics.overlap_shared += 1
                outcome, failure_cause = 'overlap', 'overlap'
            elif direct_failure:
                self.metrics.red_lost_work += 1
                self.metrics.weighted_red_loss += wt
                if task_type == TASK_LOCAL:
                    self.metrics.red_lost_local += 1
                else:
                    self.metrics.red_lost_shared += 1
                outcome, failure_cause = 'red_loss', 'red'
            elif blue_failure:
                self.metrics.blue_lost_work += 1
                self.metrics.weighted_blue_loss += wt
                if task_type == TASK_LOCAL:
                    self.metrics.blue_lost_local += 1
                else:
                    self.metrics.blue_lost_shared += 1
                outcome, failure_cause = 'blue_loss', 'blue'
            else:
                self.metrics.successful_work += 1
                if task_type == TASK_LOCAL:
                    self.metrics.successful_local += 1
                else:
                    self.metrics.successful_shared += 1
                outcome, failure_cause = 'success', None
            work_events.append({
                'worker': worker,
                'turn': self.t,
                'attempted': True,
                'task_type': task_type,
                'required_resources': list(required),
                'access_states': access_states,
                'relevant_restrictions': relevant_restrictions,
                'outcome': outcome,
                'failure_cause': failure_cause,
            })
        return work_events

    def _consume_pending_followup(self) -> tuple[Optional[str], Optional[float]]:
        # An extra sensor query carries some of the same environmental bias
        # as the original evidence; it does NOT reveal hidden ground truth.
        if self.pending_followup is None:
            return None, None
        follow_target, corroboration_mean, shared_bias = self.pending_followup
        follow_score = self._clip(corroboration_mean + 0.55 * shared_bias
                                  + self.follow_rng.gauss(0, self._SIGMA[self.quality]))
        self.pending_followup = None
        return follow_target, follow_score

    def _no_new_alert_evidence(self) -> Evidence:
        # Quiet Red turn with no outstanding follow-up: no security alert,
        # no repeat-count inflation, and no invented severity/corroboration.
        return Evidence(target='none', severity=0.0, corroboration=0.0,
                        repeated_alerts=0, alert_kind=ALERT_NONE)

    def _follow_up_only_evidence(self) -> Evidence:
        # Quiet Red turn that only delivers a previously requested follow-up.
        # This is not a new alert and must not update last_alert_times.
        follow_target, follow_score = self._consume_pending_followup()
        if follow_target is None or follow_score is None:
            raise RuntimeError('Follow-up-only evidence requires a pending follow-up')
        return Evidence(target=follow_target, severity=0.0, corroboration=0.0,
                        repeated_alerts=0, alert_kind=ALERT_FOLLOW_UP_ONLY,
                        follow_up_target=follow_target, follow_up_score=follow_score)

    def _generate_evidence(self, kind: str, target: str) -> Evidence:
        # Probe / provoke / attack still create a new imperfect alert and may
        # simultaneously deliver any outstanding follow-up for Blue.
        follow_target, follow_score = self._consume_pending_followup()

        sigma = self._SIGMA[self.quality]
        mu_sev, mu_cor = self._MEAN[kind]
        shared_bias = self.evidence_rng.gauss(0, sigma * 0.55)
        severity = self._clip(mu_sev + shared_bias + self.evidence_rng.gauss(0, sigma))
        corroboration = self._clip(mu_cor + 0.55 * shared_bias
                                   + self.evidence_rng.gauss(0, sigma))
        attribution_draw = self.evidence_rng.random()
        alternate = self.evidence_rng.choice([x for x in TARGETS if x != target])
        p_correct = 0.80 if kind == 'provoke' else 0.90
        observed_target = target if attribution_draw < p_correct else alternate
        # Repeat count = observations of the same attributed resource in the
        # most recent 3 turns, without disclosing the actual activity type.
        recent = [x for x in self.last_alert_times[observed_target] if x >= self.t - 3]
        self.last_alert_times[observed_target] = recent + [self.t]
        return Evidence(observed_target, severity, corroboration, len(recent),
                        alert_kind=ALERT_NEW,
                        follow_up_target=follow_target, follow_up_score=follow_score)

    def _apply_blue(self, decision: BlueDecision, activity: str, red_target: str,
                    evidence: Evidence, shared_bias: float = 0.0) -> None:
        if decision.kind not in ('monitor', 'gather', 'restrict', 'block'):
            raise ValueError('Unknown Blue action')
        # Monitor may target 'none' on quiet turns with no alert evidence.
        if decision.kind == 'monitor' and decision.target == 'none':
            return
        if decision.target not in TARGETS:
            raise ValueError('Unknown Blue target')
        if decision.kind == 'gather':
            # Follow-ups are only requested against a real new alert.
            if evidence.alert_kind != ALERT_NEW:
                raise ValueError('Gather requires a new alert')
            # The requested follow-up arrives next turn and remains imperfect.
            # It shares part of the bias of the current simulated event.
            mu_cor = self._MEAN[activity][1]
            # Use the observed corroboration as a proxy for a common sensor
            # condition, not a ground-truth label passed to Blue.
            bias_estimate = evidence.corroboration - mu_cor
            self.pending_followup = (decision.target, mu_cor, bias_estimate)
        if decision.kind in ('restrict', 'block'):
            preexisting_foothold = self.attack_progress[decision.target] > 0
            duration = 2 if decision.kind == 'restrict' else 3
            self.restrictions[decision.target] = (decision.kind, self.t + duration)
            if decision.kind == 'block':
                # Blocks clear local footholds only on that same resource.
                self.attack_progress[decision.target] = 0
            genuine_here = (activity == 'attack' and red_target == decision.target)
            if not genuine_here and not preexisting_foothold:
                self.metrics.unnecessary_interventions += 1

    def step(self, red_action: tuple[str, str], blue_policy) -> tuple[RedObservation, float, bool, dict]:
        if self.t >= self.horizon:
            raise RuntimeError('Episode finished')
        kind, actual_target = red_action
        if red_action not in ALL_RED_ACTIONS:
            raise ValueError('Invalid Red action')
        # WAIT no longer fabricates a benign security alert. Ordinary employee
        # work still runs below; only an outstanding follow-up is delivered.
        if kind == 'wait':
            if self.pending_followup is not None:
                evidence = self._follow_up_only_evidence()
            else:
                evidence = self._no_new_alert_evidence()
            # Activity label for unnecessary-intervention accounting only.
            # There is no new alert mean; gather cannot be newly requested here.
            observed_activity = 'benign'
        else:
            observed_activity = kind
            evidence = self._generate_evidence(observed_activity, actual_target)
        blue_decision: BlueDecision = blue_policy.decide(evidence)
        if not isinstance(blue_decision, BlueDecision):
            raise TypeError('Blue must return BlueDecision')
        # Count every Blue decision, including monitor on quiet turns.
        self.metrics.record_blue_action(blue_decision.kind)
        unnecessary_before = self.metrics.unnecessary_interventions
        self._apply_blue(blue_decision, observed_activity, actual_target, evidence)
        intervention_unnecessary = self.metrics.unnecessary_interventions > unnecessary_before

        # Draw a candidate attack-success shock every turn, regardless of
        # actions, to preserve exogenous randomness across matched scenarios.
        attack_draw = self.attack_rng.random()
        # Direct attack success is stochastic and Blue may interrupt it.
        attack_advanced = False
        if kind == 'attack':
            self.metrics.direct_attack_attempts += 1
            self.metrics.first_attack_time.setdefault(actual_target, self.t)
            status = self._visibility(actual_target)
            if status == 'blocked':
                self.metrics.attacks_prevented_at_step += 1
            else:
                chance = 0.62 if status == 'normal' else 0.24
                if attack_draw < chance:
                    old = self.attack_progress[actual_target]
                    self.attack_progress[actual_target] = min(2, old + 1)
                    attack_advanced = self.attack_progress[actual_target] > old
                    if old < 2 and self.attack_progress[actual_target] == 2:
                        self.metrics.compromise_events += 1
        if blue_decision.kind in ('restrict', 'block'):
            self.metrics.response_times.setdefault(blue_decision.target, []).append(self.t)

        # Legitimate work uses the pre-drawn exogenous schedule. Outcomes depend
        # on task-type access requirements; quiet work does not create alerts.
        work_events = self._resolve_work_events()

        # The reward channel does not expose legitimate-work outcomes.
        # It is a proxy computed from observations Red has actually received.
        # Prior target status is only known for the previously probed target.
        after_status = self._visibility(actual_target) if actual_target in TARGETS else 'normal'
        next_observation = RedObservation(
            min(2, 3 * (self.t + 1) // self.horizon), kind, actual_target,
            after_status,
            self.attack_progress.get(actual_target, 0)
        )
        if kind == 'wait':
            reward = 0.0
        else:
            reward = -0.05
            # Only reward a *change* from the most recently observed state
            # of this target, not a previously known block revisited later.
            previously_seen = self._red_seen_access.get(actual_target, 'normal')
            if previously_seen != after_status:
                reward += {'normal': 0.0, 'degraded': 0.7, 'blocked': 2.0}[after_status]
            self._red_seen_access[actual_target] = after_status
            if attack_advanced:
                reward += 0.8
                if self.attack_progress[actual_target] == 2:
                    reward += 3.0
        self._prior_red_observation = next_observation
        self.metrics.trajectory.append({
            't': self.t, 'red_kind': kind, 'red_target': actual_target,
            'alert_kind': evidence.alert_kind,
            'evidence_target': evidence.target,
            'severity': round(evidence.severity, 3),
            'corroboration': round(evidence.corroboration, 3),
            'risk_score': round(evidence.risk_score, 3),
            'repeated_alerts': evidence.repeated_alerts,
            'follow_up_target': evidence.follow_up_target,
            'follow_up': None if evidence.follow_up_score is None else round(evidence.follow_up_score, 3),
            'blue_kind': blue_decision.kind, 'blue_target': blue_decision.target,
            'intervention_unnecessary': intervention_unnecessary,
            'resource_status': {resource: self._visibility(resource) for resource in TARGETS},
            'work_events': work_events,
            'red_visible_consequence': after_status,
            'red_reward_visible_proxy': round(reward, 3),
            'blue_lost_work_cum': self.metrics.blue_lost_work,
            'red_lost_work_cum': self.metrics.red_lost_work,
            'attack_progress': dict(self.attack_progress),
        })
        self.t += 1
        return next_observation, reward, self.t >= self.horizon, self.metrics.trajectory[-1]
