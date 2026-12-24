#!/usr/bin/env -S zsh -f
# provision-secrets.sh — interactive secret provisioning using gum
# Prompts for sensitive values and persists them to their expected locations.
# Run by install.sh; covered by tests/test_secret_provisioning.zsh.
emulate -R zsh
setopt err_exit no_unset pipe_fail

# ---------------------------------------------------------------------------
# Colour palette (Monokai Spectrumish)
# ---------------------------------------------------------------------------
C_PURPLE="#948ae3"
C_GREEN="#7BD88F"
C_YELLOW="#FCE566"
C_RED="#FC618D"
C_CYAN="#5AD4E6"
C_ORANGE="#fd9353"
C_TEXT="#f7f1ff"
C_MUTED="#8b888f"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
header() {
	print
	gum style \
		--foreground $C_PURPLE --bold \
		--border rounded --border-foreground $C_PURPLE \
		--padding "0 2" \
		$1
	print
}

info() { gum style --foreground $C_CYAN "  $1"; }
success() { gum style --foreground $C_GREEN "  $1"; }
warn() { gum style --foreground $C_YELLOW "  $1"; }
error() { gum style --foreground $C_RED "  $1"; }
label() { gum style --foreground $C_ORANGE --bold $1; }
muted() { gum style --foreground $C_MUTED $1; }

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
header "Secret Provisioning"
muted "  Stores sensitive values in their expected locations on this machine."
print

# ---------------------------------------------------------------------------
# Age private key → ~/.config/sops/age/keys.txt
# ---------------------------------------------------------------------------
AGE_KEY_FILE=$HOME/.config/sops/age/keys.txt
export SOPS_AGE_KEY_FILE=$AGE_KEY_FILE

label "Age private key"
info "Target: $AGE_KEY_FILE"
print

if [[ -f $AGE_KEY_FILE ]]; then
	success "Age key already present at $AGE_KEY_FILE — nothing to do."
	print
	exit 0
fi

if ! command -v age-keygen >/dev/null; then
	error "Install age before provisioning the identity."
	exit 1
fi
info "Paste one native age private key below (input is hidden)."
muted "  Both post-quantum and legacy identities are supported."
print

while true; do
	AGE_KEY=$(
		gum input \
			--password \
			--placeholder "AGE-SECRET-KEY-..." \
			--prompt "> " \
			--prompt.foreground $C_PURPLE \
			--cursor.foreground $C_PURPLE \
			--width 72 \
			--char-limit 256
	)

	if [[ -z $AGE_KEY ]]; then
		error "No input received. Try again, or press Ctrl-C to abort."
		continue
	fi

	# Keep the identity out of process arguments. Accept one native key and
	# let the installed age implementation validate its encoding and checksum.
	AGE_KEY=${AGE_KEY#"${AGE_KEY%%[![:space:]]*}"}
	AGE_KEY=${AGE_KEY%"${AGE_KEY##*[![:space:]]}"}
	if [[ $AGE_KEY != AGE-SECRET-KEY-* || $AGE_KEY == *[[:space:]]* ]] ||
		! print -r -- "$AGE_KEY" | age-keygen -y >/dev/null 2>&1; then
		error "Invalid or unsupported age identity. Check the key and age version."
		if ! gum confirm \
			--prompt.foreground $C_YELLOW \
			--selected.background $C_PURPLE --selected.foreground $C_TEXT \
			--unselected.foreground $C_MUTED \
			"Try again?"; then
			error "Aborted."
			exit 1
		fi
		continue
	fi

	break
done

umask 077
setopt no_clobber
mkdir -p -- $AGE_KEY_FILE:h
print -r -- "$AGE_KEY" >$AGE_KEY_FILE
unset AGE_KEY

success "Age key written to $AGE_KEY_FILE (mode 600)."
print
muted "  Run \`task switch\` to activate the new identity for chezmoi and sops-nix."
print
