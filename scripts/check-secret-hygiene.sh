#!/usr/bin/env -S zsh -f
# Keep private detail out of this public repo. Two rules:
#
#   A. Every chezmoi source under chezmoi/Development/ must be an encrypted_*
#      file. That tree mirrors a private work checkout, so its contents — repo
#      layout, internal hosts, ticket conventions — must never land here in the
#      clear.
#
#   B. No value stored in a SOPS secret may appear verbatim anywhere else in
#      the repo. This covers internal URLs and hostnames as well as tokens: if
#      a value was worth encrypting once, restating it in a doc undoes that.
#      Rule B is what would have caught the CMS Jira and Confluence hosts
#      sitting in the clear in three ai-tools/skills files while the same
#      values were already encrypted in secrets/ops-agent.yaml.
#
# Rule B needs the age key. Without it the rule is skipped loudly rather than
# passing silently — pre-commit runs locally, where the key exists, and that is
# the gate that matters. tests/test_secret_hygiene.zsh covers both rules.
emulate -R zsh
setopt err_exit no_unset pipe_fail

fail=0

# A handful of values that live under a url/host-ish key in some secrets file
# purely for bookmark-list bookkeeping (secrets/bookmarks.toml groups a whole
# bookmark bar, most of it genuinely internal, but not every entry in it is
# actually private) rather than because the value itself needs to stay off
# grep's radar. Keep this list short and justify every entry -- it's the one
# place this script trusts a human judgment call instead of a mechanical rule.
is_exempt_value() {
	case $1 in
	localhost) return 0 ;;                     # loopback; identifies nothing
	github.com) return 0 ;;                    # public multi-tenant host; identifies nothing on its own
	https://github.com/borland502) return 0 ;; # the repo owner's own public GitHub
		# profile -- already this repo's own git remote (`git remote -v`), so it
		# is maximally public already, not a leak
	*) return 1 ;;
	esac
}

# --- Rule A: the private work tree stays encrypted ---------------------------
if [[ -d chezmoi/Development ]]; then
	while IFS= read -r f; do
		case ${f:t} in
		encrypted_*) ;;
		*)
			printf 'secret-hygiene: unencrypted file in the private work tree: %s\n' $f >&2
			fail=1
			;;
		esac
	done < <(find chezmoi/Development -type f)
fi

# --- Rule B: no encrypted value restated in the clear ------------------------
key_file=${SOPS_AGE_KEY_FILE:-$HOME/.config/sops/age/keys.txt}
if [[ ! -f $key_file ]]; then
	printf 'secret-hygiene: no age key at %s — skipping the SOPS value scan.\n' $key_file >&2
