from datetime import UTC, datetime, timedelta
from logging import getLogger
from urllib.parse import urlsplit
from uuid import UUID

from fido2 import cbor
from fido2.cose import ES256, CoseKey
from fido2.server import Fido2Server
from fido2.webauthn import (
    Aaguid,
    AttestationConveyancePreference,
    AttestedCredentialData,
    AuthenticationResponse,
    PublicKeyCredentialParameters,
    PublicKeyCredentialRpEntity,
    PublicKeyCredentialType,
    PublicKeyCredentialUserEntity,
    RegistrationResponse,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.audit import audit_auth
from app.auth.sessions import token_hash
from app.models.records import PasskeyCredential, PasskeyEnrollment, User, WebAuthnChallenge
from app.schemas.iam import CeremonyOptions, LoginVerification, RegisterVerification

RP_ID = "localhost"
TTL = timedelta(seconds=120)
CHANNEL = "portal_passkey"
VERIFICATION_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, AssertionError, OverflowError)
getLogger("fido2.server").setLevel("WARNING")


class RejectedPasskey(Exception):
    pass


def server_for(origin: str) -> Fido2Server:
    if urlsplit(origin).hostname != RP_ID:
        raise ValueError("WebAuthn requiere el origen de localhost configurado")
    server = Fido2Server(PublicKeyCredentialRpEntity(name="Laboratorio Lumenvalle", id=RP_ID),
                         attestation=AttestationConveyancePreference.NONE,
                         verify_origin=lambda actual: actual == origin)
    server.allowed_algorithms = [PublicKeyCredentialParameters(type=PublicKeyCredentialType.PUBLIC_KEY,
                                                               alg=ES256.ALGORITHM)]
    server.timeout = int(TTL.total_seconds() * 1000)
    return server


def eligible_user(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username, User.active.is_(True),
                                        User.role == "user", User.auth_mode == "passkey_only"))


def active_grant(db: Session, user_id: UUID, token: str) -> PasskeyEnrollment:
    grant = db.scalar(select(PasskeyEnrollment).where(
        PasskeyEnrollment.user_id == user_id, PasskeyEnrollment.token_hash == token_hash(token),
    ).with_for_update())
    if grant is None or grant.consumed_at is not None or grant.expires_at <= datetime.now(UTC):
        raise RejectedPasskey
    return grant


def new_flow(db: Session, *, operation: str, state: dict, options: dict,
             user: User | None, generation: UUID | None = None) -> CeremonyOptions:
    flow = WebAuthnChallenge(
        user_id=user.id if user else None, enrollment_generation=generation, operation=operation,
        state=state, expires_at=datetime.now(UTC) + TTL,
    )
    db.add(flow)
    db.flush()
    return CeremonyOptions(flow_id=flow.id, publicKey=options["publicKey"])


def consume(db: Session, flow_id: UUID, operation: str) -> tuple[WebAuthnChallenge, dict]:
    flow = db.scalar(select(WebAuthnChallenge).where(
        WebAuthnChallenge.id == flow_id, WebAuthnChallenge.operation == operation,
    ).with_for_update())
    now = datetime.now(UTC)
    if flow is None or flow.consumed_at is not None or flow.expires_at <= now:
        raise RejectedPasskey
    state = flow.state
    flow.state = {}
    flow.consumed_at = now
    return flow, state


def begin_enrollment(db: Session, server: Fido2Server, username: str, token: str) -> CeremonyOptions:
    user = eligible_user(db, username)
    if user is None:
        raise RejectedPasskey
    grant = active_grant(db, user.id, token)
    options, state = server.register_begin(
        PublicKeyCredentialUserEntity(name=user.username, display_name="Cuenta de laboratorio", id=user.id.bytes),
        resident_key_requirement=ResidentKeyRequirement.REQUIRED,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return new_flow(db, operation="register", state=state, options=dict(options), user=user,
                    generation=grant.generation)


def encode_public_key(key: CoseKey) -> bytes:
    if (type(key) is not ES256 or set(key) != {1, 3, -1, -2, -3}
            or key[1] != 2 or key[-1] != 1
            or any(not isinstance(key[index], bytes) or len(key[index]) != 32 for index in (-2, -3))):
        raise RejectedPasskey
    return cbor.encode(key)


def complete_enrollment(db: Session, server: Fido2Server, body: RegisterVerification) -> User:
    flow, state = consume(db, body.flow_id, "register")
    user = db.get(User, flow.user_id) if flow.user_id else None
    if user is None or not user.active or user.role != "user" or user.auth_mode != "passkey_only":
        raise RejectedPasskey
    grant = active_grant(db, user.id, body.bootstrap_token)
    if grant.generation != flow.enrollment_generation or body.credential.id != body.credential.rawId:
        raise RejectedPasskey
    try:
        registration = RegistrationResponse.from_dict(body.credential.model_dump())
        if registration.response.client_data.cross_origin:
            raise RejectedPasskey
        authenticator = server.register_complete(state, registration)
        credential = authenticator.credential_data
        if credential is None or credential.credential_id != registration.raw_id:
            raise RejectedPasskey
        public_key = encode_public_key(credential.public_key)
    except VERIFICATION_ERRORS:
        raise RejectedPasskey from None
    try:
        with db.begin_nested():
            db.add(PasskeyCredential(user_id=user.id, credential_id=credential.credential_id,
                                     public_key=public_key, sign_count=authenticator.counter,
                                     created_at=datetime.now(UTC)))
            db.flush()
    except IntegrityError:
        raise RejectedPasskey from None
    grant.consumed_at = datetime.now(UTC)
    return user


def begin_login(db: Session, server: Fido2Server, username: str) -> CeremonyOptions:
    user = eligible_user(db, username)
    options, state = server.authenticate_begin(user_verification=UserVerificationRequirement.REQUIRED)
    return new_flow(db, operation="login", state=state, options=dict(options), user=user)


def complete_login(db: Session, server: Fido2Server, body: LoginVerification) -> User:
    flow, state = consume(db, body.flow_id, "login")
    user = db.get(User, flow.user_id) if flow.user_id else None
    if (user is None or not user.active or user.role != "user" or user.auth_mode != "passkey_only"
            or body.credential.id != body.credential.rawId):
        raise RejectedPasskey
    try:
        assertion = AuthenticationResponse.from_dict(body.credential.model_dump())
        if assertion.response.client_data.cross_origin or assertion.response.user_handle != user.id.bytes:
            raise RejectedPasskey
        stored = db.scalar(select(PasskeyCredential).where(
            PasskeyCredential.user_id == user.id, PasskeyCredential.credential_id == assertion.raw_id,
        ).with_for_update())
        if stored is None:
            raise RejectedPasskey
        key = CoseKey.parse(cbor.decode(stored.public_key))
        registered = AttestedCredentialData.create(Aaguid.NONE, stored.credential_id, key)
        server.authenticate_complete(state, [registered], assertion)
        counter = assertion.response.authenticator_data.counter
    except VERIFICATION_ERRORS:
        raise RejectedPasskey from None
    if (counter or stored.sign_count) and counter <= stored.sign_count:
        audit_auth(db, "passkey_counter_anomaly", user, channel=CHANNEL)
        raise RejectedPasskey
    stored.sign_count = counter
    stored.last_used_at = datetime.now(UTC)
    return user
