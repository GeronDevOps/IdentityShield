from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HEURISTIC_VERSION = "url-1.0.0"
RiskLevel = Literal["bajo", "medio", "alto", "indeterminado"]
RecommendedAction = Literal["permitir", "advertir", "bloquear"]
Weight = Annotated[int, Field(strict=True, ge=0, le=100)]
HostnameLabel = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{3,30}[a-z0-9]$")]


class Thresholds(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    warn_at: Annotated[int, Field(ge=1, le=99)]
    block_at: Annotated[int, Field(ge=2, le=100)]

    @model_validator(mode="after")
    def validate_order(self) -> "Thresholds":
        if self.warn_at >= self.block_at:
            raise ValueError("threshold order")
        return self


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    weights: dict[str, Weight]
    fictional_brands: Annotated[list[HostnameLabel], Field(min_length=1, max_length=10)]
    host_length: Annotated[int, Field(ge=16, le=253)]
    url_length: Annotated[int, Field(ge=64, le=2048)]
    subdomains: Annotated[int, Field(ge=1, le=20)]
    separators: Annotated[int, Field(ge=1, le=30)]

    @model_validator(mode="after")
    def validate_rules(self) -> "Rules":
        if set(self.weights) != set(RULE_MESSAGES):
            raise ValueError("unknown or incomplete weights")
        if len(set(self.fictional_brands)) != len(self.fictional_brands):
            raise ValueError("duplicate brands")
        return self


class URLPolicy(BaseModel):
    version: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9.-]{0,39}$")]
    thresholds: Thresholds
    rules: Rules


RULE_MESSAGES = {
    "userinfo": "La autoridad contiene información de usuario antes del host.",
    "ip_literal": "El destino está expresado como una dirección IP literal.",
    "internationalized_host": "El host contiene etiquetas internacionalizadas (IDNA).",
    "brand_similarity": "El dominio registrable o un subdominio se parece a una marca ficticia del laboratorio.",
    "auth_terms": "El host o la ruta contiene términos asociados a autenticación.",
    "subdomains": "La cantidad de subdominios alcanza el umbral de la política.",
    "separators": "La cantidad de separadores en el host alcanza el umbral de la política.",
    "long_host": "La longitud del host alcanza el umbral de la política.",
    "long_url": "La longitud de la URL alcanza el umbral de la política.",
    "plain_http": "La URL declara HTTP sin cifrado de transporte.",
    "custom_port": "El puerto es distinto del predeterminado del esquema.",
}
