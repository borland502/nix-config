#!/usr/bin/env python3
"""Lint repository shell sources by shebang, including extensionless chezmoi files."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'chezmoi/dot_local/lib'))
from agent_tools.sources import shell_sources  # noqa: E402


def discover(root):
    return shell_sources(root)


ALLOWLIST = Path('scripts/bash-allowlist.txt')


def load_allowlist(root):
    """Repo-relative paths still allowed to use bash; '#' starts a comment."""
    path = root / ALLOWLIST
    if not path.is_file():
        return set()
    entries = set()
    for line in path.read_text().splitlines():
        entry = line.split('#', 1)[0].strip()
        if entry:
            entries.add(entry)
    return entries


def bash_violations(scripts, allowlist):
    return sorted(name for name, shell in scripts.items() if shell == 'bash' and name not in allowlist)


def lint_commands(scripts, check_format):
    """Group identical flags. Zsh only reads one script per syntax check."""
    batches = defaultdict(list)
    for name, shell in scripts.items():
        if shell == 'zsh':
            yield ['zsh', '-f', '-n', '--', name]
        else:
            dialect = 'sh' if shell == 'dash' else shell
            batches[('shellcheck', '-x', '--shell', dialect)].append(name)
        if check_format and shell != 'ksh' and not name.startswith('ai-tools/'):
            flags = ('-ln', 'zsh') if shell == 'zsh' else ()
            batches[('shfmt', '-d', '-i', '0', *flags)].append(name)
    for command, paths in batches.items():
        yield [*command, '--', *paths]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--list', action='store_true', help='print filename-to-shell mapping as JSON')
    parser.add_argument('--format', action='store_true', help='also check shfmt for supported dialects')
    args = parser.parse_args()
    scripts = discover(args.root)
    if args.list:
        print(json.dumps(scripts, indent=2))
        return 0
    failed = False
    for name in bash_violations(scripts, load_allowlist(args.root)):
        print(f'{name}: bash outside {ALLOWLIST}; write zsh (floor 5.9) instead', file=sys.stderr)
        failed = True

    def run(command):
        return subprocess.run(command, cwd=args.root, capture_output=True, check=False)

    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(run, lint_commands(scripts, args.format)):
            sys.stdout.buffer.write(result.stdout)
            sys.stderr.buffer.write(result.stderr)
            failed |= result.returncode != 0
    print(f'Checked {len(scripts)} shell sources (zsh: syntax + shfmt; bash limited to {ALLOWLIST}).')
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
