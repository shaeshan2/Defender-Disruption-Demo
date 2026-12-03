"""Fixed, independently acting Blue response policies."""
from simcore import BlueDecision, Evidence


class ImmediateBlue:
    name = 'immediate'
    def __init__(self, threshold: float = 0.58):
        self.threshold = threshold
    def decide(self, evidence: Evidence) -> BlueDecision:
        return BlueDecision('block' if evidence.risk_score >= self.threshold
                            else 'monitor', evidence.target)


class GatherBlue:
    name = 'gather'
    def __init__(self, low: float = 0.43, high: float = 0.83,
                 secondary_threshold: float = 0.60):
        self.low = low
        self.high = high
        self.secondary_threshold = secondary_threshold
    def decide(self, evidence: Evidence) -> BlueDecision:
        if evidence.follow_up_score is not None and \
                evidence.follow_up_score >= self.secondary_threshold:
            return BlueDecision('block', evidence.follow_up_target)
        if evidence.risk_score >= self.high:
            return BlueDecision('block', evidence.target)
        if evidence.risk_score >= self.low:
            return BlueDecision('gather', evidence.target)
        return BlueDecision('monitor', evidence.target)


class StagedBlue:
    name = 'staged'
    def __init__(self, low: float = 0.45, high: float = 0.72,
                 repetition_required: int = 2):
        self.low = low
        self.high = high
        self.repetition_required = repetition_required
    def decide(self, evidence: Evidence) -> BlueDecision:
        if evidence.risk_score >= self.high and \
                evidence.repeated_alerts >= self.repetition_required:
            return BlueDecision('block', evidence.target)
        if evidence.risk_score >= self.low:
            return BlueDecision('restrict', evidence.target)
        return BlueDecision('monitor', evidence.target)


BLUE_POLICIES = {'immediate': ImmediateBlue, 'gather': GatherBlue, 'staged': StagedBlue}
