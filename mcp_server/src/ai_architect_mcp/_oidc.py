# mcp_server/src/ai_architect_mcp/_oidc.py
"""Minimal OIDC bearer-token verifier with cached JWKS fetch."""

from __future__ import annotations

import time

import httpx
from cachetools import TTLCache
from jose import jwt
from jose.exceptions import JWTError


class OIDCError(Exception):
    """Raised when an OIDC token fails verification."""


class OIDCVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        cache_seconds: int = 300,
        timeout: float = 5.0,
    ) -> None:
        self.issuer = issuer.rstrip("/")
        self.audience = audience
        self._timeout = timeout
        self._jwks_cache: TTLCache[str, dict] = TTLCache(maxsize=1, ttl=cache_seconds)

    def _jwks(self) -> dict:
        cached = self._jwks_cache.get("jwks")
        if cached is not None:
            return cached
        url = f"{self.issuer}/.well-known/jwks.json"
        r = httpx.get(url, timeout=self._timeout)
        r.raise_for_status()
        data = r.json()
        self._jwks_cache["jwks"] = data
        return data

    def verify(self, token: str) -> dict:
        try:
            unverified = jwt.get_unverified_header(token)
            kid = unverified.get("kid")
            if not kid:
                raise OIDCError("missing kid in token header")
            jwks = self._jwks()
            key = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
            if key is None:
                raise OIDCError(f"unknown kid: {kid}")
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"verify_at_hash": False},
            )
            now = time.time()
            if claims.get("exp", 0) < now:
                raise OIDCError("token expired")
            return claims
        except JWTError as exc:
            raise OIDCError(str(exc)) from exc
