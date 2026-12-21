{config, ...}: let
  # chezmoi deploys the script (chezmoi/dot_local/bin/executable_kdeconnect-watchdog),
  # not nix, so this is a plain path and the unit guards on its existence.
  watchdogScript = "${config.home.homeDirectory}/.local/bin/kdeconnect-watchdog";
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
