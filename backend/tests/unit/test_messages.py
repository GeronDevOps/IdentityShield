import socket

import pytest
import requests

from app.detection.fusion import combine
from app.detection.heuristic import Assessment
from app.detection.message_text import InvalidMessage, analyze_message_text, normalized_message
from app.detection.model_features import message_input
from app.detection.models import ModelRegistry, Prediction


@pytest.mark.parametrize("value", ["", " \n\t", "\u200b", "texto\0", "abc\ud800", "á" * 10001])
def test_invalid_messages(value: str) -> None:
    with pytest.raises(InvalidMessage):
        normalized_message(value)


def test_legitimate_and_suspicious_without_links() -> None:
    normal = analyze_message_text(normalized_message("La biblioteca abre mañana. Hay una colección nueva 📚."))
    assert normal.reasons == [] and normal.links == []
    suspicious = analyze_message_text(normalized_message("Ingresa tu contrasen\u0303a urgente o se suspenderá la cuenta."))
    assert {reason.code for reason in suspicious.reasons} == {"credential_request", "urgency", "threat"}
    assert suspicious.links == []
    assert normalized_message("á" * 10000) == "á" * 10000


def test_link_redaction_dedup_domain_mismatch_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("unexpected egress from message analysis")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(requests.Session, "request", forbidden)
    message = normalized_message(
        "[https://nubaluna.example](https://otro.example/borrador?token=privado) "
        "https://[2001:db8::1]/folio. https://[2001:db8::1]/folio https://mal_host.example"
    )
    signals = analyze_message_text(message)
    assert [link.features.redacted_input for link in signals.links] == ["https://otro.example", "https://[2001:db8::1]"]
    assert signals.invalid_links == 1
    assert [reason.code for reason in signals.reasons] == ["domain_mismatch"]
    assert "privado" not in message_input(message).text
    limited = analyze_message_text(" ".join(f"https://caso{number}.example" for number in range(21)))
    assert len(limited.links) == 20 and limited.links_limited


def test_hybrid_is_monotonic_and_fixture_cannot_change_policy() -> None:
    low = Assessment(0, "bajo", "permitir", [])
    high = Assessment(70, "alto", "bloquear", [])
    fixture = Prediction("evaluado", "message-fixture", "phishing", "margen_svm", 0.6, "fixture")
    authorized = Prediction("evaluado", "message-local", "phishing", "margen_svm", 0.6, "authorized")
    negative = Prediction("evaluado", "message-local", "legitimate", "logit", -0.6, "authorized")
    assert combine(low, fixture).level == "bajo" and combine(low, fixture).disagreement is True
    assert combine(low, authorized).level == "medio"
    assert combine(high, negative).action == "bloquear" and combine(high, negative).disagreement is True
    assert combine(low, ModelRegistry().predict("message", message_input("hola"))).level == "bajo"
