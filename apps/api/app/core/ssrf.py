"""SSRF protection for user-supplied provider / MCP URLs."""
import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import settings

BLOCKED_HOSTS = {"metadata.google.internal", "169.254.169.254"}
ALWAYS_BLOCKED = [
    ipaddress.ip_network("169.254.0.0/16"),   # link-local / cloud metadata
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("100.100.100.200/32"),  # alibaba metadata
]
PRIVATE_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


class UnsafeURLError(ValueError):
    pass


def _is_private(ip: ipaddress._BaseAddress) -> bool:
    return any(ip in net for net in PRIVATE_RANGES)


def validate_outbound_url(url: str, allow_private: bool | None = None) -> str:
    """Validate a URL that the server will connect to.

    Localhost/private-network endpoints are allowed only when
    ALLOW_PRIVATE_PROVIDER_URLS is true (needed for Ollama, LM Studio, llama.cpp),
    and link-local/metadata addresses are always blocked.
    """
    if allow_private is None:
        allow_private = settings.allow_private_provider_urls
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UnsafeURLError("Only http(s) URLs are allowed")
    if parsed.username or parsed.password:
        raise UnsafeURLError("Credentials must not be embedded in URLs")
    host = parsed.hostname
    if not host:
        raise UnsafeURLError("URL has no host")
    if host.lower() in BLOCKED_HOSTS:
        raise UnsafeURLError("Host is blocked")
    try:
        addrs = {info[4][0] for info in socket.getaddrinfo(host, parsed.port or 80)}
    except socket.gaierror as exc:
        raise UnsafeURLError(f"Cannot resolve host: {exc}") from exc
    for addr in addrs:
        ip = ipaddress.ip_address(addr)
        if any(ip in net for net in ALWAYS_BLOCKED):
            raise UnsafeURLError("Address is blocked")
        if ip.is_multicast:
            raise UnsafeURLError("Multicast addresses are not allowed")
        is_private = _is_private(ip) or ip.is_loopback
        if not allow_private and is_private:
            raise UnsafeURLError("Private network addresses are not allowed")
        if ip.is_reserved and not is_private:
            raise UnsafeURLError("Address is not routable")
    return url


def is_local_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in ("localhost", "::1"):
        return True
    try:
        return ipaddress.ip_address(host).is_private
    except ValueError:
        return False
