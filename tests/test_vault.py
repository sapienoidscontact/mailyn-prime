"""
Vault encrypt/decrypt round-trip tests.
These run without a database or live LLM — pure unit tests.
"""
import os
import pytest
from cryptography.fernet import Fernet


def _make_fernet():
    key = Fernet.generate_key().decode()
    os.environ["FERNET_KEY"] = key
    from backend.modules.api_keys import vault
    vault._fernet_instance = None  # reset cached instance
    return key


def test_fernet_roundtrip():
    _make_fernet()
    from backend.modules.api_keys.vault import _fernet
    f = _fernet()
    plaintext = "test-api-key-value-12345"
    encrypted = f.encrypt(plaintext.encode()).decode()
    assert encrypted != plaintext
    decrypted = f.decrypt(encrypted.encode()).decode()
    assert decrypted == plaintext


def test_fernet_requires_key():
    os.environ.pop("FERNET_KEY", None)
    from backend.modules.api_keys import vault
    vault._fernet_instance = None
    with pytest.raises(RuntimeError, match="FERNET_KEY"):
        vault._fernet()


def test_fernet_different_keys_reject():
    _make_fernet()
    from backend.modules.api_keys.vault import _fernet
    f1 = _fernet()
    ciphertext = f1.encrypt(b"secret")

    key2 = Fernet.generate_key()
    f2 = Fernet(key2)
    from cryptography.fernet import InvalidToken
    with pytest.raises(InvalidToken):
        f2.decrypt(ciphertext)
