{
  config,
  lib,
  ...
}: let
  # chezmoi deploys the script (chezmoi/dot_local/bin/executable_kdeconnect-watchdog),
  # not nix, so this is a plain path and the unit guards on its existence.
  watchdogScript = "${config.home.homeDirectory}/.local/bin/kdeconnect-watchdog";

  # systemd user units do not inherit the login shell's PATH, and the script's
  # `#!/usr/bin/env -S zsh -f` needs one that reaches zsh. OS paths come first so
  # dbus-send and the process tools match the running session.
  unitPath = lib.concatStringsSep ":" [
    "/usr/local/bin"
    "/usr/bin"
    "/bin"
    "${config.home.profileDirectory}/bin"
  ];
in {
  # kdeconnectd can stay alive with :1716 bound while its DBus interface stops
  # answering, and the phone silently drops off. The script restarts it only
  # when DBus is unresponsive; the header explains why `systemctl --user
  # restart` cannot do this.
  systemd.user = {
    services.kdeconnect-watchdog = {
      Unit = {
        Description = "Restart kdeconnectd if its DBus interface hangs";
        ConditionFileIsExecutable = watchdogScript;
      };
      Service = {
        Type = "oneshot";
        ExecStart = watchdogScript;
        Environment = ["PATH=${unitPath}"];
      };
    };

    timers.kdeconnect-watchdog = {
      Unit.Description = "Check kdeconnectd DBus health every 5 minutes";
      # No Persistent=: it only applies to OnCalendar=, and a missed health
      # check has nothing to catch up on.
      Timer = {
        OnBootSec = "2min";
        OnUnitActiveSec = "5min";
      };
      Install.WantedBy = ["timers.target"];
    };
  };
}
