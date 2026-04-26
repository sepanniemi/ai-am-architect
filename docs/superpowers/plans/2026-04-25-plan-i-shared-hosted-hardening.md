# Plan I — Shared hosted hardening (OIDC + webhooks + SIEM + Helm)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Graduate ai-architect-mcp from laptop-only to a multi-architect, internally-hosted service. Replace the laptop bypasses with: OIDC bearer-token auth (corporate IdP), External Secrets Operator (ESO) for vault-backed credentials, an HTTP webhook endpoint for SCM-driven incremental refresh, and SIEM-shipping audit instead of local files. Ship a Helm chart that deploys all of the above to internal Kubernetes. End state: a Helm-installed instance authenticates real users via OIDC, refreshes via webhooks, and emits audit rows to the corporate SIEM — same Python codebase as Plan B, only config and packaging differ.

**Architecture:** No changes to MCP tool semantics; this plan is pure deployment hardening. `auth.py` gains an `OIDCAuth` implementation that fetches and caches JWKS, verifies the token, and pulls user identity from claims. The webhook endpoint is a new HTTP route mounted alongside the MCP transport that calls the SCM adapter's `verify_webhook` and triggers `refresh_repo_via_scm`. `audit.py` gains a pluggable `Sink` — file in laptop mode, HTTP-batch in shared mode. The Helm chart is a single application chart with subtemplates for Deployment, Service, Ingress, PVC, ServiceMonitor, NetworkPolicy, External Secrets, and a backup CronJob.

**Tech Stack:** Python 3.11+, `python-jose[cryptography]>=3.3` (JWT verification + JWKS), `cachetools` (JWKS cache), `aiohttp>=3.9` (webhook server) or extend the existing Streamable HTTP transport's underlying ASGI app, `helm 3.14+`, External Secrets Operator (CRDs), Prometheus Operator (CRD: ServiceMonitor). No client-side changes.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §9.1 (auth modes incl. OIDC), §9.5 (webhook trigger mode), §12 (compliance: vault, SIEM, no PAT persistence), §13.2 (shared hosted mode), §16.1 (auth-mode tests, webhook tests, PAT pass-through).

## Dependencies

- **All v0 plans (A–H) complete.** Plan I changes only `auth.py`, `audit.py`, the SCM webhook handler, and adds the Helm chart.

## File structure

| Path | Responsibility |
|---|---|
| `mcp_server/src/ai_architect_mcp/auth.py` | (modify) implement OIDC mode |
| `mcp_server/src/ai_architect_mcp/_oidc.py` | JWKS fetch + JWT verify |
| `mcp_server/src/ai_architect_mcp/audit.py` | (modify) pluggable sinks |
| `mcp_server/src/ai_architect_mcp/_audit_sinks.py` | File + HTTP batch sinks |
| `mcp_server/src/ai_architect_mcp/webhook.py` | `POST /webhook/<scm>` handler |
| `mcp_server/src/ai_architect_mcp/_secrets.py` | Resolve `vault://...` token refs at start-up |
| `mcp_server/src/ai_architect_mcp/server.py` | (modify) mount webhook route, gate by mode |
| `mcp_server/tests/test_auth_oidc.py` | OIDC verification with mocked JWKS |
| `mcp_server/tests/test_webhook.py` | End-to-end webhook reindex |
| `mcp_server/tests/test_audit_sinks.py` | File + HTTP-batch sink tests |
| `deploy/helm/ai-architect-mcp/Chart.yaml` | Helm chart metadata |
| `deploy/helm/ai-architect-mcp/values.yaml` | Default values |
| `deploy/helm/ai-architect-mcp/templates/deployment.yaml` | App pod |
| `deploy/helm/ai-architect-mcp/templates/service.yaml` | ClusterIP service |
| `deploy/helm/ai-architect-mcp/templates/ingress.yaml` | TLS ingress |
| `deploy/helm/ai-architect-mcp/templates/pvc.yaml` | Index DB volume |
| `deploy/helm/ai-architect-mcp/templates/configmap.yaml` | `config.yaml` rendered |
| `deploy/helm/ai-architect-mcp/templates/externalsecret.yaml` | ESO ExternalSecret |
| `deploy/helm/ai-architect-mcp/templates/servicemonitor.yaml` | Prometheus scrape (optional) |
| `deploy/helm/ai-architect-mcp/templates/networkpolicy.yaml` | Ingress + egress allowlist |
| `deploy/helm/ai-architect-mcp/templates/backup-cronjob.yaml` | Nightly DB backup to S3 |
| `deploy/helm/ai-architect-mcp/templates/_helpers.tpl` | Common labels, names |

