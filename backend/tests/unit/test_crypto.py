import pytest
from cryptography.fernet import Fernet, InvalidToken

from app.persistence.crypto import Crypto
from app.settings import Settings


@pytest.fixture
def old_key():
    return Fernet.generate_key().decode()


@pytest.fixture
def new_key():
    return Fernet.generate_key().decode()


def test_round_trip_stores_a_plain_fernet_token(old_key):
    token = Crypto([old_key]).encrypt("private text")

    assert "private text" not in token
    assert Fernet(old_key).decrypt(token) == b"private text"
    assert Crypto([old_key]).decrypt(token) == "private text"


def test_old_key_tokens_decrypt_and_rotate(old_key, new_key):
    token = Crypto([old_key]).encrypt("private text")
    both = Crypto([new_key, old_key])

    assert both.decrypt(token) == "private text"
    rotated = both.rotate(token)
    assert Crypto([new_key]).decrypt(rotated) == "private text"
    assert both.key_id != Crypto([old_key]).key_id


def test_tampered_token_raises(old_key):
    crypto = Crypto([old_key])
    token = crypto.encrypt("private text")

    with pytest.raises(InvalidToken):
        crypto.decrypt(token[:-4] + ("AAAA" if token[-4:] != "AAAA" else "BBBB"))


def test_no_keys_is_rejected():
    with pytest.raises(ValueError):
        Crypto([])


@pytest.mark.parametrize(
    ("encryption_keys", "expected"),
    [(None, ["old"]), ("", ["old"]), ("new, older", ["new", "older"])],
)
def test_keys_fall_back_to_the_v2_variable(encryption_keys, expected):
    settings = Settings(
        _env_file=None,
        database_url="sqlite://",
        google_api_key="unused",
        secret_key="unused",
        encryption_key="old",
        encryption_keys=encryption_keys,
    )

    assert settings.fernet_keys == expected
