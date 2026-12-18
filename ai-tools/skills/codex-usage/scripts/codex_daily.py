"""Daily Codex account readings and a single macOS alert per reset period."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile

from codex_usage import UsageError, request_rate_limits, summarize_usage


def notify(message: str) -> None:
    subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            "on run argv",
            "-e",
            'display notification (item 1 of argv) with title "Codex credit usage"',
            "-e",
            "end run",
            message,
        ],
        check=True,
        timeout=15,
        capture_output=True,
    )


def save(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            json.dump(rows, out, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def check(path: Path, codex: str, now: datetime) -> None:
    rows = json.loads(path.read_text()) if path.exists() else []
    if not isinstance(rows, list):
        raise UsageError("Invalid usage history")
    previous = rows[-1] if rows else None
    today = now.date().isoformat()
    if (
        previous
        and previous["observed_at"][:10] == today
        and previous["resets_at"] > now.timestamp()
    ):
        # RunAtLoad and the calendar trigger may both fire on the same day.
        row = previous
    else:
        try:
            usage = summarize_usage(request_rate_limits(codex))
        except InvalidOperation as error:
            raise UsageError("Invalid Codex reading") from error
        if (
            not usage.used.is_finite()
            or usage.used < 0
            or not usage.limit.is_finite()
            or usage.resets_at <= now.timestamp()
        ):
            raise UsageError("Invalid or expired Codex reading")

        same_period = previous is not None and previous["resets_at"] == usage.resets_at
        delta = usage.used - Decimal(previous["used"]) if same_period else None
        comparable = delta is not None and delta >= 0
        row = {
            "observed_at": now.isoformat(timespec="seconds"),
            "resets_at": usage.resets_at,
            "used": str(usage.used),
            "limit": str(usage.limit),
            "remaining": f"{usage.remaining:.2f}",
            "used_percent": f"{usage.used_percent:.2f}",
            "since": previous["observed_at"] if comparable else None,
            "delta": f"{delta:.2f}" if comparable else None,
            "notified": same_period and previous["notified"],
        }
        rows.append(row)
        save(path, rows)

    # Compare unrounded values. Save delivery separately so a failed request
    # can be retried even on a second launch that day.
    if not row["notified"] and Decimal(row["used"]) >= Decimal(row["limit"]) * Decimal(
        "0.8"
    ):
        notify(
            f"{row['used_percent']}% of monthly credits used. "
            f"{row['remaining']} credits remaining."
        )
        row["notified"] = True
        save(path, rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-bin", required=True)
    parser.add_argument("--history", required=True, type=Path)
    args = parser.parse_args()
    try:
        check(args.history, args.codex_bin, datetime.now().astimezone())
    except (
        UsageError,
        OSError,
        ValueError,
        InvalidOperation,
        KeyError,
        IndexError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        # Never forward raw account responses or authentication errors to launchd.
        print(f"codex-usage check failed ({type(error).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