---

## Task 1: Add OIDC dependencies

**Files:**
- Modify: `mcp_server/pyproject.toml`

- [ ] **Step 1: Add deps**

```toml
"python-jose[cryptography]>=3.3",
"cachetools>=5.3",
```

Run: `pip install -e mcp_server[dev]`

- [ ] **Step 2: Commit**

```bash
git add mcp_server/pyproject.toml
git commit -m "chore(mcp): add python-jose + cachetools for OIDC verification"
```

---

## Task 2: OIDC verifier — failing tests

**Files:**
- Create: `mcp_server/tests/test_auth_oidc.py`

- [ ] **Step 1: Write tests**

```python
# mcp_server/tests/test_auth_oidc.py
"""Tests for OIDC verification (mocked JWKS endpoint)."""

import json
import time
from pathlib import Path

import pytest
from jose import jwk, jwt
from jose.utils import long_to_base64

from ai_architect_mcp._oidc import OIDCVerifier, OIDCError


# ------------------------- helpers ---------------------------------------- #

@pytest.fixture()
def keypair():
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization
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
    claims = v.verify(_token(priv,
        iss="https://idp.example", aud="aia-mcp",
        sub="user-123", exp=int(time.time()) + 60,
    ))
    assert claims["sub"] == "user-123"


def test_expired_token_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(_token(priv,
            iss="https://idp.example", aud="aia-mcp",
            sub="x", exp=int(time.time()) - 60,
        ))


def test_wrong_audience_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(_token(priv,
            iss="https://idp.example", aud="someone-else",
            sub="x", exp=int(time.time()) + 60,
        ))


def test_unknown_kid_rejected(keypair, httpx_mock):
    priv, pub = keypair
    httpx_mock.add_response(url="https://idp.example/.well-known/jwks.json", json=_jwks(pub, kid="other"))
    v = OIDCVerifier(issuer="https://idp.example", audience="aia-mcp")
    with pytest.raises(OIDCError):
        v.verify(_token(priv, kid="not-other",
            iss="https://idp.example", aud="aia-mcp",
            sub="x", exp=int(time.time()) + 60,
        ))
```

- [ ] **Step 2: Run (red) + commit**

Run: `pytest mcp_server/tests/test_auth_oidc.py -v`
Expected: import error.

```bash
git add mcp_server/tests/test_auth_oidc.py
git commit -m "test(auth): failing OIDC verification tests"
```

---

## Task 3: OIDC verifier — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/_oidc.py`
- Modify: `mcp_server/src/ai_architect_mcp/auth.py`

- [ ] **Step 1: Implement `_oidc.py`**

```python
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
    def __init__(self, *, issuer: str, audience: str, cache_seconds: int = 300, timeout: float = 5.0) -> None:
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
```

- [ ] **Step 2: Wire OIDC into `auth.py`**

Replace the `if cfg.auth == "oidc": raise NotImplementedError(...)` branch with:

```python
    if cfg.auth == "oidc":
        token = _bearer_token(headers)
        if not token:
            raise AuthError("oidc: missing bearer token")
        if cfg.oidc is None:
            raise AuthError("oidc: configuration missing")
        from ai_architect_mcp._oidc import OIDCError, OIDCVerifier
        verifier = _verifier_for(cfg)
        try:
            claims = verifier.verify(token)
        except OIDCError as exc:
            raise AuthError(f"oidc: {exc}") from exc
        return AuthUser(subject=str(claims.get("sub", "")), mode="oidc")
```

And add a small process-level cache:

```python
_VERIFIERS: dict[str, "OIDCVerifier"] = {}


def _verifier_for(cfg: MCPConfig):
    from ai_architect_mcp._oidc import OIDCVerifier
    key = f"{cfg.oidc.issuer}|{cfg.oidc.audience}"  # type: ignore[union-attr]
    if key not in _VERIFIERS:
        _VERIFIERS[key] = OIDCVerifier(issuer=cfg.oidc.issuer, audience=cfg.oidc.audience)  # type: ignore[union-attr]
    return _VERIFIERS[key]
```

- [ ] **Step 3: Run + commit**

Run: `pytest mcp_server/tests/test_auth_oidc.py mcp_server/tests/test_auth.py -v`
Expected: all passed (the original `test_oidc_mode_not_implemented_in_v0` test from Plan B should be deleted or updated to assert that OIDC now works).

