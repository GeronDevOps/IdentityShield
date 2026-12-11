from dataclasses import dataclass

from app.detection.policy import RULE_MESSAGES, RecommendedAction, RiskLevel, URLPolicy
from app.detection.url_parser import URLFeatures


@dataclass(frozen=True, slots=True)
class Reason:
    code: str
    description: str
    points: int


@dataclass(frozen=True, slots=True)
class Assessment:
    score: int | None
    level: RiskLevel
    action: RecommendedAction
    reasons: list[Reason]


def near_label(label: str, brand: str) -> bool:
    if label == brand or label.startswith(f"{brand}-") or label.endswith(f"-{brand}"):
        return True
    if len(label) == len(brand):
        return sum(left != right for left, right in zip(label, brand, strict=True)) == 1
    if abs(len(label) - len(brand)) == 1:
        longer, shorter = sorted((label, brand), key=len, reverse=True)
        return any(longer[:index] + longer[index + 1:] == shorter for index in range(len(longer)))
    return False


def resembles_brand(features: URLFeatures, brands: list[str]) -> bool:
    if not features.registered_domain or not features.registered_label:
        return False
    labels = features.host.split(".")[:features.subdomains] + [features.registered_label]
    return any(
        near_label(label, brand)
        for brand in brands
        if features.registered_domain != f"{brand}.example"
        for label in labels
    )


def assess(features: URLFeatures, policy: URLPolicy) -> Assessment:
    rules = policy.rules
    signals = {
        "userinfo": features.userinfo,
        "ip_literal": features.ip_literal,
        "internationalized_host": features.internationalized_host,
        "brand_similarity": resembles_brand(features, rules.fictional_brands),
        "auth_terms": features.auth_terms,
        "subdomains": features.subdomains >= rules.subdomains,
        "separators": features.separators >= rules.separators,
        "long_host": features.host_length >= rules.host_length,
        "long_url": features.url_length >= rules.url_length,
        "plain_http": features.plain_http,
        "custom_port": features.custom_port,
    }
    reasons = [
        Reason(code, RULE_MESSAGES[code], rules.weights[code])
        for code, present in signals.items() if present and rules.weights[code]
    ]
    return assess_reasons(reasons, policy)


def assess_reasons(reasons: list[Reason], policy: URLPolicy) -> Assessment:
    score = min(100, sum(reason.points for reason in reasons))
    if score >= policy.thresholds.block_at:
        return Assessment(score, "alto", "bloquear", reasons)
    if score >= policy.thresholds.warn_at:
        return Assessment(score, "medio", "advertir", reasons)
    return Assessment(score, "bajo", "permitir", reasons)
