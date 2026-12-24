{pkgs}:
pkgs.mkShell {
  packages = with pkgs; [
    actionlint
    age
    chezmoi
    alejandra
    coreutils # sha256sum for encrypted cache snapshot tests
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
    rclone # local alias and crypt backends for offline backup tests
    ripgrep
    ruff
    shellcheck
    shfmt
    sops
    sqlite
    statix
    taplo
    yamllint
    yq-go
    zizmor
    zsh
    zstd
  ];
}