Update `test_auth.py`: replace the `test_oidc_mode_not_implemented_in_v0` test with a smoke that asserts `AuthError("oidc: missing bearer token")` is raised when no token is supplied.

```bash
git add mcp_server/src/ai_architect_mcp/_oidc.py mcp_server/src/ai_architect_mcp/auth.py mcp_server/tests/test_auth.py
git commit -m "feat(auth): implement OIDC bearer verification with JWKS cache"
```

---

## Task 4: SIEM audit sink — failing tests + implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/_audit_sinks.py`, `mcp_server/tests/test_audit_sinks.py`
- Modify: `mcp_server/src/ai_architect_mcp/audit.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_audit_sinks.py
"""Tests for ai_architect_mcp._audit_sinks."""

from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock

from ai_architect_mcp._audit_sinks import FileSink, HTTPBatchSink


def test_file_sink_appends(tmp_path: Path):
    sink = FileSink(path=tmp_path / "audit.jsonl")
    sink.emit({"a": 1})
    sink.emit({"a": 2})
    sink.flush()
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    assert len(lines) == 2


def test_http_batch_sink_posts_when_threshold_hit(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://siem.example/ingest", method="POST")
    sink = HTTPBatchSink(url="https://siem.example/ingest", batch_size=2, token="t")
    sink.emit({"a": 1})
    sink.emit({"a": 2})  # triggers POST
    requests = httpx_mock.get_requests()
    assert len(requests) == 1
    assert requests[0].headers["Authorization"] == "Bearer t"


def test_http_batch_sink_drops_pat_field_if_present(httpx_mock: HTTPXMock):
    """Defense in depth: even if a PAT slips into a row, the sink redacts it."""
    httpx_mock.add_response(url="https://siem.example/ingest", method="POST")
    sink = HTTPBatchSink(url="https://siem.example/ingest", batch_size=1, token="t")
    sink.emit({"jira_pat": "leaked-pat", "tool": "x"})
    body = httpx_mock.get_requests()[0].read()
    assert b"leaked-pat" not in body
```

- [ ] **Step 2: Implement sinks**

```python
# mcp_server/src/ai_architect_mcp/_audit_sinks.py
"""Pluggable audit sinks: FileSink and HTTPBatchSink."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import httpx


class FileSink:
    def __init__(self, *, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def emit(self, row: dict) -> None:
        line = json.dumps(_redact(row), separators=(",", ":")) + "\n"
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line)

    def flush(self) -> None:
        return None


_REDACT_KEYS = {"jira_pat", "x_jira_token", "X-Jira-Token", "Authorization", "authorization"}


def _redact(row: dict) -> dict:
    cleaned = {k: ("***REDACTED***" if k in _REDACT_KEYS else v) for k, v in row.items()}
    return cleaned


class HTTPBatchSink:
    def __init__(self, *, url: str, token: str, batch_size: int = 50, timeout: float = 5.0) -> None:
        self.url = url
        self.token = token
        self.batch_size = batch_size
        self._timeout = timeout
        self._buf: list[dict] = []
        self._lock = threading.Lock()

    def emit(self, row: dict) -> None:
        with self._lock:
            self._buf.append(_redact(row))
            if len(self._buf) >= self.batch_size:
                self._flush_locked()

    def flush(self) -> None:
        with self._lock:
            self._flush_locked()

    def _flush_locked(self) -> None:
        if not self._buf:
            return
        payload = self._buf
        self._buf = []
        httpx.post(
            self.url,
            json={"events": payload},
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self._timeout,
        )
```

- [ ] **Step 3: Wire `audit.emit` to dispatch by mode**

Refactor `audit.py`:

```python
# Insert near top of audit.py:

import os
from typing import Protocol

class _Sink(Protocol):
    def emit(self, row: dict) -> None: ...
    def flush(self) -> None: ...


_SINK: _Sink | None = None


def _resolve_sink() -> _Sink:
    global _SINK
    if _SINK is not None:
        return _SINK
    siem_url = os.environ.get("AIA_SIEM_URL")
    siem_token = os.environ.get("AIA_SIEM_TOKEN")
    if siem_url and siem_token:
        from ai_architect_mcp._audit_sinks import HTTPBatchSink
        _SINK = HTTPBatchSink(url=siem_url, token=siem_token)
    else:
        from ai_architect_mcp._audit_sinks import FileSink
        _SINK = FileSink(path=_audit_path())
    return _SINK
```

Replace the `with _LOCK: ...` block in `emit()` with a call to `_resolve_sink().emit(row)`.

