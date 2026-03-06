#!/usr/bin/env python
"""Compatibility entrypoint for the separated web service app."""

from apps.web_service.server import main


if __name__ == "__main__":
    raise SystemExit(main())
