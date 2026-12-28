# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for share endpoints (POST /share and GET /s/{id})."""

import io
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from icalendar_anonymizer.webapp import main
from icalendar_anonymizer.webapp.main import (
    SHARE_CACHE_MAX_AGE,
    SHARE_LINK_TTL,
    SHARE_NOT_FOUND_DETAIL,
    app,
)

client = TestClient(app)

# Sample valid ICS content
VALID_ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:test@example.com
DTSTART:20250101T100000Z
DTEND:20250101T110000Z
SUMMARY:Test Event
DESCRIPTION:Test description
LOCATION:Test location
END:VEVENT
END:VCALENDAR
"""


def _share_valid_calendar() -> str:
    """Share ``VALID_ICS`` and return the share ID from the returned URL."""
    files = {"file": ("calendar.ics", io.BytesIO(VALID_ICS.encode()), "text/calendar")}
    response = client.post("/share", files=files)
    assert response.status_code == 200
    return response.json()["url"].split("/s/")[-1]


class TestShareEndpoint:
    """Tests for POST /share endpoint."""

    def test_share_valid_file(self):
        """Test sharing valid ICS file returns URL."""
        file_content = VALID_ICS.encode("utf-8")
        files = {"file": ("calendar.ics", io.BytesIO(file_content), "text/calendar")}

        response = client.post("/share", files=files)

        assert response.status_code == 200
        data = response.json()
        assert "url" in data
        assert "/s/" in data["url"]

        # Extract share ID from URL
        share_id = data["url"].split("/s/")[-1]
        assert len(share_id) == 8

    def test_share_empty_file(self):
        """Test sharing empty file returns error."""
        file_content = b""
        files = {"file": ("empty.ics", io.BytesIO(file_content), "text/calendar")}

        response = client.post("/share", files=files)

        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()

    def test_share_and_retrieve(self):
        """Test end-to-end share and retrieve flow."""
        share_id = _share_valid_calendar()

        # Retrieve the shared file
        get_response = client.get(f"/s/{share_id}")
        assert get_response.status_code == 200
        assert get_response.headers["content-type"] == "text/calendar; charset=utf-8"

        # Verify content is anonymized
        content = get_response.content.decode("utf-8")
        assert "BEGIN:VCALENDAR" in content
        assert "Test Event" not in content  # Anonymized
        assert "Test description" not in content  # Anonymized
        assert "20250101T100000Z" in content  # Preserved

    def test_share_multiple_files_unique_ids(self):
        """Test sharing multiple files generates unique IDs."""
        assert _share_valid_calendar() != _share_valid_calendar()


class TestGetSharedCalendar:
    """Tests for GET /s/{id} endpoint."""

    def test_get_shared_calendar_success(self):
        """Test retrieving existing shared calendar."""
        share_id = _share_valid_calendar()

        response = client.get(f"/s/{share_id}")

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/calendar; charset=utf-8"
        assert f'filename="calendar-{share_id}.ics"' in response.headers["content-disposition"]
        max_age = int(SHARE_CACHE_MAX_AGE.total_seconds())
        assert response.headers["cache-control"] == f"public, max-age={max_age}"

    @staticmethod
    def _share_uploaded_ago(age: timedelta) -> str:
        """Share a calendar, then backdate its stored upload time by ``age``."""
        share_id = _share_valid_calendar()
        store = main._local_r2_client._store
        store[share_id] = replace(store[share_id], uploaded=datetime.now(UTC) - age)
        return share_id

    def test_get_shared_calendar_expired(self):
        """A calendar older than the TTL is gone, even if storage still holds it."""
        share_id = self._share_uploaded_ago(SHARE_LINK_TTL + timedelta(seconds=1))

        response = client.get(f"/s/{share_id}")

        assert response.status_code == 404
        assert response.json()["detail"] == SHARE_NOT_FOUND_DETAIL

    def test_get_shared_calendar_cache_ends_at_expiry(self):
        """Close to expiry, a CDN may cache the file only until the link expires."""
        remaining = timedelta(hours=1)
        share_id = self._share_uploaded_ago(SHARE_LINK_TTL - remaining)

        response = client.get(f"/s/{share_id}")

        assert response.status_code == 200
        max_age = int(response.headers["cache-control"].split("max-age=")[1])
        assert 0 < max_age <= remaining.total_seconds() < SHARE_CACHE_MAX_AGE.total_seconds()

    def test_get_shared_calendar_not_found(self):
        """Test retrieving nonexistent share ID returns 404."""
        response = client.get("/s/notfound")

        assert response.status_code == 404
        assert response.json()["detail"] == SHARE_NOT_FOUND_DETAIL

    def test_get_shared_calendar_invalid_id_length(self):
        """Test invalid share ID length returns 400."""
        response = client.get("/s/short")

        assert response.status_code == 400
        assert "invalid" in response.json()["detail"].lower()

    def test_get_shared_calendar_invalid_id_chars(self):
        """Test invalid share ID characters returns 400."""
        # Use invalid characters (spaces, special chars)
        response = client.get("/s/inv@lid!")

        assert response.status_code == 400
        assert "invalid" in response.json()["detail"].lower()

    def test_get_shared_calendar_valid_id_chars(self):
        """Test valid URL-safe characters in share ID."""
        share_id = _share_valid_calendar()

        # Verify ID contains only URL-safe chars
        assert len(share_id) == 8
        assert share_id.replace("-", "").replace("_", "").isalnum()


class TestHealthEndpointR2:
    """Tests for /health endpoint R2 detection."""

    def test_health_r2_disabled_in_local(self):
        """Test health endpoint reports R2 disabled in local dev."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        # r2_enabled is False in local dev because shareable links
        # only make sense with persistent R2 storage (Cloudflare Workers)
        assert data["r2_enabled"] is False
        assert data["status"] == "healthy"
        assert "version" in data