- [ ] **Step 4: Run + commit**

Run: `pytest mcp_server/tests/test_audit_sinks.py -v`
Expected: 3 passed.

```bash
git add mcp_server/src/ai_architect_mcp/_audit_sinks.py mcp_server/src/ai_architect_mcp/audit.py mcp_server/tests/test_audit_sinks.py
git commit -m "feat(audit): pluggable sinks (file + HTTP batch with PAT redaction)"
```

---

## Task 5: Webhook endpoint — failing tests + implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/webhook.py`, `mcp_server/tests/test_webhook.py`
- Modify: `mcp_server/src/ai_architect_mcp/server.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_webhook.py
"""End-to-end webhook reindex against a fake SCM adapter."""

import hmac
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from ai_architect_mcp.config import (
    Config, IssueTrackerConfig, IssueTrackerProfile, JiraTransitions, MCPConfig,
)
from ai_architect_mcp.webhook import build_webhook_app


SECRET = "wh-secret"


def _sig(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_webhook_dispatches_to_bitbucket_adapter(monkeypatch):
    body = json.dumps({
        "eventKey": "repo:refs_changed",
        "repository": {"project": {"key": "ARCH"}, "slug": "p"},
        "changes": [{"ref": {"id": "refs/heads/main"}, "fromHash": "0", "toHash": "deadbeef"}],
    }).encode("utf-8")

    monkeypatch.setenv("AIA_SAMPLE_BB_TOKEN", "ignored")
    monkeypatch.setenv("AIA_BB_WEBHOOK_SECRET", SECRET)

    cfg = Config(mcp=MCPConfig(bind="127.0.0.1:8765", auth="disabled"))
    cfg.scm_credentials.bitbucket_dc = type(cfg.scm_credentials).model_fields[
        "bitbucket_dc"
    ].annotation(base_url="https://bb.example", token_env="AIA_SAMPLE_BB_TOKEN")
    cfg.content_repos = [type(cfg).model_fields["content_repos"].annotation.__args__[0](
        id="x", scm="bitbucket-dc", repo="ARCH/p", kind="solution",
        webhook_secret_ref="env:AIA_BB_WEBHOOK_SECRET",
    )]

    refreshed: list[str] = []

    def fake_refresh(*, repo_id, scm_repo, adapter, store, embedder):
        refreshed.append(repo_id)
        from ai_architect_mcp.index.refresh import RefreshStats
        return RefreshStats(docs_seen=0, docs_indexed=0, chunks_indexed=0)

    import ai_architect_mcp.webhook as wh
    monkeypatch.setattr(wh, "refresh_repo_via_scm", fake_refresh)

    app = build_webhook_app(cfg)
    client = TestClient(app)
    r = client.post(
        "/webhook/bitbucket-dc",
        content=body,
        headers={"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": _sig(body)},
    )
    assert r.status_code == 202
    assert refreshed == ["x"]


def test_webhook_rejects_bad_signature():
    cfg = Config(mcp=MCPConfig(bind="127.0.0.1:8765", auth="disabled"))
    cfg.content_repos = []
    app = build_webhook_app(cfg)
    client = TestClient(app)
    r = client.post(
        "/webhook/bitbucket-dc",
        content=b"{}",
        headers={"X-Event-Key": "repo:refs_changed", "X-Hub-Signature": "sha256=ff"},
    )
    assert r.status_code == 401
```

- [ ] **Step 2: Add fastapi dev dep**

Modify `pyproject.toml` `[project.optional-dependencies] dev`:

```toml
"fastapi>=0.110",
```

(`fastapi` already pulls `starlette`. Runtime dep stays minimal because shared mode runs behind the streamable_http transport that already bundles a Starlette app — we mount the webhook on the same app via `webhook.build_webhook_app`.)

- [ ] **Step 3: Implement `webhook.py`**

