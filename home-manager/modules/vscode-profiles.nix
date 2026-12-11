# VS Code profiles, shared by every host that installs VS Code.
#
# Imported by home.nix (Linux) and home-darwin.nix. NOT imported by
# home-wsl.nix: WSL does not install VS Code at all — the editor runs on the
# Windows side and only its server needs settings, which home-wsl.nix writes
# directly to ~/.vscode-server/{data/User,data/Machine}/settings.json. There is
# no profile directory there to manage.
#
# common.nix owns the parts that are the same everywhere `programs.vscode` is
# enabled at all (enable, the shared userSettings, nix-ide on the default
# profile); this module owns the profile *layout* on top of that.
{
  config,
  pkgs,
  lib,
  ...
}: let
  inherit (config.nixConfig.host) isWsl;
  vscodeEnabled = !isWsl && pkgs ? vscode;

  # VS Code profiles do NOT inherit the default profile's settings — a profile
  # without its own settings.json starts from stock VS Code. Re-use the shared
  # settings so the language profiles keep the Stylix theme, fonts, and zsh
  # terminal instead of looking like a fresh install. common.nix applies the
  # same set to the default profile.
  baseUserSettings = import ../lib/code-editor-user-settings.nix {inherit pkgs;};

  # Team repos commit machine-local JDK paths to their .vscode/settings.json —
  # mdp-application points java.jdt.ls.java.home and java.configuration.runtimes
  # at the Homebrew corretto@11 bundle this Mac dropped 2026-09-08, and every
  # worktree carries a copy. Upstream scopes both settings machine-overridable,
  # so a workspace value beats the Java profile's pkgs.jdk pin and jdt.ls
  # refuses to start ("points to a missing or inaccessible folder"); once it
  # does start, a stale runtime path raises "Invalid runtime for JavaSE-11".
  # Re-scope both to `machine` (user or remote settings only): VS Code then
  # discards workspace values for them, and a project's bytecode level still
  # comes from its own build files (`--release 11`).
  redhatJava = pkgs.vscode-extensions.redhat.java.overrideAttrs (old: {
    nativeBuildInputs = (old.nativeBuildInputs or []) ++ [pkgs.jq];
    postInstall =
      (old.postInstall or "")
      + ''
        manifest="$out/share/vscode/extensions/redhat.java/package.json"
        keys='["java.jdt.ls.java.home", "java.configuration.runtimes"]'
        jq --argjson keys "$keys" '
          .contributes.configuration |= map(
            if .properties then
              .properties |= with_entries(
                if (.key | IN($keys[])) then .value.scope = "machine" else . end)
            else . end)
        ' "$manifest" > "$manifest.tmp"
        mv "$manifest.tmp" "$manifest"
        # Fail the build if an upstream rename leaves either setting unpatched.
        jq -e --argjson keys "$keys" '
          [.contributes.configuration[].properties // {} | to_entries[]
            | select(.key | IN($keys[])) | .value.scope]
          == ["machine", "machine"]
        ' "$manifest" > /dev/null
      '';
  });

  # The Java debugger writes endpoint files during activation. Its install
  # directory is immutable under Nix, so use VS Code's writable global storage
  # for those files while keeping bundled script lookup in the extension path.
  javaDebug = pkgs.vscode-extensions.vscjava.vscode-java-debug.overrideAttrs (old: {
    postInstall =
      (old.postInstall or "")
      + ''
        substituteInPlace "$out/share/vscode/extensions/vscjava.vscode-java-debug/dist/extension.js" \
          --replace-fail 'registerNoConfigDebug)(e.environmentVariableCollection,e.extensionPath)' 'registerNoConfigDebug)(e.environmentVariableCollection,e.extensionPath,e.globalStorageUri.fsPath)' \
          --replace-fail 'registerNoConfigDebug=function(e,t)' 'registerNoConfigDebug=function(e,t,storagePath)' \
          --replace-fail 'o.join(t,".noConfigDebugAdapterEndpoints")' 'o.join(storagePath,".noConfigDebugAdapterEndpoints")'
      '';
  });

  # Sublime keymap: not in nixpkgs' vscode-extensions set, so pinned from the
  # marketplace. Shared by every profile so the keybindings follow the user.
  sublimeKeymap = pkgs.vscode-utils.extensionsFromVscodeMarketplace [
    {
      name = "sublime-keybindings";
      publisher = "ms-vscode";
      version = "4.1.10";
      sha256 = "sha256-XlogenuBmP+tE18VLH4lUSpOq/7d022n8HgXnKjY3n0=";
    }
  ];

  # Git worktree management: not in nixpkgs' vscode-extensions set, so pinned
  # from the marketplace like sublimeKeymap above. jackiotyu.git-worktree-manager
  # is the most-installed genuine worktree manager (30.3k installs, 5.0/8
  # ratings, last published 2026-08-11). It is the only worktree extension
  # declared here, on every profile including default: GitWorktrees.git-worktrees
  # (second at 22.6k) was dropped because its publisher ID names nobody and the
  # .vsix leaves author/homepage/bugs null — the only attribution is the repo
  # owner and an MIT copyright line. letmaik.git-tree-compare outranks both on a
  # "worktree" search with 253k installs but is unrelated — it diffs the working
  # tree against a branch and manages no worktrees.
  gitWorktreeManager = pkgs.vscode-utils.extensionsFromVscodeMarketplace [
    {
      name = "git-worktree-manager";
      publisher = "jackiotyu";
      version = "3.27.0";
      sha256 = "sha256-L1Hpv/d8lRNCEhy64s4G3l1KK9u7xV5pGqNEECDKwHc=";
    }
  ];

  # Shell-script extensions that nixpkgs' vscode-extensions set does not carry,
  # pinned from the marketplace like sublimeKeymap above. Marketplace install
  # counts on 2026-08-26: bash-debug 1.38M (the only maintained-enough bash
  # debugger and the 4th most-installed shell extension overall), shellman
  # 409k, shebang-snippets 221k. The three nixpkgs-packaged ones the Shell
  # profile also uses outrank all of these — shell-format 2.68M, shellcheck
  # 2.24M, bash-ide 1.19M.
  shellMarketplace = pkgs.vscode-utils.extensionsFromVscodeMarketplace [
    {
      name = "bash-debug";
      publisher = "rogalmic";
      version = "0.3.9";
      sha256 = "sha256-f8FUZCvz/PonqQP9RCNbyQLZPnN5Oce0Eezm/hD19Fg=";
    }
    {
      # Snippet library for the argument parsing / getopts / trap boilerplate.
      name = "shellman";
      publisher = "remisa";
      version = "5.7.0";
      sha256 = "sha256-ggRe7r1h11TUDzyXCZbaaoI8g3YKdZR0iBLI/0nmiPs=";
    }
    {
      name = "shebang-snippets";
      publisher = "rpinski";
      version = "1.1.0";
      sha256 = "sha256-biv0Ccdfwd68hsY8UwLc+0vAnfmV+Ngnqie3QOo6VBc=";
    }
  ];

  taskExtension = pkgs.vscode-utils.extensionsFromVscodeMarketplace [
    {
      publisher = "task";
      name = "vscode-task";
      version = "1.0.1";
      sha256 = "sha256-u96AGSvCCa5snx3iDlZ53VFwyBwuQUIZzwuWNMcK0cY=";
    }
  ];

  # Baseline every *language* profile gets on top of its language tooling.
  # Deliberately not applied to the default profile, which stays as-is.
  languageProfileBase =
    (with pkgs.vscode-extensions; [
      mhutchie.git-graph
      donjayamanne.githistory
      pkief.material-icon-theme
      usernamehw.errorlens
      editorconfig.editorconfig
      streetsidesoftware.code-spell-checker
      tamasfe.even-better-toml
      redhat.vscode-yaml
      davidanson.vscode-markdownlint
      ms-azuretools.vscode-docker
      ms-vscode-remote.remote-containers
      github.vscode-pull-request-github
    ])
    ++ sublimeKeymap
    ++ gitWorktreeManager;

  # One VS Code profile per language stack. The attribute name is both the
  # display name in the profile picker and the directory under
  # ~/.config/Code/User/profiles/, so keep it short and space-free.
  languageProfiles = {
    Go = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          golang.go
          humao.rest-client
        ]);
      userSettings =
        baseUserSettings
        // {
          # go.alternateTools in the shared settings already points the
          # toolchain at the Nix store copies, so never let the extension try
          # to `go install` its own.
          "go.toolsManagement.autoUpdate" = false;
          "launch" = {
            version = "0.2.0";
            configurations = [
              {
                name = "Go: main package";
                type = "go";
                request = "launch";
                mode = "debug";
                program = "\${workspaceFolder}";
                cwd = "\${workspaceFolder}";
                console = "integratedTerminal";
              }
            ];
          };
          "[go]" = {
            "editor.defaultFormatter" = "golang.go";
            "editor.codeActionsOnSave" = {
              "source.organizeImports" = "explicit";
            };
          };
        };
    };

    Python = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          ms-python.python
          humao.rest-client
          ms-python.vscode-pylance
          ms-python.debugpy
          ms-python.mypy-type-checker
          charliermarsh.ruff
          ms-toolsai.jupyter
        ]);
      userSettings =
        baseUserSettings
        // {
          "python.defaultInterpreterPath" = "${pkgs.python3}/bin/python3";
          "python.analysis.typeCheckingMode" = "basic";
          "launch" = {
            version = "0.2.0";
            configurations = [
              {
                name = "Python: main.py";
                type = "debugpy";
                request = "launch";
                program = "\${workspaceFolder}/main.py";
                cwd = "\${workspaceFolder}";
                console = "integratedTerminal";
              }
            ];
          };
          "[python]" = {
            "editor.formatOnType" = true;
            "editor.defaultFormatter" = "charliermarsh.ruff";
            "editor.codeActionsOnSave" = {
              "source.organizeImports.ruff" = "explicit";
            };
          };
        };
    };

    # Java + Spring Boot.
    Java = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          redhatJava
          redhat.vscode-xml
          humao.rest-client
          vscjava.vscode-java-pack
          javaDebug
          vscjava.vscode-java-test
          vscjava.vscode-java-dependency
          vscjava.vscode-maven
          vscjava.vscode-gradle
          vscjava.vscode-spring-initializr
        ])
        # The Spring Boot halves of the usual "Spring Boot Extension Pack" are
        # not in nixpkgs' vscode-extensions set.
        ++ pkgs.vscode-utils.extensionsFromVscodeMarketplace [
          {
            # Spring Boot Tools (language server for .properties/.yml + @-annotations)
            name = "vscode-spring-boot";
            publisher = "vmware";
            version = "2.4.2026080800";
            sha256 = "sha256-1wW2MaHt8JtXJA8UzJ7cjcA/7FWX8Sv7M0fz1XXDagI=";
          }
          {
            name = "vscode-spring-boot-dashboard";
            publisher = "vscjava";
            version = "0.14.2025041702";
            sha256 = "sha256-gtEn4UD5Ft+JJqHcz/Eh4t2njOZJg2NRVtfD8Hy4LT8=";
          }
        ];
      userSettings =
        baseUserSettings
        // {
          # home-darwin.nix now puts pkgs.jdk on PATH, but jdt.ls is still pinned to
          # the store path explicitly: VS Code launched from the Dock inherits
          # launchd's environment, not the shell's, so PATH is not a reliable
          # way to hand the language server a JDK. These two keys are
          # user-only via redhatJava above, so a workspace's committed
          # java.jdt.ls.java.home / runtimes cannot move the server off 21
          # (its minimum); the import.gradle key is still workspace-overridable.
          "java.jdt.ls.java.home" = pkgs.jdk.home;
          "java.import.gradle.java.home" = pkgs.jdk.home;
          "launch" = {
            version = "0.2.0";
            configurations = [
              {
                name = "Java: main class";
                type = "java";
                request = "launch";
                # Let the Java debugger discover the main class (and offer
                # a picker when there is more than one).
                cwd = "\${workspaceFolder}";
                console = "integratedTerminal";
              }
            ];
          };
          "java.configuration.runtimes" = [
            {
              name = "JavaSE-21";
              path = pkgs.jdk.home;
              default = true;
            }
          ];
          "[java]" = {
            "editor.defaultFormatter" = "redhat.java";
          };
        }
        // lib.optionalAttrs (lib.meta.availableOn pkgs.stdenv.hostPlatform pkgs.vscode-extensions.redhat.vscode-xml) {
          "[xml]"."editor.defaultFormatter" = "redhat.vscode-xml";
        };
    };

    NodeJS = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          humao.rest-client
          dbaeumer.vscode-eslint
          esbenp.prettier-vscode
          bradlc.vscode-tailwindcss
          christian-kohler.npm-intellisense
          christian-kohler.path-intellisense
          wix.vscode-import-cost
          yoavbls.pretty-ts-errors

          # Angular. ng-template is the official language service (template
          # type-checking, go-to-definition across .ts/.html, completions
          # inside decorators) — 9.7M installs, published 2026-08-12. nixpkgs
          # carries 21.2.3 against a 22.1.0 marketplace release; one minor
          # behind is preferred here over a hand-pinned sha256 that goes stale
          # silently.
          angular.ng-template

          # Class/id completion inside HTML and JSX, sourced from the
          # workspace's own stylesheets. 29.6M installs, published 2026-02-12
          # — the most-installed extension on both the "angular" and "react"
          # marketplace searches after Prettier.
          ecmel.vscode-html-css

          # React CSS-in-JS: highlighting and IntelliSense inside styled.*
          # template literals. 2.0M installs.
          styled-components.vscode-styled-components

          # Official Vitest runner (test explorer, per-test debug, watch).
          # 1.1M installs, published 2026-07-20. Complements orta.vscode-jest
          # below, which only understands Jest projects. ZixuanChen.vitest-
          # explorer is the DEPRECATED extension this one replaced — do not
          # re-add it.
          vitest.explorer
        ])
        ++ pkgs.vscode-utils.extensionsFromVscodeMarketplace [
          {
            name = "vscode-jest";
            publisher = "orta";
            version = "6.4.4";
            sha256 = "sha256-aAS52nwAtoMxrFoWD2Ow4LSKgCiBEZvAP6H2xYXMUzY=";
          }
          {
            name = "es7-react-js-snippets";
            publisher = "dsznajder";
            version = "4.4.3";
            sha256 = "sha256-QF950JhvVIathAygva3wwUOzBLjBm7HE3Sgcp7f20Pc=";
          }
          {
            # Angular Snippets. 5.4M installs, 4.81/5, published 2026-07-20 —
            # tracks the Angular major (this is the v22 release). Every rival
            # snippet pack has lost its maintainer: Mikael.Angular-BeastCode
            # (2.7M) last shipped 2024-02, alexiv.vscode-angular2-files (997k)
            # 2020-08, infinity1207.angular2-switcher (1.0M) 2022-05.
            name = "Angular2";
            publisher = "johnpapa";
            version = "22.0.0";
            sha256 = "sha256-7Wy9HBEqrOynyPNC5XwcHiC6oqQHGps30PkTD1I3egE=";
          }
          {
            # Angular Schematics: runs `ng generate` from the explorer context
            # menu with the schematic's real option list. 1.5M installs,
            # published 2026-08-19.
            name = "angular-schematics";
            publisher = "cyrilletuzi";
            version = "8.1.0";
            sha256 = "sha256-tWZST4QejQ4qx8He38YtFgufWu5O8/Da7LLdZnp8wDw=";
          }
          {
            # Official Playwright Test integration — run and debug specs from
            # the test explorer, pick locators, record new tests. 2.9M
            # installs, published 2026-04-29.
            name = "playwright";
            publisher = "ms-playwright";
            version = "1.1.19";
            sha256 = "sha256-N2U+KvmqslmjXSpHovIbT/iVbSV6JrTu1UsoiolW9/Y=";
          }
        ];
      userSettings =
        baseUserSettings
        // {
          "eslint.useFlatConfig" = true;
          # Profile-level defaults work without a per-project launch.json.
          "launch" = let
            launchFile = label: program: {
              name = "Node.js: ${label}";
              inherit program;
              type = "node";
              request = "launch";
              cwd = "\${workspaceFolder}";
              console = "integratedTerminal";
              # Node 24 runs erasable TypeScript directly. Projects needing
              # tsconfig transforms or loaders can use a workspace config.
              runtimeExecutable = "${pkgs.nodejs}/bin/node";
              skipFiles = ["<node_internals>/**"];
            };
          in {
            version = "0.2.0";
            configurations =
              [(launchFile "Current File" "\${file}")]
              ++ map (entryPoint: launchFile entryPoint "\${workspaceFolder}/${entryPoint}") [
                "index.js"
                "index.ts"
                "main.js"
                "main.ts"
              ];
          };
          "javascript.updateImportsOnFileMove.enabled" = "always";
          "typescript.updateImportsOnFileMove.enabled" = "always";
          # Renames the matching open/close tag in HTML, Angular templates and
          # JSX. This is why formulahendry.auto-rename-tag (25.8M installs) is
          # deliberately absent: VS Code has done this natively since 1.53 and
          # the extension has not shipped since 2022-02.
          "editor.linkedEditing" = true;
          # Angular components put the template in a .html file, so this
          # profile now edits HTML directly and needs a named formatter for it
          # like the JS/TS blocks below.
          "[markdown]"."editor.defaultFormatter" = "esbenp.prettier-vscode";
          "[html]" = {
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          "[javascript]" = {
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          "[javascriptreact]" = {
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          "[json]" = {
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          "[jsonc]" = {
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          # formatOnSave stays off for TS/TSX (the shared settings turn it off
          # deliberately); this only names the formatter for an explicit
          # "Format Document".
          "[typescript]" = {
            "editor.formatOnSave" = false;
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
          "[typescriptreact]" = {
            "editor.formatOnSave" = false;
            "editor.defaultFormatter" = "esbenp.prettier-vscode";
          };
        };
    };

    Nix = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          jnoortheen.nix-ide
          mkhl.direnv
        ])
        ++ taskExtension;
      userSettings =
        baseUserSettings
        // {
          "[nix]"."editor.defaultFormatter" = "jnoortheen.nix-ide";
        };
    };

    # POSIX sh / bash scripting. mkhl.direnv is in here rather than in
    # languageProfileBase because this is the profile used on repos like this
    # one, where every script is entered through a .envrc.
    Shell = {
      extensions =
        languageProfileBase
        ++ (with pkgs.vscode-extensions; [
          timonwong.shellcheck
          foxundermoon.shell-format
          mads-hartmann.bash-ide-vscode
          jetmartin.bats
          mkhl.direnv
        ])
        ++ shellMarketplace
        ++ taskExtension;
      userSettings =
        baseUserSettings
        // {
          # All three of these ship a bundled binary or expect one on PATH.
          # Point them at the store copies common.nix already installs so the
          # editor and `task lint:sh` cannot disagree about versions.
          "shellcheck.executablePath" = "${pkgs.shellcheck}/bin/shellcheck";
          "shellcheck.enableQuickFix" = true;
          "shellcheck.run" = "onType";
          "shellformat.path" = "${pkgs.shfmt}/bin/shfmt";
          # -i 0 (tab indent) matches `task fmt:sh` and CI; without it the
          # extension formats with spaces and every save fights the linter.
          "shellformat.flag" = "-i 0";
          "bashIde.shellcheckPath" = "${pkgs.shellcheck}/bin/shellcheck";
          "bashIde.shfmt.path" = "${pkgs.shfmt}/bin/shfmt";

          # bash-ide also registers a shellscript formatter, so name the one
          # that should win — otherwise formatOnSave prompts on every save.
          "[shellscript]" = {
            "editor.defaultFormatter" = "foxundermoon.shell-format";
          };

          # shellcheck's default ignorePatterns already skips .zsh/.zshrc (it
          # cannot parse zsh); add the chezmoi-prefixed copies of those, which
          # the shared files.associations maps to shellscript.
          "shellcheck.ignorePatterns" = {
            "**/dot_zshrc" = true;
            "**/dot_zshenv" = true;
            "**/dot_zprofile" = true;
            "**/*.zsh.tmpl" = true;
          };

          # bash-debug takes every path from the launch config and defaults
          # them to FHS locations (/usr/local/bin/bashdb, /usr/bin/cat, ...)
          # that do not exist on NixOS, so F5 fails out of the box. VS Code
          # honours a "launch" key in user settings, which gives the profile a
          # working global config without a launch.json in every repo.
          "launch" = {
            version = "0.2.0";
            configurations = [
              {
                type = "bashdb";
                request = "launch";
                name = "Bash-Debug (current file)";
                program = "\${file}";
                cwd = "\${workspaceFolder}";
                pathBash = "${pkgs.bash}/bin/bash";
                pathBashdb = "${pkgs.bashdb}/bin/bashdb";
                pathBashdbLib = "${pkgs.bashdb}/share/bashdb";
                pathCat = "${pkgs.coreutils}/bin/cat";
                pathMkfifo = "${pkgs.coreutils}/bin/mkfifo";
                pathPkill = "${pkgs.procps}/bin/pkill";
              }
            ];
          };
        };
    };
  };

  # VS Code sync compares top-level keys, including language override blocks.
  defaultUserSettings = {
    "[nix]"."editor.defaultFormatter" = "jnoortheen.nix-ide";
    "[markdown]"."editor.defaultFormatter" = "esbenp.prettier-vscode";
  };
  managedSettings = [baseUserSettings defaultUserSettings] ++ map (profile: profile.userSettings) (builtins.attrValues languageProfiles);
  ignoredSettings =
    lib.filter (name: !(builtins.elem name ["settingsSync.ignoredSettings" "settingsSync.ignoredExtensions"]))
    (lib.unique (lib.concatMap builtins.attrNames managedSettings));
  allExtensions =
    lib.concatMap (profile: profile.extensions) (builtins.attrValues languageProfiles)
    ++ config.programs.vscode.profiles.default.extensions;
  ignoredExtensions =
    lib.unique (map (extension: extension.vscodeExtUniqueId)
      (lib.filter (extension: extension ? vscodeExtUniqueId && lib.meta.availableOn pkgs.stdenv.hostPlatform extension) allExtensions));
