import pytest

from app.core.ssrf import UnsafeURLError, is_local_url, validate_outbound_url


def test_public_url_allowed():
    assert validate_outbound_url("https://api.openai.com/v1", allow_private=False)


def test_localhost_allowed_only_for_local_mode():
    assert validate_outbound_url("http://localhost:11434/v1", allow_private=True)
    assert validate_outbound_url("http://127.0.0.1:1234/v1", allow_private=True)
    with pytest.raises(UnsafeURLError):
        validate_outbound_url("http://127.0.0.1:1234/v1", allow_private=False)


def test_metadata_address_always_blocked():
    for url in ("http://169.254.169.254/latest/meta-data", "http://metadata.google.internal/"):
        with pytest.raises(UnsafeURLError):
            validate_outbound_url(url, allow_private=True)


def test_bad_schemes_and_embedded_credentials():
    with pytest.raises(UnsafeURLError):
        validate_outbound_url("file:///etc/passwd")
    with pytest.raises(UnsafeURLError):
        validate_outbound_url("http://user:pass@example.com")


def test_is_local_url():
    assert is_local_url("http://localhost:1234/v1")
    assert is_local_url("http://192.168.1.20:8080/v1")
    assert not is_local_url("https://api.openai.com/v1")