```python
# mcp_server/src/ai_architect_mcp/webhook.py
"""POST /webhook/<scm> handler for shared mode."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request

from ai_architect_mcp.config import Config, ContentRepo
from ai_architect_mcp.index.refresh import refresh_repo_via_scm
from ai_architect_mcp.scm.base import WebhookError
from ai_architect_mcp.scm.registry import build_adapter

log = logging.getLogger(__name__)


def build_webhook_app(cfg: Config) -> FastAPI:
    app = FastAPI()

    @app.post("/webhook/{scm}")
    async def receive(scm: str, request: Request):
        body = await request.body()
        # Each repo configured for this scm is tried; the first whose adapter
        # accepts the signature wins. Each repo carries its own webhook secret.
        candidates = [r for r in cfg.content_repos if r.scm == scm]
        if not candidates:
            raise HTTPException(status_code=404, detail=f"no repos configured for scm={scm}")

        last_error: str | None = None
        for repo in candidates:
            adapter = build_adapter(repo, cfg)
            try:
                event = adapter.verify_webhook(headers=dict(request.headers), body=body)
            except WebhookError as exc:
                last_error = str(exc)
                continue
            if event.repo != repo.repo:
                last_error = f"event repo {event.repo!r} does not match config {repo.repo!r}"
                continue
            from ai_architect_mcp.tools import _server_embedder, _server_store
            stats = refresh_repo_via_scm(
                repo_id=repo.id, scm_repo=repo.repo,
                adapter=adapter, store=_server_store(), embedder=_server_embedder(),
            )
            log.info("webhook refresh repo=%s docs=%d chunks=%d", repo.id,
                     stats.docs_indexed, stats.chunks_indexed)
            return {"ok": True, "stats": stats.__dict__, "repo_id": repo.id}

        raise HTTPException(status_code=401, detail=last_error or "no adapter accepted webhook")

    return app
```

- [ ] **Step 4: Mount on the server**

In `server.py`, in `_run`:

```python
async def _run(cfg: Config) -> None:
    server = build_server(cfg)
    host, port = cfg.mcp.bind.split(":")
    refresh_task = asyncio.create_task(_refresh_loop(cfg))

    # When refresh.mode == webhook (shared mode), also mount /webhook/<scm>.
    extra_app = None
    if (cfg.raw.get("refresh") or {}).get("mode") == "webhook":
        from ai_architect_mcp.webhook import build_webhook_app
        extra_app = build_webhook_app(cfg)

    try:
        from mcp.server.streamable_http import StreamableHTTPServerTransport
        transport = StreamableHTTPServerTransport(
            app_name="ai-architect-mcp",
            host=host, port=int(port),
            extra_app=extra_app,   # if SDK supports; otherwise mount via uvicorn directly.
        )
        await server.run_streamable_http(transport)
    finally:
        refresh_task.cancel()
```

> If the SDK version pinned in `pyproject.toml` does not accept
> `extra_app=`, run the webhook FastAPI app via a second `uvicorn`
> server in the same event loop (use `asyncio.gather` of two server
> tasks). Implementation note left to the executor.

- [ ] **Step 5: Run + commit**

Run: `pytest mcp_server/tests/test_webhook.py -v`
Expected: 2 passed.

```bash
git add mcp_server/src/ai_architect_mcp/webhook.py mcp_server/tests/test_webhook.py mcp_server/src/ai_architect_mcp/server.py mcp_server/pyproject.toml
git commit -m "feat(webhook): POST /webhook/<scm> with adapter dispatch and signature verify"
```

---

## Task 6: Helm chart skeleton

**Files:**
- Create: `deploy/helm/ai-architect-mcp/Chart.yaml`, `deploy/helm/ai-architect-mcp/values.yaml`, `deploy/helm/ai-architect-mcp/templates/_helpers.tpl`

- [ ] **Step 1: Chart.yaml**

```yaml
apiVersion: v2
name: ai-architect-mcp
description: A(I) am Architect — MCP server for the architect role
type: application
version: 0.1.0
appVersion: "0.1.0"
maintainers:
  - name: Esa Sepänniemi
home: https://github.com/sepanniemi/ai-am-architect
sources:
  - https://github.com/sepanniemi/ai-am-architect
icon: https://avatars.githubusercontent.com/sepanniemi
```

- [ ] **Step 2: values.yaml**

