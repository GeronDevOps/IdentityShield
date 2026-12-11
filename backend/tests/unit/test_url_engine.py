import socket

import pytest
import requests
from pydantic import ValidationError

from app.detection.heuristic import assess
from app.detection.policy import URLPolicy
from app.detection.url_parser import MAX_URL_LENGTH, InvalidURL, parse_url


@pytest.mark.parametrize(("value", "expected", "registered", "depth"), [
    ("HTTPS://Nubaluna.Example:443/folio?x=y#q", "https://nubaluna.example", "nubaluna.example", 0),
    ("https://área.ejemplo.example", "https://xn--rea-dla.ejemplo.example", "ejemplo.example", 1),
    ("http://localhost:8080/documento", "http://localhost:8080", None, 0),
    ("http://127.0.0.1:80/", "http://127.0.0.1", None, 0),
    ("https://[2001:0db8:0::1]:444/", "https://[2001:db8::1]:444", None, 0),
    ("https://uno.dos.marca.co.uk/", "https://uno.dos.marca.co.uk", "marca.co.uk", 2),
    ("https://uno.marca.github.io/", "https://uno.marca.github.io", "marca.github.io", 1),
])
def test_canonicalization(value: str, expected: str, registered: str | None, depth: int) -> None:
    features = parse_url(value)
    assert features.redacted_input == expected
    assert features.registered_domain == registered
    assert features.subdomains == depth


@pytest.mark.parametrize("value", [
    "", "https://", "https:///caso.example", "https:caso.example", "//caso.example", "caso.example",
    "file:///fixture", "ftp://caso.example", "javascript:fixture", "data:text/plain,fixture",
    " https://caso.example", "https://caso.example/a\nb", "https://caso.example/\u200b",
    "https://caso.example\\parte", "https://caso.example/\0", "https://caso.example/<etiqueta>",
    "https://a:b@c@caso.example", "https://@caso.example", "https://caso%2eexample",
    "https://caso.example/parte%zz", "https://caso.example:", "https://caso.example:0",
    "https://caso.example:65536", "https://caso..example", "https://mal_host.example",
    "https://[::1]extra", "https://[fe80::1%25eth0]", "https://[v1.test]",
    "https://2130706433", "https://127.1", "https://0177.0.0.1", "https://0x7f000001",
    "https://127.0.0.1.", "https://［::1］", "https://example.0x1", "https://a．77",
])
def test_reject_invalid_or_ambiguous(value: str) -> None:
    with pytest.raises(InvalidURL, match="^invalid URL$"):
        parse_url(value)


def test_maximum_length() -> None:
    prefix = "https://ejemplo.example/"
    maximum = prefix + "x" * (MAX_URL_LENGTH - len(prefix))
    assert parse_url(maximum).url_length == MAX_URL_LENGTH
    with pytest.raises(InvalidURL):
        parse_url(maximum + "x")


def test_redaction_and_literal_features() -> None:
    features = parse_url("http://usuario:secreto@127.0.0.1:8081/login/privado?q=valor#referencia")
    assert features.redacted_input == "http://127.0.0.1:8081"
    assert features.userinfo and features.ip_literal and features.auth_terms and features.custom_port
    assert "privado" not in repr(features)
    assert not parse_url("https://normal.example/?login=password#auth").auth_terms
    assert parse_url("https://xn--rea-dla.example/").internationalized_host


def test_deterministic_signals(policy: URLPolicy) -> None:
    legit = assess(parse_url("https://www.nubaluna.example/"), policy)
    assert (legit.score, legit.level, legit.reasons) == (0, "bajo", [])
    suspicious = parse_url("http://fixture:local@nubalunb-login.example:8081/verificar")
    # An exact protected brand followed by a hyphen is a signal, as is a one-edit label.
    assert "brand_similarity" in {r.code for r in assess(parse_url("https://nubalunb.example"), policy).reasons}
    assert "brand_similarity" in {r.code for r in assess(parse_url("https://nubaluna-login.example"), policy).reasons}
    assert "brand_similarity" in {r.code for r in assess(parse_url("https://nubaluna.otro.example"), policy).reasons}
    report = assess(suspicious, policy)
    assert report == assess(suspicious, policy)
    assert (report.score, report.level, report.action) == (56, "alto", "bloquear")
    assert [r.code for r in report.reasons] == ["userinfo", "auth_terms", "plain_http", "custom_port"]


def test_score_saturates_and_thresholds_are_inclusive(policy: URLPolicy) -> None:
    altered = policy.model_dump()
    altered["thresholds"] = {"warn_at": 8, "block_at": 14}
    altered["rules"]["weights"]["userinfo"] = 100
    configured = URLPolicy.model_validate(altered)
    assert assess(parse_url("http://normal.example"), configured).level == "medio"
    assert assess(parse_url("https://normal.example/login"), configured).level == "alto"
    assert assess(parse_url("http://u@normal.example/login"), configured).score == 100


@pytest.mark.parametrize("field", ["missing_weight", "negative_weight", "unordered", "duplicate_brand"])
def test_policy_validation(policy: URLPolicy, field: str) -> None:
    altered = policy.model_dump()
    match field:
        case "missing_weight":
            del altered["rules"]["weights"]["userinfo"]
        case "negative_weight":
            altered["rules"]["weights"]["userinfo"] = -1
        case "unordered":
            altered["thresholds"] = {"warn_at": 60, "block_at": 55}
        case "duplicate_brand":
            altered["rules"]["fictional_brands"] = ["nubaluna", "nubaluna"]
    with pytest.raises(ValidationError):
        URLPolicy.model_validate(altered)


def test_cold_analysis_without_dns_or_connections(monkeypatch: pytest.MonkeyPatch, policy: URLPolicy) -> None:
    import app.detection.url_parser as parser

    attempts: list[str] = []

    def forbidden(*args: object, **kwargs: object) -> None:
        attempts.append("network")
        raise AssertionError("egress during analysis")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(requests.Session, "request", forbidden)
    monkeypatch.setattr(parser, "SUFFIXES", parser.TLDExtract(cache_dir=None, suffix_list_urls=()))
    result = assess(parse_url("https://nubaluna.otro.example/login"), policy)
    assert result.score == 44
    assert attempts == []
