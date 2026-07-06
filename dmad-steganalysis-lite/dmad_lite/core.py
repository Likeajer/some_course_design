from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional


EXPERT_ORDER = ("BaseExpert", "CoverAgg", "CoverMild", "StegoAgg")


@dataclass(frozen=True)
class ArbitrationResult:
    sample_id: str
    shape: str
    label: int
    source: str
    prob_stego: Optional[float] = None


def _label(value: Any) -> Optional[int]:
    try:
        v = int(value)
    except Exception:
        return None
    return v if v in (0, 1) else None


def _prob(value: Any, default: float = 0.5) -> float:
    try:
        p = float(value)
    except Exception:
        return default
    return max(0.0, min(1.0, p))


def vote_shape(labels: Iterable[int]) -> str:
    labs = [_label(x) for x in labels]
    labs = [x for x in labs if x in (0, 1)]
    if len(labs) != 4:
        return "unparsed"
    stego = sum(labs)
    if stego in (0, 4):
        return "all_agree"
    if stego in (1, 3):
        return "split_3_1"
    if stego == 2:
        return "split_2_2"
    return "other"


def majority_label(labels: Iterable[int]) -> Optional[int]:
    labs = [_label(x) for x in labels]
    labs = [x for x in labs if x in (0, 1)]
    if not labs:
        return None
    stego = sum(labs)
    cover = len(labs) - stego
    if stego == cover:
        return None
    return 1 if stego > cover else 0


class ToyTieJudge:
    """Small deterministic surrogate for a domain-calibrated tie MLP.

    The full project trains this judge on dev-domain disagreement samples. This
    class only preserves the interface and the BaseExpert-aware fusion behavior.
    """

    def __init__(self, threshold: float = 0.50) -> None:
        self.threshold = float(threshold)

    def predict_proba(self, experts: Mapping[str, Mapping[str, Any]]) -> float:
        base = _prob(experts.get("BaseExpert", {}).get("prob_stego"))
        cover_agg = _prob(experts.get("CoverAgg", {}).get("prob_stego"))
        cover_mild = _prob(experts.get("CoverMild", {}).get("prob_stego"))
        stego_agg = _prob(experts.get("StegoAgg", {}).get("prob_stego"))
        mean_prob = (base + cover_agg + cover_mild + stego_agg) / 4.0
        contrast = stego_agg - ((cover_agg + cover_mild) / 2.0)
        score = 0.55 * base + 0.30 * mean_prob + 0.15 * (0.5 + contrast / 2.0)
        return max(0.0, min(1.0, score))

    def predict(self, experts: Mapping[str, Mapping[str, Any]]) -> tuple[int, float]:
        p = self.predict_proba(experts)
        return (1 if p >= self.threshold else 0), p


def arbitrate_sample(
    sample: Mapping[str, Any],
    tie_judge: Optional[ToyTieJudge] = None,
) -> ArbitrationResult:
    experts = sample.get("experts", {})
    if not isinstance(experts, Mapping):
        experts = {}

    labels = [_label(experts.get(name, {}).get("label")) for name in EXPERT_ORDER]
    shape = vote_shape([x for x in labels if x in (0, 1)])
    sample_id = str(sample.get("id", "sample"))

    maj = majority_label([x for x in labels if x in (0, 1)])
    if shape in {"all_agree", "split_3_1"} and maj in (0, 1):
        return ArbitrationResult(sample_id, shape, int(maj), "round0_majority")

    if shape == "split_2_2":
        judge = tie_judge or ToyTieJudge()
        pred, prob = judge.predict(experts)
        return ArbitrationResult(sample_id, shape, int(pred), "tie_mlp_gate", prob)

    base = _label(experts.get("BaseExpert", {}).get("label"))
    if base in (0, 1):
        return ArbitrationResult(sample_id, shape, int(base), "baseexpert_fallback")

    return ArbitrationResult(sample_id, shape, 0, "default_cover_fallback")