```yaml
image:
  repository: ghcr.io/sepanniemi/ai-architect-mcp
  tag: ""              # defaults to .Chart.AppVersion
  pullPolicy: IfNotPresent

replicaCount: 1        # single SQLite writer in Phase 1

service:
  type: ClusterIP
  port: 8765

ingress:
  enabled: true
  className: nginx
  host: ai-architect.corp.example.com
  tls:
    enabled: true
    secretName: ai-architect-tls

persistence:
  size: 5Gi
  storageClass: ""     # use cluster default

config:
  bind: "0.0.0.0:8765"
  auth: oidc
  oidc:
    issuer: https://idp.corp.example.com
    audience: ai-architect-mcp
  refresh:
    mode: webhook
  index:
    embedder: sentence-transformers/all-MiniLM-L6-v2
    db_path: /var/lib/ai-architect/index.sqlite
  issue_tracker:
    type: jira
    base_url: https://jira.corp.example.com
    default:
      project_key: ARCH
      issue_type: "Architecture Review"
      transitions:
        to_review: "Submit for Review"
        to_approved: "Approve"
        to_rejected: "Reject"
      link_type: "Relates"
  scm_credentials:
    bitbucket-dc:
      base_url: https://bitbucket.corp.example.com
      token_ref: vault://kv/ai-architect/bb-dc/svc-token
    github:
      base_url: https://github.corp.example.com/api/v3
      token_ref: vault://kv/ai-architect/github/svc-token
  content_repos: []     # operator overrides via Helm values

externalSecrets:
  enabled: true
  store:
    kind: ClusterSecretStore
    name: corp-vault

audit:
  siem:
    enabled: true
    urlSecretKey: SIEM_URL
    tokenSecretKey: SIEM_TOKEN

probes:
  liveness:
    path: /healthz
  readiness:
    path: /readyz

resources:
  requests:
    cpu: 200m
    memory: 512Mi
  limits:
    cpu: 1000m
    memory: 1Gi

backup:
  enabled: true
  schedule: "0 2 * * *"
  s3:
    bucket: corp-backups
    prefix: ai-architect/
  resources:
    requests:
      cpu: 100m
      memory: 128Mi

networkPolicy:
  enabled: true
  egressAllow:
    - to:
        - namespaceSelector: { matchLabels: { name: vault } }
        - namespaceSelector: { matchLabels: { name: kube-system } }
      ports: [{ protocol: TCP, port: 443 }]
```

- [ ] **Step 3: `_helpers.tpl`**

```yaml
{{- define "ai-architect-mcp.name" -}}
ai-architect-mcp
{{- end -}}

{{- define "ai-architect-mcp.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "ai-architect-mcp.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "ai-architect-mcp.labels" -}}
app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}
```

- [ ] **Step 4: Commit**

```bash
git add deploy/helm/ai-architect-mcp/Chart.yaml deploy/helm/ai-architect-mcp/values.yaml deploy/helm/ai-architect-mcp/templates/_helpers.tpl
git commit -m "build(helm): chart skeleton (Chart.yaml, values, helpers)"
```

---

## Task 7: Helm templates — Deployment + Service + Ingress + PVC + ConfigMap

**Files:**
- Create: `deploy/helm/ai-architect-mcp/templates/{deployment,service,ingress,pvc,configmap}.yaml`

- [ ] **Step 1: configmap.yaml**

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}-config
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
data:
  config.yaml: |
{{ toYaml .Values.config | indent 4 }}
```

- [ ] **Step 2: pvc.yaml**

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}-index
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  accessModes: ["ReadWriteOnce"]
  resources:
    requests:
      storage: {{ .Values.persistence.size }}
  {{- with .Values.persistence.storageClass }}
  storageClassName: {{ . }}
  {{- end }}
```

- [ ] **Step 3: deployment.yaml**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
      app.kubernetes.io/instance: {{ .Release.Name }}
  template:
    metadata:
      labels: {{- include "ai-architect-mcp.labels" . | nindent 8 }}
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        fsGroup: 65532
      containers:
        - name: server
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
          imagePullPolicy: {{ .Values.image.pullPolicy }}
          args: ["serve"]
          ports:
            - name: http
              containerPort: 8765
          env:
            - name: AIA_CONFIG_DIR
              value: /etc/ai-architect
            {{- if .Values.audit.siem.enabled }}
            - name: AIA_SIEM_URL
              valueFrom:
                secretKeyRef:
                  name: {{ include "ai-architect-mcp.fullname" . }}-secrets
                  key: {{ .Values.audit.siem.urlSecretKey }}
            - name: AIA_SIEM_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {{ include "ai-architect-mcp.fullname" . }}-secrets
                  key: {{ .Values.audit.siem.tokenSecretKey }}
            {{- end }}
          envFrom:
            - secretRef:
                name: {{ include "ai-architect-mcp.fullname" . }}-secrets
          volumeMounts:
            - name: config
              mountPath: /etc/ai-architect
              readOnly: true
            - name: index
              mountPath: /var/lib/ai-architect
          livenessProbe:
            httpGet: { path: {{ .Values.probes.liveness.path }}, port: http }
          readinessProbe:
            httpGet: { path: {{ .Values.probes.readiness.path }}, port: http }
          resources: {{- toYaml .Values.resources | nindent 12 }}
      volumes:
        - name: config
          configMap:
            name: {{ include "ai-architect-mcp.fullname" . }}-config
        - name: index
          persistentVolumeClaim:
            claimName: {{ include "ai-architect-mcp.fullname" . }}-index
