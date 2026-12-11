from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.api import Username

BootstrapToken = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]
EncodedId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=1400)]
EncodedData = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=4096)]


class IAMInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PasskeyLoginOptions(IAMInput):
    username: Username


class PasskeyRegisterOptions(PasskeyLoginOptions):
    bootstrap_token: BootstrapToken = Field(repr=False)


class RegistrationData(IAMInput):
    clientDataJSON: EncodedData = Field(repr=False)
    attestationObject: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=10240, repr=False)]


class AssertionData(IAMInput):
    clientDataJSON: EncodedData = Field(repr=False)
    authenticatorData: EncodedData = Field(repr=False)
    signature: EncodedData = Field(repr=False)
    userHandle: EncodedId | None = Field(default=None, repr=False)


class CredentialEnvelope(IAMInput):
    type: Literal["public-key"]
    id: EncodedId = Field(repr=False)
    rawId: EncodedId = Field(repr=False)


class RegistrationCredential(CredentialEnvelope):
    response: RegistrationData


class AssertionCredential(CredentialEnvelope):
    response: AssertionData


class RegisterVerification(IAMInput):
    flow_id: UUID
    bootstrap_token: BootstrapToken = Field(repr=False)
    credential: RegistrationCredential = Field(repr=False)


class LoginVerification(IAMInput):
    flow_id: UUID
    credential: AssertionCredential = Field(repr=False)


class CeremonyOptions(BaseModel):
    flow_id: UUID
    publicKey: dict


class PortalIdentity(BaseModel):
    username: str
    role: Literal["user"] = "user"
    auth_mode: Literal["password", "passkey_only"]
    csrf_token: str


class SessionView(BaseModel):
    id: UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    current: bool


class AdminSessionView(SessionView):
    username: str


class AdminSessionPage(BaseModel):
    items: list[AdminSessionView]
    next_offset: int | None
