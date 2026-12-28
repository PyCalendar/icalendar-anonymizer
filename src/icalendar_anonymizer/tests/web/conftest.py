# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pytest configuration for web service tests."""

import asyncio
import ipaddress
import sys
from types import SimpleNamespace

import pytest

from icalendar_anonymizer.webapp import _ssrf
from icalendar_anonymizer.webapp._runtime import WORKERS_ENV_VAR

# example.com's actual IP. It's never dialed, since httpx_mock intercepts
# the mocked transport first, but it still needs to pass is_private_ip's
# allowlist check, which a documentation-only address like RFC 5737's
# TEST-NET-3 would not.
_FAKE_PUBLIC_IP = ipaddress.ip_address("93.184.216.34")


@pytest.fixture(autouse=True)
def _not_on_workers(monkeypatch):
    """Run every web test outside Cloudflare Workers unless it opts in.

    Importing the Workers entry point sets the marker for the whole
    process, so without this the tests that follow it would take the
    Workers code paths.
    """
    monkeypatch.delenv(WORKERS_ENV_VAR, raising=False)


@pytest.fixture(autouse=True)
def _stub_dns_resolution(monkeypatch):
    """Stub DNS resolution so web tests never depend on real network access.

    Literal IP hostnames resolve to themselves. Any other hostname
    resolves to a fixed public placeholder address. The resolved IP
    doesn't matter for these tests, since pytest-httpx intercepts
    requests at the transport layer before the pinned connection would
    ever be dialed.
    """

    async def fake_resolve_hostname(hostname: str) -> list:
        try:
            return [ipaddress.ip_address(hostname)]
        except ValueError:
            return [_FAKE_PUBLIC_IP]

    monkeypatch.setattr(_ssrf, "resolve_hostname", fake_resolve_hostname)


class _FakeWorkersResponse:
    """A response from Cloudflare's fetch, as the Workers Python SDK returns it."""

    def __init__(self, status: int, headers: dict[str, str], body: bytes):
        self.status = status
        self.headers = headers
        self._body = body

    async def bytes(self) -> bytes:
        return self._body


class FakeWorkersFetch:
    """Cloudflare's fetch, answering from a script and recording each call.

    Each entry of `responses` is a ``(status, headers, body)`` tuple to
    return, an exception to raise, or ``None`` to never answer.
    """

    def __init__(self):
        self.responses: list = []
        self.calls: list[tuple[str, dict]] = []

    async def __call__(self, url: str, **options) -> _FakeWorkersResponse:
        self.calls.append((url, options))
        answer = self.responses.pop(0)
        if answer is None:
            await asyncio.Event().wait()
        if isinstance(answer, BaseException):
            raise answer
        return _FakeWorkersResponse(*answer)


@pytest.fixture
def workers_fetch(monkeypatch) -> FakeWorkersFetch:
    """Run as on Cloudflare Workers, where outbound requests use its fetch."""
    fake = FakeWorkersFetch()
    monkeypatch.setenv(WORKERS_ENV_VAR, "true")
    monkeypatch.setitem(sys.modules, "workers", SimpleNamespace(fetch=fake))
    return fake