else
	export SOPS_AGE_KEY_FILE=$key_file
	search_values=()
	source_files=()
	source_keys=()
	while IFS= read -r sf; do
		case $sf in
		*.yaml | *.yml) plain=$(sops -d $sf 2>/dev/null | yq -r '.. | select(tag == "!!str") | (path | join(".")) + "\t" + .' 2>/dev/null || true) ;;
		*.json) plain=$(sops -d $sf 2>/dev/null | yq -p json -r '.. | select(tag == "!!str") | (path | join(".")) + "\t" + .' 2>/dev/null || true) ;;
		*.toml) plain=$(sops -d $sf 2>/dev/null | yq -p toml -r '.. | select(tag == "!!str") | (path | join(".")) + "\t" + .' 2>/dev/null || true) ;;
		*) continue ;;
		esac
		[[ -n $plain ]] || continue

		while IFS=$'\t' read -r keypath value; do
			# SOPS files mix credentials with ordinary config — cache dirs,
			# regions, shell names — and those legitimately recur all over the
			# repo. Only key names that denote a credential or an endpoint are
			# in scope; everything else would be noise, and noise gets ignored.
			#
			# Matched on the LEAF key, not the whole path. Matching the path made
			# the table name leak into the decision: every key under
			# secrets/hosts.toml's [hosts.*] tables matched *host*, so ordinary
			# fields like identityfile were scanned and flagged for holding
			# ~/.ssh/id_remoting — a path that is *supposed* to appear in
			# sshd.nix and the provisioning script. The leaf keeps the intent
			# (hostname, api_url, admin_password) without inheriting it from a
			# parent that merely happens to be called "hosts".
			leafkey=${keypath##*.}
			case ${(L)leafkey} in
			*url* | *host* | *endpoint* | *token* | *secret* | *password* | *passwd* | *api_key* | *apikey* | *_pat) ;;
			*) continue ;;
			esac

			# Short or whitespace-bearing values produce noise, not signal.
			((${#value} >= 8)) || continue
			case $value in *[[:space:]]*) continue ;; esac

			# A stored URL leaks just as badly as its bare hostname — and the
			# bare host is the form that actually shows up in prose. Scan the
			# full value AND, for a URL, the host on its own. Without this the
			# check misses exactly what it was written to catch.
			needles=($value)
			case $value in
			*://*)
				host=${value#*://} # strip scheme
				host=${host%%/*}   # strip path
				host=${host##*@}   # strip userinfo
				host=${host%%:*}   # strip port
				((${#host} >= 8)) && needles+=($host)
				;;
			esac

			for needle in $needles; do
				is_exempt_value $needle && continue

				search_values+=("$needle")
				source_files+=("$sf")
				source_keys+=("$keypath")
			done
		done <<<$plain
	done < <(find secrets hosts -type f \( -name '*.yaml' -o -name '*.yml' -o -name '*.json' -o -name '*.toml' \) -path '*secrets*' 2>/dev/null)

	# Walk the tree once, feeding unique patterns over a pipe. Preserve word
	# boundaries so a short address cannot match a longer address by prefix.
	if ((${#search_values})); then
		search=(rg --no-config --fixed-strings --word-regexp --file -)
		rc=0
		candidates=$(print -rl -- "${(@u)search_values}" | "$search[@]" --files-with-matches --null \
			--glob '!.git' --glob '!secrets/**' --glob '!hosts/*/secrets/**' \
			--glob '!**/*.age' --glob '!result' --glob '!result-*' \
			--glob '!scripts/check-secret-hygiene.sh' .) || rc=$?
		if ((rc > 1)); then
			print -ru2 -- 'secret-hygiene: repository search failed'
			exit "$rc"
		fi

		# Only a dirty tree needs per-key attribution. Independent searches
		# catch overlapping URL and hostname matches as well as duplicate keys.
		if ((rc == 0)); then
			fail=1
			files=("${(@0)candidates}")
			for ((i = 1; i <= ${#search_values}; i++)); do
				rc=0
				hits=$(print -r -- "$search_values[i]" | "$search[@]" --json -- $files |
					jq -r 'select(.type == "match") | "  \(.data.path.text // .data.path.bytes):\(.data.line_number)"') || rc=$?
				if ((rc > 1)); then
					print -ru2 -- 'secret-hygiene: location search failed'
					exit "$rc"
				fi
				if [[ -n $hits ]]; then
					printf 'secret-hygiene: %s (%s) appears in the clear:\n' "$source_files[i]" "$source_keys[i]" >&2
					print -ru2 -- "$hits"
				fi
			done
		fi
	fi
fi

if ((fail)); then
	cat >&2 <<'MSG'

This repo is public. Encrypt the value instead of inlining it:
  - work-repo files  -> chezmoi/Development/**, named encrypted_<name>
                        (age; see the existing encrypted_CLAUDE.md.age)
  - URLs, hosts, tokens -> secrets/*.yaml via `sops`, declared in
                        home-manager/modules/sops.nix, then read at runtime
                        from the materialized path
Docs should point at the materialized path, never restate the value.
MSG
	exit 1
fi

print -r -- 'secret-hygiene OK: work tree encrypted, no SOPS value restated in the clear'
