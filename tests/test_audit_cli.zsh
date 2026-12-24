#!/usr/bin/env zsh
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export XDG_CACHE_HOME="$tmp/cache"
export PATH="$tmp/bin:$PATH"
mkdir -p "$tmp/bin" "$tmp/profile/bin"
for cmd in curl bsdtar cargo-audit govulncheck; do
	ln -s "$tmp/fake" "$tmp/bin/$cmd"
done
cat >"$tmp/fake" <<'EOF'
#!/usr/bin/env bash
case "${0##*/}" in
curl) exit "${DOWNLOAD_RC:-0}" ;;
bsdtar) exit 0 ;;
cargo-audit)
	[[ "$*" == *"/.bat-wrapped"* ]] || exit 2
	echo "Rust scan"
	exit "${RUST_RC:-0}"
	;;
govulncheck)
	[[ "$*" == *"/mlr"* ]] || exit 1
	echo "Go scan"
	exit "${GO_RC:-0}"
	;;
esac
EOF
chmod +x "$tmp/fake"
for name in .bat-wrapped bat mlr; do
	touch "$tmp/profile/bin/$name"
	chmod +x "$tmp/profile/bin/$name"
done

scan() {
	zsh -f scripts/audit-cli.zsh "$tmp/profile/bin"
}
report="$XDG_CACHE_HOME/cli-security/latest.log"
scan
rg -q 'No matches' "$report"
RUST_RC=1 GO_RC=3 scan
rg -q 'Rust scan' "$report"
rg -q 'Go scan' "$report"
rg -q 'Advisory matches' "$report"
cp "$report" "$tmp/previous"
for failure in GO_RC=1 RUST_RC=2 DOWNLOAD_RC=22; do
	if env "$failure" zsh -f scripts/audit-cli.zsh "$tmp/profile/bin"; then
		echo "Missed scanner failure $failure" >&2
		exit 1
	fi
	cmp "$report" "$tmp/previous"
done
echo "cli-security checks passed"
