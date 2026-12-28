# SPDX-FileCopyrightText: 2025 icalendar-anonymizer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Cloudflare Workers entry point for iCalendar anonymizer web service.

This file must be at the root level so that python_modules/ is in the import path.
The worker itself lives in :mod:`icalendar_anonymizer.worker`.
"""

from icalendar_anonymizer.worker import Default

__all__ = ["Default"]
