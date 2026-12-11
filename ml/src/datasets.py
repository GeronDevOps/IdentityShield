import csv
import io
import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.detection.message_text import normalized_message
from app.detection.model_features import ModelInput, message_input, url_input
from app.detection.models import SHA256, ModelLabel, Task
from app.detection.url_parser import parse_url

BASE_HEADER = ("sample_id", "text", "label", "group_id", "source")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
MAX_DATA_BYTES = 128 * 1024 * 1024
MAX_ROWS = 50_000


class DatasetError(ValueError):
    pass


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reference: Annotated[str, Field(min_length=4, max_length=500)]
    license: Annotated[str, Field(min_length=3, max_length=250)]
    language: Annotated[str, Field(min_length=2, max_length=120)]


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    task: Task
    kind: Literal["fixture", "authorized"]
    version: Annotated[str, Field(min_length=1, max_length=60)]
    sha256: SHA256
    sources: Annotated[dict[str, Source], Field(min_length=1, max_length=30)]
    review_reference: Annotated[str, Field(min_length=5, max_length=500)]
    no_personal_data_reviewed: Literal[True]
    limitations: Annotated[str, Field(min_length=10, max_length=1500)]


@dataclass(frozen=True, slots=True)
class Sample:
    case: str
    features: ModelInput
    label: ModelLabel
    group: str
    source: str
    input_text: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class Dataset:
    manifest: Manifest
    samples: list[Sample]
    input_rows: int


class Components:
    def __init__(self) -> None:
        self.parent: dict[tuple[str, str], tuple[str, str]] = {}

    def root(self, key: tuple[str, str]) -> tuple[str, str]:
        self.parent.setdefault(key, key)
        while self.parent[key] != key:
            self.parent[key] = self.parent[self.parent[key]]
            key = self.parent[key]
        return key

    def join(self, left: tuple[str, str], right: tuple[str, str]) -> None:
        first, second = sorted((self.root(left), self.root(right)))
        self.parent[second] = first


def digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def prepare(task: Task, text: str) -> tuple[ModelInput, str, str]:
    if task == "url":
        url = parse_url(text)
        features = url_input(text, url)
        return features, features.text, url.registered_domain or url.host
    normalized = normalized_message(text)
    features = message_input(normalized)
    canonical = " ".join(normalized.casefold().split())
    template = " ".join(re.findall(r"\w+", features.text)) or canonical
    return features, canonical, template


def load_dataset(csv_path: Path, manifest_path: Path, task: Task, *, retain_input: bool = False) -> Dataset:
    with manifest_path.open("rb") as stream:
        manifest = Manifest.model_validate_json(stream.read(65_537))
    if manifest.task != task or any(not IDENTIFIER.fullmatch(source) for source in manifest.sources):
        raise DatasetError("La tarea o las fuentes del manifiesto son inválidas.")
    with csv_path.open("rb") as stream:
        data = stream.read(MAX_DATA_BYTES + 1)
    if len(data) > MAX_DATA_BYTES or sha256(data).hexdigest() != manifest.sha256:
        raise DatasetError("El tamaño o SHA-256 del CSV difiere del manifiesto.")
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = tuple(next(reader, []))
    if header not in (BASE_HEADER, (*BASE_HEADER, "collected_at")):
        raise DatasetError("El encabezado del CSV no cumple el contrato.")

    ids: set[str] = set()
    canonical_rows: dict[str, Sample] = {}
    components = Components()
    rows = 0
    for rows, row in enumerate(reader, 1):
        if rows > MAX_ROWS or len(row) != len(header):
            raise DatasetError(f"Longitud de fila o tamaño inválido en la fila {rows}.")
        case, text, label, group, source, *collected = row
        if (not IDENTIFIER.fullmatch(case) or case in ids or not IDENTIFIER.fullmatch(group)
                or source not in manifest.sources or label not in {"phishing", "legitimate"}):
            raise DatasetError(f"Metadatos inválidos en la fila {rows}.")
        ids.add(case)
        try:
            if collected and collected[0]:
                datetime.fromisoformat(collected[0])
            features, canonical, inferred = prepare(task, text)
        except ValueError:
            raise DatasetError(f"Entrada inválida en la fila {rows}.") from None
        components.join(("declared", group), ("inferred", digest(inferred)))
        canonical_hash = digest(canonical)
        components.join(("declared", group), ("canonical", canonical_hash))
        if existing := canonical_rows.get(canonical_hash):
            if existing.label != label:
                raise DatasetError(f"Etiquetas en conflicto para un duplicado en la fila {rows}.")
        else:
            canonical_rows[canonical_hash] = Sample(digest(case)[:24], features, label, group, source,
                                                    input_text=text if retain_input else None)

    if not canonical_rows:
        raise DatasetError("El conjunto no contiene muestras utilizables.")
    samples = [
        replace(sample, group=digest(":".join(components.root(("declared", sample.group))))[:24])
        for sample in canonical_rows.values()
    ]
    return Dataset(manifest, sorted(samples, key=lambda sample: sample.case), rows)
