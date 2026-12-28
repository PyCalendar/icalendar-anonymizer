# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Tests for Cloudflare Workers entry point.

Note: worker.py requires Cloudflare Workers runtime modules (workers, asgi).
These are mocked in conftest.py to allow testing the module structure.
"""

from unittest.mock import AsyncMock, patch

import pytest


class TestWorkerModule:
    """Tests for Cloudflare Workers entry point module."""

    def test_worker_module_imports(self):
        """Test worker.py can be imported with mocked runtime modules."""
        from icalendar_anonymizer import worker

        assert worker is not None
        assert hasattr(worker, "Default")

    def test_default_class_structure(self):
        """Test Default class has correct structure."""
        from icalendar_anonymizer.worker import Default

        # Check class exists
        assert Default is not None

        # Check it has fetch method
        assert hasattr(Default, "fetch")

        # Check fetch is async
        import inspect

        assert inspect.iscoroutinefunction(Default.fetch)

    @pytest.mark.asyncio
    async def test_worker_fetch_method(self):
        """fetch hands the FastAPI app, the request and the env to asgi.fetch."""
        import sys

        from icalendar_anonymizer.webapp.main import app
        from icalendar_anonymizer.worker import Default

        mock_asgi = AsyncMock()
        mock_asgi.fetch = AsyncMock(return_value="test_response")

        # asgi is imported inside fetch, so patch it in sys.modules
        with patch.dict(sys.modules, {"asgi": mock_asgi}):
            worker = Default()
            worker.env = "test_env"
            result = await worker.fetch("test_request")

        mock_asgi.fetch.assert_called_once_with(app, "test_request", "test_env")
        assert result == "test_response"

    @pytest.mark.asyncio
    async def test_worker_fetch_copies_fernet_key(self, monkeypatch):
        """fetch copies the FERNET_KEY secret from the Workers env into os.environ."""
        import os
        import sys
        from types import SimpleNamespace

        from icalendar_anonymizer.worker import Default

        monkeypatch.delenv("FERNET_KEY", raising=False)
        mock_asgi = AsyncMock()
        with patch.dict(sys.modules, {"asgi": mock_asgi}):
            worker = Default()
            worker.env = SimpleNamespace(FERNET_KEY="test-key")
            await worker.fetch("test_request")

        assert os.environ["FERNET_KEY"] == "test-key"
