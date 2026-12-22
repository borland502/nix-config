{
  config,
  lib,
  ...
}: let
  homeDirectory = config.home.homeDirectory;

  # chezmoi deploys the script (chezmoi/dot_local/bin/executable_backup-caitsith),
  # not nix, so this is a plain path and the unit guards on its existence.
  backupScript = "${homeDirectory}/.local/bin/backup-caitsith";

  # systemd user units do not inherit the login shell's PATH. Nix profile first
  # so the scheduled run uses the same rclone as rclone-mounts.nix and an
  # interactive run; the OS paths cover coreutils. The script's zsh
  # shebang also resolves through this PATH.
  unitPath = lib.concatStringsSep ":" [
    "${config.home.profileDirectory}/bin"
    "${homeDirectory}/.local/bin"
    "/usr/local/bin"
    "/usr/bin"
    "/bin"
  ];
in {
  # Daily mirror of caitsith's saves and scraped media to alisaie. The script
  # header explains why saves use sync with --max-delete and media uses copy.
  systemd.user = {
    services.caitsith-backup = {
      Unit = {
        Description = "Mirror caitsith saves and scraped media to alisaie";
        Documentation = "man:rclone(1)";
        ConditionFileIsExecutable = backupScript;
      };
      Service = {
        Type = "oneshot";
        ExecStart = backupScript;
        Environment = ["PATH=${unitPath}"];
        Nice = 10;
        IOSchedulingClass = "idle";
        # A first media pass can copy gigabytes; the 90s default would kill it.
        TimeoutStartSec = "6h";
      };
    };

    timers.caitsith-backup = {
      Unit.Description = "Daily caitsith -> alisaie backup";
      Timer = {
        OnCalendar = "*-*-* 03:30:00";
        RandomizedDelaySec = "15m";
        Persistent = true;
      };
      Install.WantedBy = ["timers.target"];
    };
  };
}
