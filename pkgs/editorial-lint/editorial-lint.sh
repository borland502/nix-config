#!/usr/bin/env -S zsh -f
# Keep source checking explicit: Vale silently skips unsupported binary formats.
emulate -R zsh
setopt err_exit no_unset pipe_fail

usage() {
	printf '%s\n' 'Usage: editorial-lint [--profile NAME] FILE...' \
		'Check .md, .markdown, .html, .htm, .xhtml, or .txt sources with Vale.' \
		'Profiles: microsoft (default), google, redhat. Put the option before files.' \
		'Outputs Vale JSON; preserves Vale exit status. Does not edit files.' \
		'Use ./ before a relative filename beginning with a dash.'
}

if [ "$ARGC" -eq 1 ] && [ "$1" = "--help" ]; then
	usage
	exit 0
fi
editorial_profile=microsoft
case "${1-}" in
--profile)
	if [ "$ARGC" -lt 2 ]; then
		printf '%s\n' 'editorial-lint: --profile requires a name' >&2
		exit 2
	fi
	editorial_profile="$2"
	shift 2
	;;
--profile=*)
	editorial_profile="${1#--profile=}"
	shift
	;;
esac

case "$editorial_profile" in
microsoft | google | redhat) ;;
*)
	printf 'editorial-lint: unknown profile: %s\n' "$editorial_profile" >&2
	exit 2
	;;
esac

if [ "$ARGC" -eq 0 ]; then
	usage >&2
	exit 2
fi

for source_file; do
	case "$source_file" in
	-*)
		printf 'editorial-lint: expected a source file, got option: %s\n' "$source_file" >&2
		exit 2
		;;
	*.md | *.markdown | *.html | *.htm | *.xhtml | *.txt) ;;
	*)
		printf 'editorial-lint: unsupported source format: %s\n' "$source_file" >&2
		exit 2
		;;
	esac
	if [ ! -f "$source_file" ]; then
		printf 'editorial-lint: source file not found: %s\n' "$source_file" >&2
		exit 2
	fi
done

exec "@vale@" --config="@profiles@/$editorial_profile.ini" --output=JSON "$@"
