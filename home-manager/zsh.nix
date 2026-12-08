_: let
  c = import ./lib/colors.nix;
  # Aliases live in TOML rather than inline Nix so the same set is editable
  # (and readable) outside the flake. Read from the repo copy — flake eval is
  # pure, so the deployed ~/.config/zsh/aliases.toml is not reachable here;
  # chezmoi deploys that copy from this same file.
  inherit (builtins.fromTOML (builtins.readFile ../chezmoi/dot_config/zsh/aliases.toml)) aliases;
in {
  programs.zsh = {
    enable = true;
    enableCompletion = true;
    autosuggestion.enable = true;
    syntaxHighlighting.enable = true;

    defaultKeymap = "viins";

    initContent = ''
      # Set zsh options
      setopt NO_BEEP
      setopt NO_FLOW_CONTROL
      setopt PROMPT_SUBST
      setopt LONG_LIST_JOBS
      setopt NONOMATCH
      setopt NOTIFY
      setopt HASH_LIST_ALL
      setopt COMPLETE_IN_WORD
      setopt NO_SH_WORD_SPLIT
      setopt INTERACTIVE_COMMENTS

      # Kitty terminal configuration
      if [[ "$TERM" == "xterm-kitty" ]]; then
        export TERM="xterm-256color"
        alias ssh="kitty +kitten ssh"
      fi

      # Enable VS Code terminal shell integration even with custom zsh init.
      if [[ "$TERM_PROGRAM" == "vscode" ]]; then
        if command -v code >/dev/null 2>&1; then
          source "$(code --locate-shell-integration-path zsh)"
        fi
      fi

      # Initialize shell integrations
      eval "$(zoxide init zsh)"

      # FZF integration
      if command -v fzf >/dev/null 2>&1; then
        source <(fzf --zsh)
      fi

      # `ping HOST` shows the graph. Any flag, pipe or capture gets the real
      # ping: prettyping exits 0 even when the host is unreachable.
      ping() {
        if [[ -t 1 && $# -eq 1 && $1 != -* ]] && command -v prettyping >/dev/null 2>&1; then
          prettyping --nolegend "$1"
        else
          command ping "$@"
        fi
      }

      # Initialize Starship through PATH so shell startup does not depend on a
      # hardcoded store or Homebrew path.
      if [[ "$TERM" != "dumb" ]] && command -v starship >/dev/null 2>&1; then
        eval "$(starship init zsh)"
      fi
    '';

    # Aliases come from chezmoi/dot_config/zsh/aliases.toml
    # (deployed to ~/.config/zsh/aliases.toml).
    shellAliases = aliases;

    envExtra = ''
          # Ensure the nix daemon profile is loaded in non-interactive shells.
          # /etc/zshrc covers interactive shells; .zshenv (this file) covers all others.
          if [ -e '/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh' ]; then
            . '/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh'
          fi

          # If an old standalone Home Manager profile path is present, remove it.
          # nix-darwin + home-manager module exposes the right profile via /etc/profiles.
          path=(''${path:#$HOME/.local/state/nix/profiles/home-manager/home-path/bin})
          export PATH=''${(j/:/)path}

          # Prefer nix-darwin system/user profiles early in PATH.
          # This avoids accidentally running stale binaries from an inherited PATH.
          if [[ -d "/etc/profiles/per-user/$USER/bin" ]]; then
            export PATH="/etc/profiles/per-user/$USER/bin:$PATH"
          fi
          if [[ -d "/run/wrappers/bin" ]]; then
            export PATH="/run/wrappers/bin:$PATH"
          fi
          if [[ -d "/run/current-system/sw/bin" ]]; then
            export PATH="/run/current-system/sw/bin:$PATH"
          fi

          # Color scheme exports — values sourced from lib/colors.nix
          export base00="${c.base00}"
          export base01="${c.base01}"
          export base02="${c.base02}"
          export base03="${c.base03}"
          export base04="${c.base04}"
          export base05="${c.base05}"
          export base06="${c.base06}"
          export base07="${c.base07}"
          export base08="${c.base08}"
          export base09="${c.base09}"
          export base0a="${c.base0A}"
          export base0b="${c.base0B}"
          export base0c="${c.base0C}"
          export base0d="${c.base0D}"
          export base0e="${c.base0E}"
          export base0f="${c.base0F}"
          export base10="${c.base10}"
          export base11="${c.base11}"
          export base12="${c.base12}"
          export base13="${c.base13}"
          export base14="${c.base14}"
          export base15="${c.base15}"
          export base16="${c.base16}"
          export base17="${c.base17}"
          export base8x0c="${c.extras.darkMidtone}"
          export blue="${c.base0C}"
          export green="${c.base0B}"
          export orange="${c.base09}"
          export purple="${c.base0D}"
          export red="${c.base08}"
          export yellow="${c.extras.yellowDim}"

          # Terminal and editor configuration
          export EDITOR="vim"
          export TERM="xterm-256color"
          export KITTY_TERM="kitty"

          # XDG directories (set only if not already defined)
          export XDG_BIN_HOME="''${XDG_BIN_HOME:-$HOME/.local/bin}"
          export XDG_CACHE_HOME="''${XDG_CACHE_HOME:-$HOME/.cache}"
          export XDG_CONFIG_HOME="''${XDG_CONFIG_HOME:-$HOME/.config}"
          export XDG_DATA_HOME="''${XDG_DATA_HOME:-$HOME/.local/share}"
          export XDG_LIB_HOME="''${XDG_LIB_HOME:-$HOME/.local/lib}"
          export XDG_STATE_HOME="''${XDG_STATE_HOME:-$HOME/.local/state}"
          export GOBIN="''${GOBIN:-$XDG_BIN_HOME}"
          export CLAUDE_CONFIG_DIR="''${XDG_CONFIG_HOME:-$HOME/.config}/claude"
          export COPILOT_HOME="''${XDG_CONFIG_HOME:-$HOME/.config}/copilot"
          export COPILOT_CACHE_HOME="''${COPILOT_CACHE_HOME:-$XDG_CACHE_HOME/copilot/runtime}"
          # Codex has no XDG support; CODEX_HOME is its only lever. Held back
          # while ~/.codex is still a real directory (darwin's linkCodexHome
          # activation has not migrated it yet), so the CLI never starts a
          # second, empty state dir beside the one ChatGPT.app is using.
          if [ ! -d "$HOME/.codex" ] || [ -L "$HOME/.codex" ]; then
            export CODEX_HOME="''${XDG_CONFIG_HOME:-$HOME/.config}/codex"
          fi

          # Development environment
          export CAN_USE_SUDO=1
          export DOCKER_BUILDKIT=1
          export GOMPLATE_CONFIG="$XDG_CONFIG_HOME/gomplate/gomplate.yaml"

          # UI configuration
          export GUM_CHOOSE_CURSOR_FOREGROUND="$green"
          export GUM_CHOOSE_ITEM_FOREGROUND="$blue"
          export GUM_CHOOSE_SELECTED_FOREGROUND="$purple"
          export GUM_INPUT_CURSOR_FOREGROUND="$green"
          export GUM_INPUT_PLACEHOLDER="What is the value?"
          export GUM_INPUT_PROMPT="> "
          export GUM_INPUT_PROMPT_FOREGROUND="$blue"
          export GUM_INPUT_WIDTH=120
          export HAS_ALLOW_UNSAFE='y'

          # Homebrew configuration
          export HOMEBREW_NO_ANALYTICS=
          export HOMEBREW_NO_INSTALL_CLEANUP=true

          # Other tools
          export UNISON="$XDG_CONFIG_HOME/unison"
          export _ZO_DOCTOR=0

          # Ensure Homebrew is in PATH (important for GUI terminals)
      export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"

      # Ensure local user bin directory is available for tools like pipx
      export PATH="$XDG_BIN_HOME:$PATH"
    '';

    history = {
      save = 90000;
      size = 90000;
      expireDuplicatesFirst = true;
      ignoreAllDups = true;
    };
  };
}