in {
  # Stylix themes only the profiles it is told about; without this the language
  # profiles get no Stylix theme extension and workbench.colorTheme = "Stylix"
  # resolves to nothing.
  stylix.targets.vscode.profileNames =
    lib.mkIf vscodeEnabled (["default"] ++ builtins.attrNames languageProfiles);

  # NOTE: declaring any profile other than `default` flips home-manager's
  # `programs.vscode.mutableExtensionsDir` to false, which makes
  # ~/.vscode/extensions a read-only Nix symlink. Extensions installed by hand
  # from the marketplace no longer survive a switch — see the note at the
  # bottom of this block.
  programs.vscode = lib.mkIf vscodeEnabled {
    profiles = builtins.mapAttrs (_: profile:
      profile
      // {
        extensions = lib.filter (lib.meta.availableOn pkgs.stdenv.hostPlatform) profile.extensions;
      }) (
      {
        # Kept deliberately lean: the Material icon theme and Tailwind
        # IntelliSense live only in the language profiles that actually need
        # them. The git tooling is the exception — the two history viewers
        # below, plus the sublimeKeymap and gitWorktreeManager appended after
        # this list, are wanted everywhere, so they duplicate what
        # languageProfileBase already gives the language profiles.
        default.userSettings =
          defaultUserSettings
          // {
            "settingsSync.ignoredSettings" = ignoredSettings;
            "settingsSync.ignoredExtensions" = ignoredExtensions;
          };
        default.extensions =
          (with pkgs.vscode-extensions; [
            # Git history
            mhutchie.git-graph
            donjayamanne.githistory

            # Python development
            ms-python.python

            # Web development
            esbenp.prettier-vscode
            ritwickdey.liveserver

            # Remote / container development
            ms-vscode-remote.remote-containers

            # Config formats
            tamasfe.even-better-toml
            redhat.vscode-yaml
            davidanson.vscode-markdownlint
          ])
          ++ sublimeKeymap
          ++ gitWorktreeManager;
      }
      // languageProfiles
    );
    # Never declared here, and no longer present after a switch either: the
    # language profiles above make ~/.vscode/extensions an immutable Nix
    # symlink, so hand-installed marketplace extensions do not survive.
    #   amazonwebservices.aws-toolkit-vscode — dropped on purpose; not packaged
    #     in nixpkgs anyway (only amazonwebservices.amazon-q-vscode is)
    #   anthropic.claude-code — self-updating; nixpkgs lags the marketplace
    #     build and a pinned copy is immediately marked obsolete by VS Code.
    #     Reinstall from the marketplace after activation if it is wanted.
  };
}
