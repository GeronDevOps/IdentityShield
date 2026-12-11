import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.detection.message_text import clean_message
from app.detection.url_parser import URLFeatures

FEATURE_VERSIONS = {"url": "url-ml-1.0.0", "message": "message-ml-1.0.0"}
WORD = re.compile(r"\b[^\W\d_]{2,}\b")


@dataclass(frozen=True, slots=True)
class ModelInput:
    text: str
    lexical: tuple[int, ...] = ()
    eligible: bool = True


def url_input(raw: str, features: URLFeatures) -> ModelInput:
    path = unicodedata.normalize("NFC", urlsplit(raw).path or "/")
    return ModelInput(features.redacted_input + path, (
        features.url_length, features.host_length, features.subdomains, features.separators,
        int(features.ip_literal), int(features.internationalized_host), int(features.userinfo),
        int(features.auth_terms), int(features.plain_http), int(features.custom_port),
    ))


def message_input(normalized: str) -> ModelInput:
    text = clean_message(normalized)
    eligible = len(WORD.findall(text)) >= 3
    return ModelInput(text, eligible=eligible)
