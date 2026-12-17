{pkgs}:
pkgs.mkShell {
  packages = with pkgs; [
    actionlint
    age
    chezmoi
    alejandra
    deadnix
    direnv # tests/test_direnv_allow_worktree.py drives a real direnv allow store
    fd
    git
    gitleaks
    go-task
    inetutils # hostname for Task host detection in an isolated environment
    jq
    markdownlint-cli2
    nix
    nodejs # tests/test_gmessages_helpers.py runs the skill's page helper offline
    python3
    ripgrep
    ruff
    shellcheck
    shfmt
    sops
    statix
    taplo
    yamllint
    yq-go
    zsh
    zstd
  ];
}
