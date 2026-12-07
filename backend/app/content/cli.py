"""Content CLI.

    python -m app.content.cli validate [--strict] [--verbose]
    python -m app.content.cli sync [--strict] [--verbose]

`validate` checks content/ and prints issues. `sync` validates, migrates the database to the latest schema,
and upserts content into the content tables (never touching learner data).
Exit code 1 when there are errors (or warnings, with --strict).
"""

from __future__ import annotations

import argparse
import sys

from app.config import get_settings
from app.content.issues import Report
from app.content.sync import sync_content
from app.content.validator import validate_dir
from app.db import make_engine, make_session_factory, session_scope
from app.errors import ContentValidationError
from app.migrations import upgrade_to_head


def _print_report(report: Report, verbose: bool) -> None:
    for issue in report.errors + report.warnings + (report.infos if verbose else []):
        print(issue)
    hidden = "" if verbose or not report.infos else " (use --verbose to list info)"
    print(f"validation: {report.summary()}{hidden}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.content.cli", description="Validate and sync content/.")
    parser.add_argument("command", choices=["validate", "sync"])
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--verbose", action="store_true", help="also list info-level issues")
    args = parser.parse_args(argv)

    settings = get_settings()
    bundle, report = validate_dir(settings.content_dir, settings.content_rules)
    _print_report(report, args.verbose)
    if not report.ok(strict=args.strict):
        return 1
    if args.command == "validate":
        return 0

    engine = make_engine(settings)
    try:
        upgrade_to_head(engine)
        with session_scope(make_session_factory(engine)) as session:
            result = sync_content(session, bundle, report)
    except ContentValidationError as exc:
        print(f"sync refused: {exc.message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(f"synced into {settings.db_path}: {result.summary()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
