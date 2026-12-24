{pkgs}: let
  # Scan a representative set of directly installed CLIs, including both local
  # Go packages. The scanners and the temporary profile stay out of Home Manager.
  profile = pkgs.buildEnv {
    name = "cli-audit-profile";
    pathsToLink = ["/bin"];
    paths = with pkgs; [
      bat
      difftastic
      duf
      gopwgen
      mdq
      miller
      rclone
      starship
      viddy
      watchexec
      wordgen
    ];
  };
in
  pkgs.mkShellNoCC {
    packages = with pkgs; [cargo-audit coreutils curl gitMinimal govulncheck libarchive zsh];
    CLI_AUDIT_BIN = "${profile}/bin";
  }
