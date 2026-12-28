# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Detect whether the web app runs on Cloudflare Workers.

The Workers entry point sets :data:`WORKERS_ENV_VAR` before importing the
app. Everything that behaves differently there asks
:func:`on_cloudflare_workers` instead of reading the variable itself.
"""

import os

WORKERS_ENV_VAR = "CLOUDFLARE_WORKERS"


def on_cloudflare_workers() -> bool:
    """Return whether the app runs on Cloudflare Workers.

    Returns:
        True when the Workers entry point has set :data:`WORKERS_ENV_VAR`
    """
    return bool(os.getenv(WORKERS_ENV_VAR))
