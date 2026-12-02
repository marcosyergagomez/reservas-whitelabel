"""Simple in-memory sliding-window rate limiter (per-process)."""

from __future__ import annotations

import ipaddress
import time
from collections import defaultdict

from fastapi import HTTPException, Request


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = defaultdict(list)

    def reset(self) -> None:
        self._hits.clear()

    def hit(self, key: str, *, limit: int, window_seconds: float) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        recent = [t for t in self._hits[key] if t > cutoff]
        if len(recent) >= limit:
            self._hits[key] = recent
            raise HTTPException(
                status_code=429,
                detail="Demasiadas peticiones. Espera un momento e inténtalo de nuevo.",
            )
        recent.append(now)
        self._hits[key] = recent


limiter = SlidingWindowLimiter()

# Direct peers we trust to set X-Forwarded-For (Caddy / Docker bridge / loopback).
_TRUSTED_PROXY_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _is_trusted_proxy(host: str) -> bool:
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(addr in network for network in _TRUSTED_PROXY_NETWORKS)


def client_ip(request: Request) -> str:
    """
    Prefer X-Forwarded-For only when the immediate peer is a private/loopback proxy.
    Otherwise use the socket peer to avoid spoofing if the API is exposed raw.
    """
    peer = request.client.host if request.client is not None else None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and peer and _is_trusted_proxy(peer):
        return forwarded.split(",")[0].strip() or peer
    if peer:
        return peer
    return "unknown"
