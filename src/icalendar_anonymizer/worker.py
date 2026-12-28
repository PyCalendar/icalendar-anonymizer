# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Cloudflare Workers entry point for iCalendar anonymizer web service.

This module provides the Worker entry point that integrates the FastAPI application
with Cloudflare Workers runtime using Pyodide (Python WebAssembly).

The :file:`worker.py` at the repository root re-exports :class:`Default` from here.
"""

import os

from workers import WorkerEntrypoint

from icalendar_anonymizer.webapp._runtime import WORKERS_ENV_VAR

# Set environment marker before importing app to disable static file mounting
# In Cloudflare Workers, static files are served via Assets, not FastAPI
os.environ[WORKERS_ENV_VAR] = "true"

# Imported at module level so the Workers startup snapshot includes it,
# instead of every cold start importing it during a request
from icalendar_anonymizer.webapp.main import app


class Default(WorkerEntrypoint):
    """Default Worker entry point for Cloudflare Workers.

    Handles incoming HTTP requests and routes them to the FastAPI application.
    """

    async def fetch(self, request):
        """Handle incoming HTTP request.

        Args:
            request: Cloudflare Workers Request object

        Returns:
            Cloudflare Workers Response object
        """
        import asgi

        # Copy secrets from Workers env to os.environ for app compatibility
        if hasattr(self.env, "FERNET_KEY"):
            os.environ["FERNET_KEY"] = self.env.FERNET_KEY

        return await asgi.fetch(app, request, self.env)
