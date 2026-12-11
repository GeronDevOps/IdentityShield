import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fido2 import cbor
from fido2.cose import ES256

from app.auth.passkeys import RejectedPasskey, encode_public_key


def test_registration_persists_only_public_es256_cose_parameters() -> None:
    key = ES256.from_cryptography_key(ec.generate_private_key(ec.SECP256R1()).public_key())
    assert set(cbor.decode(encode_public_key(key))) == {1, 3, -1, -2, -3}
    key[-4] = b"parametro-adicional-de-fixture"
    with pytest.raises(RejectedPasskey):
        encode_public_key(key)
