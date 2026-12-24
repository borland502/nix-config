#!/usr/bin/env zsh
# Read embedded build metadata without executing the audited tools.
set -euo pipefail
umask 077
bin=${1:-${CLI_AUDIT_BIN:?expected a profile bin directory}}
cache=${XDG_CACHE_HOME:-"$HOME/.cache"}/cli-security
mkdir -p "$cache"
work=$(mktemp -d "$cache/scan.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
report="$work/results"
date -u '+CLI security scan %Y-%m-%d %H:%M UTC' >"$report"

# Nix often exposes a shell script or a small native wrapper on PATH.
binary() {
	local exe wrapped
	exe=$(realpath "$bin/$1")
	wrapped="${exe%/*}/.$1-wrapped"
	if [[ -x "$wrapped" ]]; then
		exe=$wrapped
	fi
	printf '%s\n' "$exe"
}

matches=0
scan() {
	local finding_code=$1 rc=0
	shift
	"$@" >"$work/output" 2>&1 || rc=$?
	cat "$work/output" >>"$report"
	if [[ $rc == "$finding_code" ]]; then
		matches=1
	elif [[ $rc != 0 ]]; then
		cat "$work/output" >&2
		exit "$rc"
	fi
}

rust=()
for tool in alejandra ast-grep bat deadnix delta difft dust eza fd hyperfine jless mdq resvg rg rga ruff sd starship statix taplo tldr uv viddy watchexec xh zizmor zoxide; do
	if [[ -x "$bin/$tool" ]]; then
		rust+=("$(binary "$tool")")
	fi
done
if [[ ${#rust[@]} == 0 ]]; then
	echo "No Rust binaries found in $bin" >&2
	exit 1
fi
scan 1 cargo-audit audit --db "$cache/rustsec" --no-yanked bin --max-binary-size 350000000 "${rust[@]}"

# Download the public database once. All binary comparisons stay local.
curl --fail --silent --show-error --location --retry 2 --max-time 180 \
	--output "$work/go.zip" https://vuln.go.dev/vulndb.zip
mkdir "$work/db"
bsdtar -xf "$work/go.zip" -C "$work/db"
checked=0
for tool in age chezmoi d2 dasel direnv dlv docker-buildx docker-compose doggo duf fzf gh gitleaks glow go gopls gopwgen govulncheck gron gum lazygit mlr overmind rclone shfmt sops task vale wordgen yq; do
	[[ -x "$bin/$tool" ]] || continue
	exe=$(binary "$tool")
	printf '\n%s\n' "$exe" >>"$report"
	scan 3 govulncheck -mode=binary -db "file://$work/db" "$exe"
	checked=$((checked + 1))
done
if [[ $checked == 0 ]]; then
	echo "No Go binaries found in $bin" >&2
	exit 1
fi

if [[ $matches == 1 ]]; then
	echo "Advisory matches require review. Binary scans cannot establish reachability." >>"$report"
else
	echo "No matches in the scanned binaries." >>"$report"
fi
mv "$report" "$cache/latest.log"
tail -n 1 "$cache/latest.log"