```

- [ ] **Step 4: service.yaml**

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  selector:
    app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
    app.kubernetes.io/instance: {{ .Release.Name }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
```

- [ ] **Step 5: ingress.yaml**

```yaml
{{- if .Values.ingress.enabled }}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  ingressClassName: {{ .Values.ingress.className }}
  rules:
    - host: {{ .Values.ingress.host }}
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: {{ include "ai-architect-mcp.fullname" . }}
                port: { number: {{ .Values.service.port }} }
  {{- if .Values.ingress.tls.enabled }}
  tls:
    - hosts: [{{ .Values.ingress.host }}]
      secretName: {{ .Values.ingress.tls.secretName }}
  {{- end }}
{{- end }}
```

- [ ] **Step 6: Commit**

```bash
git add deploy/helm/ai-architect-mcp/templates/{configmap,pvc,deployment,service,ingress}.yaml
git commit -m "build(helm): Deployment, Service, Ingress, PVC, ConfigMap"
```

---

## Task 8: External Secret + ServiceMonitor + NetworkPolicy + backup CronJob

**Files:**
- Create: `deploy/helm/ai-architect-mcp/templates/{externalsecret,servicemonitor,networkpolicy,backup-cronjob}.yaml`

- [ ] **Step 1: externalsecret.yaml**

```yaml
{{- if .Values.externalSecrets.enabled }}
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}-secrets
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  refreshInterval: 1h
  secretStoreRef:
    kind: {{ .Values.externalSecrets.store.kind }}
    name: {{ .Values.externalSecrets.store.name }}
  target:
    name: {{ include "ai-architect-mcp.fullname" . }}-secrets
    creationPolicy: Owner
  dataFrom:
    - extract:
        key: ai-architect/runtime-secrets
{{- end }}
```

The vault entry `ai-architect/runtime-secrets` should expose:
- `BB_DC_TOKEN`
- `GH_TOKEN`
- `BB_DC_WEBHOOK_SECRET`
- `GH_WEBHOOK_SECRET`
- `SIEM_URL`
- `SIEM_TOKEN`

The MCP `_secrets.py` resolution layer (Task 9) reads these env vars.

- [ ] **Step 2: servicemonitor.yaml**

```yaml
{{- if .Capabilities.APIVersions.Has "monitoring.coreos.com/v1" }}
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
      app.kubernetes.io/instance: {{ .Release.Name }}
  endpoints:
    - port: http
      path: /metrics
      interval: 30s
{{- end }}
```

- [ ] **Step 3: networkpolicy.yaml**

```yaml
{{- if .Values.networkPolicy.enabled }}
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: {{ include "ai-architect-mcp.name" . }}
      app.kubernetes.io/instance: {{ .Release.Name }}
  policyTypes: ["Ingress", "Egress"]
  ingress:
    - from:
        - namespaceSelector: {}
      ports:
        - protocol: TCP
          port: 8765
  egress:
    {{- toYaml .Values.networkPolicy.egressAllow | nindent 4 }}
{{- end }}
```

- [ ] **Step 4: backup-cronjob.yaml**

```yaml
{{- if .Values.backup.enabled }}
apiVersion: batch/v1
kind: CronJob
metadata:
  name: {{ include "ai-architect-mcp.fullname" . }}-backup
  labels: {{- include "ai-architect-mcp.labels" . | nindent 4 }}
spec:
  schedule: {{ .Values.backup.schedule | quote }}
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
            - name: backup
              image: amazon/aws-cli:2
              command: ["sh", "-c"]
              args:
                - |
                  set -euo pipefail
                  TS=$(date -u +%Y%m%dT%H%M%S)
                  cp /var/lib/ai-architect/index.sqlite /tmp/index-$TS.sqlite
                  aws s3 cp /tmp/index-$TS.sqlite s3://{{ .Values.backup.s3.bucket }}/{{ .Values.backup.s3.prefix }}index-$TS.sqlite
              volumeMounts:
                - name: index
                  mountPath: /var/lib/ai-architect
              resources: {{- toYaml .Values.backup.resources | nindent 16 }}
          volumes:
            - name: index
              persistentVolumeClaim:
                claimName: {{ include "ai-architect-mcp.fullname" . }}-index
{{- end }}
```

- [ ] **Step 5: Commit**

