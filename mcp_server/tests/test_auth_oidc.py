# mcp_server/tests/test_auth_oidc.py
"""Tests for OIDC verification (mocked JWKS endpoint)."""

import time

import pytest
from jose import jwk, jwt

from ai_architect_mcp._oidc import OIDCError, OIDCVerifier


# ------------------------- helpers ---------------------------------------- #


@pytest.fixture()
def keypair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    priv_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return priv_pem, pub_pem


def _jwks(pub_pem: bytes, kid: str = "k1") -> dict:
    pub = jwk.construct(pub_pem, algorithm="RS256")
    j = pub.to_dict()
    j["kid"] = kid
    j["alg"] = "RS256"
    j["use"] = "sig"
    return {"keys": [j]}


def _token(priv_pem: bytes, *, kid: str = "k1", **claims) -> str:
    headers = {"kid": kid, "alg": "RS256"}
    return jwt.encode(claims, priv_pem, algorithm="RS256", headers=headers)


# ------------------------- tests ------------------------------------------ #


def test_valid_token_returns_subject(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    claims = v.verify(
        _token(
            priv,
            iss="https://idp.example",
            aud="aia-mcp",
            sub="user-123",
            exp=int(time.time()) + 60,
        )
    )
    assert claims["sub"] == "user-123"


def test_expired_token_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(
            _token(
                priv,
                iss="https://idp.example",
                aud="aia-mcp",
                sub="x",
                exp=int(time.time()) - 60,
            )
        )


def test_wrong_audience_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(
            _token(
                priv,
                iss="https://idp.example",
                aud="someone-else",
                sub="x",
                exp=int(time.time()) + 60,
            )
        )


def test_unknown_kid_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(
        url="https://idp.example/.well-known/jwks.json", json=_jwks(pub, kid="other")
    )
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(
            _token(
                priv,
                kid="not-other",
                iss="https://idp.example",
                aud="aia-mcp",
                sub="x",
                exp=int(time.time()) + 60,
            )
        )
