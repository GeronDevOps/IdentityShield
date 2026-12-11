import re
import unicodedata
from dataclasses import dataclass

from app.detection.heuristic import Reason
from app.detection.url_parser import InvalidURL, URLFeatures, parse_url

MAX_MESSAGE_LENGTH = 10_000
MAX_MESSAGE_URLS = 20
MESSAGE_VERSION = "message-1.0.0"
LINK = re.compile(r"(?<![\w@])https?://(?:\[[0-9a-f:.]+\])?[^\s<>\"'\[\]]*", re.IGNORECASE)
MARKDOWN_TARGET = re.compile(r"\]\(\s*https?://", re.IGNORECASE)
EMAIL = re.compile(r"(?<![\w@])[\w.+-]+@[\w.-]+\.[\w-]+", re.UNICODE)
DISPLAY_LABEL = re.compile(r"\[([^\]\n]{1,250})\]\(\s*$")
VISIBLE_DOMAIN = re.compile(r"(?:https?://)?[\w.-]+\.[\w-]+(?::\d+)?", re.IGNORECASE)
SIGNALS = (
    ("credential_request", re.compile(
        r"\b(?:ingres[ae]|introdu[cz]\w*|compart[ae]|env[ií][ae]|proporcion[ae]|enter|send|share)\b"
        r"[^.!?\n]{0,55}\b(?:contraseñ\w*|credencial\w*|clave\w*|código\w*|password\w*|otp)\b"
    ), "El mensaje solicita credenciales o un código de acceso.", 35),
    ("urgency", re.compile(
        r"\b(?:urgente|inmediat\w*|ahora mismo|hoy mismo|últim[oa] aviso|urgent|immediately|right now)\b"
        r"|\b(?:en|within)\s+\d{1,3}\s+(?:minutos?|horas?|minutes?|hours?)\b"
    ), "El mensaje usa expresiones de urgencia o un plazo corto.", 18),
    ("threat", re.compile(
        r"\b(?:suspend\w*|suspensi[oó]n|bloque\w*|cierre de cuenta|cuenta cerrad\w*|"
        r"account closure|account locked|deactivat\w*)\b"
    ), "El mensaje menciona suspensión, bloqueo o cierre de cuenta.", 22),
)


class InvalidMessage(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class MessageLink:
    raw: str
    features: URLFeatures


@dataclass(frozen=True, slots=True)
class MessageSignals:
    reasons: list[Reason]
    links: list[MessageLink]
    invalid_links: int
    links_limited: bool


def normalized_message(value: str) -> str:
    if not 1 <= len(value) <= MAX_MESSAGE_LENGTH or any(
        unicodedata.category(char) in {"Cc", "Cs"} and char not in "\t\r\n" for char in value
    ):
        raise InvalidMessage("invalid message")
    normalized = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Cf").strip()
    if not normalized:
        raise InvalidMessage("invalid message")
    return normalized


def clean_message(text: str) -> str:
    text = LINK.sub(" enlace ", text)
    text = EMAIL.sub(" correo ", text)
    return " ".join(re.sub(r"\d+", " número ", text).casefold().split())


def link_candidate(value: str) -> str:
    value = value.rstrip(".,;:!?")
    for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
        excess = max(0, value.count(closing) - value.count(opening))
        for _ in range(excess):
            if not value.endswith(closing):
                break
            value = value[:-1]
    return value


def different_visible_domain(text: str, position: int, actual: URLFeatures) -> bool:
    label = DISPLAY_LABEL.search(text[max(0, position - 255):position])
    if label is None or not VISIBLE_DOMAIN.fullmatch(label[1]):
        return False
    visible_text = label[1] if "://" in label[1] else f"https://{label[1]}"
    try:
        visible = parse_url(visible_text)
    except InvalidURL:
        return False
    return (visible.registered_domain or visible.host) != (actual.registered_domain or actual.host)


def analyze_message_text(text: str) -> MessageSignals:
    readable = LINK.sub(" ", text.casefold())
    reasons = [Reason(code, description, points) for code, pattern, description, points in SIGNALS
               if pattern.search(readable)]
    links: list[MessageLink] = []
    seen: set[str] = set()
    invalid = 0
    limited = False
    mismatch = False
    candidates = 0
    for match in LINK.finditer(text):
        if text[match.start() - 1:match.start()] == "[" and MARKDOWN_TARGET.match(text, match.end()):
            continue
        if candidates >= MAX_MESSAGE_URLS:
            limited = True
            break
        candidates += 1
        value = link_candidate(match[0])
        try:
            features = parse_url(value)
        except InvalidURL:
            invalid += 1
            continue
        mismatch |= different_visible_domain(text, match.start(), features)
        if value not in seen:
            seen.add(value)
            links.append(MessageLink(value, features))
    if mismatch:
        reasons.append(Reason("domain_mismatch", "El dominio visible de un enlace difiere de su destino.", 30))
    return MessageSignals(reasons, links, invalid, limited)
