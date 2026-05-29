#!/usr/bin/env python3
"""Run the Target Shooter application."""

import argparse
import sys


def _has_tkinter() -> bool:
    try:
        import tkinter  # noqa: F401

        return True
    except ImportError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Target Shooter ballistic simulator")
    parser.add_argument(
        "--web",
        action="store_true",
        help="Use browser UI (default when tkinter is unavailable)",
    )
    parser.add_argument(
        "--tk",
        action="store_true",
        help="Use desktop tkinter UI",
    )
    parser.add_argument("--port", type=int, default=8765, help="Web server port")
    args = parser.parse_args()

    use_web = args.web or (not args.tk and not _has_tkinter())
    if use_web:
        from targetshooter.web_app import run_web

        run_web(port=args.port)
    else:
        from targetshooter.app import run

        run()


if __name__ == "__main__":
    main()
