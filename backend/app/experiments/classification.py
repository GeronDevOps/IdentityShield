from collections import Counter

from app.detection.models import ModelLabel


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def metrics(expected: list[ModelLabel], predicted: list[ModelLabel | None]) -> dict:
    pairs = Counter(zip(expected, predicted, strict=True))
    tp = pairs["phishing", "phishing"]
    fn = pairs["phishing", "legitimate"]
    fp = pairs["legitimate", "phishing"]
    tn = pairs["legitimate", "legitimate"]
    positive_abstentions = pairs["phishing", None]
    negative_abstentions = pairs["legitimate", None]
    decided = tp + fn + fp + tn
    return {
        "n": len(expected), "decided": decided, "coverage": ratio(decided, len(expected)),
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "positive_abstentions": positive_abstentions, "negative_abstentions": negative_abstentions,
        "sensitivity": ratio(tp, tp + fn), "precision": ratio(tp, tp + fp),
        "accuracy": ratio(tp + tn, decided), "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "false_positive_rate": ratio(fp, fp + tn), "false_negative_rate": ratio(fn, tp + fn),
        "sensitivity_conservative": ratio(tp, tp + fn + positive_abstentions),
        "f1_conservative": ratio(2 * tp, 2 * tp + fp + fn + positive_abstentions),
    }
