"""Compare retained script bodies by local file modification date."""

import datetime as dt
from collections import Counter, defaultdict


def _date(text):
    date = dt.date.fromisoformat(text)
    if date.isoformat() != text:
        raise ValueError(text)
    return date


def _local_day(stat):
    # Avoid rounding the last nanosecond before midnight into the next day.
    return dt.date.fromtimestamp(stat.st_mtime_ns // 1_000_000_000)


class _Counts:
    def __init__(self):
        self.digests = set()
        self.days = set()
        self.root = 0
        self.subtrees = Counter()

    def add(self, day, digest, subtree):
        self.digests.add(digest)
        self.days.add(day)
        if subtree is None:
            self.root += 1
        else:
            self.subtrees[subtree] += 1

    def summary(self):
        nested = sum(self.subtrees.values())
        count = self.root + nested
        largest = max(self.subtrees.values(), default=0)
        return {
            "candidates": count,
            "unique": len(self.digests),
            "duplicates": count - len(self.digests),
            "active_days": len(self.days),
            "root": self.root,
            "nested": nested,
            "largest_subtree_share": largest / count if count else 0,
        }


class ScriptComparison:
    def __init__(self, dates):
        try:
            start1, end1, start2, end2 = map(_date, dates)
        except ValueError:
            raise ValueError("--compare requires four YYYY-MM-DD dates") from None
        if start1 > end1 or start2 > end2:
            raise ValueError("--compare requires each start on or before its end")
        self.ranges = [(start1, end1), (start2, end2)]
        self.totals = [_Counts(), _Counts()]
        self.families = [defaultdict(_Counts), defaultdict(_Counts)]
        self.frequency = Counter()

    def eligible(self, stat):
        day = _local_day(stat)
        return any(start <= day <= end for start, end in self.ranges)

    def collect(self, root, relative, stat, digest, label, suffix):
        day = _local_day(stat)
        subtree = root / relative.parts[0] if len(relative.parts) > 1 else None
        for i, (start, end) in enumerate(self.ranges):
            if start <= day <= end:
                self.totals[i].add(day, digest, subtree)
                self.families[i][label].add(day, digest, subtree)
                self.frequency[label] += 1

    def report(self, limit):
        labels = sorted(self.frequency, key=lambda k: (-self.frequency[k], k))[:limit]
        return {
            "schema": 1,
            "basis": "Local file modification dates do not establish execution.",
            "shared_digests": len(self.totals[0].digests & self.totals[1].digests),
            "windows": [
                {
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "totals": self.totals[i].summary(),
                    "families": {
                        label: self.families[i][label].summary() for label in labels
                    },
                }
                for i, (start, end) in enumerate(self.ranges)
            ],
        }


def print_comparison(report):
    print("SCRIPT ARTIFACT COMPARISON")
    print(report["basis"])
    print(f"shared_digests={report['shared_digests']}")
    for window in report["windows"]:
        print(f"{window['start']} through {window['end']}")
        for label, counts in {"total": window["totals"], **window["families"]}.items():
            fields = [
                f"{key}={value:.1%}"
                if key == "largest_subtree_share"
                else f"{key}={value}"
                for key, value in counts.items()
            ]
            print(f"  {label:<20} {' '.join(fields)}")