```bash
git add deploy/helm/ai-architect-mcp/templates/{externalsecret,servicemonitor,networkpolicy,backup-cronjob}.yaml
git commit -m "build(helm): ExternalSecret, ServiceMonitor, NetworkPolicy, backup CronJob"
```

---

## Task 9: Vault token resolution in MCP

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/_secrets.py`
- Modify: `mcp_server/src/ai_architect_mcp/scm/registry.py`

- [ ] **Step 1: Implement secret resolver**

```python
# mcp_server/src/ai_architect_mcp/_secrets.py
"""Resolve secret references at process start.

Plan I supports two reference forms:
  - env:VAR_NAME              — read from environment
  - vault://kv/ai-architect/x — translated by ESO into env vars at pod
                                creation; this resolver therefore looks
                                up a synthesized env var name derived
                                from the path's last segment in CAPS.
"""

from __future__ import annotations

import os


def resolve(ref: str | None) -> str | None:
    if not ref:
        return None
    if ref.startswith("env:"):
        return os.environ.get(ref.removeprefix("env:"))
    if ref.startswith("vault://"):
        # Convention: ESO writes /kv/ai-architect/<name> as env <NAME-UPPER>.
        last = ref.rsplit("/", 1)[-1].upper().replace("-", "_")
        return os.environ.get(last)
    raise ValueError(f"unknown secret reference scheme: {ref}")
```

- [ ] **Step 2: Use it in `scm/registry.py`**

Replace `_resolve_token` with:

```python
from ai_architect_mcp._secrets import resolve as _resolve_ref


def _resolve_token(creds) -> str:
    val = _resolve_ref(getattr(creds, "token_env", None) and f"env:{creds.token_env}") or _resolve_ref(getattr(creds, "token_ref", None))
    if not val:
        raise RuntimeError("no SCM token resolved (env/vault)")
    return val
```

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/_secrets.py mcp_server/src/ai_architect_mcp/scm/registry.py
git commit -m "feat(secrets): unified env/vault reference resolver"
```

---

## Task 10: Helm chart smoke against `kind`

(Manual.)

- [ ] **Step 1: Stand up a kind cluster**

```bash
kind create cluster --name ai-architect-test
```

Install ESO, ingress-nginx, prometheus-operator (optional) per their docs.

- [ ] **Step 2: Render values + apply**

Build the image:
```bash
docker build -t ghcr.io/sepanniemi/ai-architect-mcp:dev .
kind load docker-image ghcr.io/sepanniemi/ai-architect-mcp:dev --name ai-architect-test
```

Create a values override:
```yaml
# /tmp/values-test.yaml
image: { repository: ghcr.io/sepanniemi/ai-architect-mcp, tag: dev }
ingress: { enabled: false }
externalSecrets: { enabled: false }
config:
  auth: disabled
  refresh: { mode: webhook }
  oidc: { issuer: "", audience: "" }
  scm_credentials: {}
  issue_tracker:
    type: jira
    base_url: https://jira.local
    default:
      project_key: ARCH
      issue_type: "Architecture Review"
      transitions: { to_review: a, to_approved: b, to_rejected: c }
audit: { siem: { enabled: false } }
```

Deploy:
```bash
helm upgrade --install aia deploy/helm/ai-architect-mcp -f /tmp/values-test.yaml
kubectl wait --for=condition=Available deployment/aia-ai-architect-mcp --timeout=120s
kubectl port-forward svc/aia-ai-architect-mcp 8765:8765
```

In another shell, list MCP tools:
```bash
curl -sf http://127.0.0.1:8765/healthz
```

Expected: `200 OK`. (MCP-protocol smoke from a real client is harness-driven.)

- [ ] **Step 3: Tear down**

```bash
helm uninstall aia
kind delete cluster --name ai-architect-test
```

- [ ] **Step 4: Tag**

```bash
git tag plan-i-complete
```

---

## Verification

- `pytest mcp_server/` → all green (incl. new OIDC, audit-sink, webhook tests).
- `helm lint deploy/helm/ai-architect-mcp/` → no errors.
- A `kind` deploy reaches readiness; `/healthz` returns 200.
- A real BB DC or GitHub webhook against the deployed instance triggers a refresh and the audit POST lands on the configured SIEM endpoint.
- OIDC mode: a real corporate OIDC token from the IdP successfully calls `list_templates`; missing/invalid tokens are rejected.

This completes Phase 1. The repo is ready for OSS launch (Plan H) and the shared-hosted deployment is ready for the pilot architecture team.
