{
  lib,
  stdenvNoCC,
  fetchurl,
  unzip,
  vale,
  zsh,
  python3,
}: let
  styleArchives = [
    (fetchurl {
      url = "https://github.com/vale-cli/Microsoft/releases/download/v0.15.2/Microsoft.zip";
      sha256 = "c696d462128a4440b66d0ca1e8f2de38660209a3134d1ba7ea55ac1a75b7a2b6";
    })
    (fetchurl {
      url = "https://github.com/vale-cli/Google/releases/download/v0.7.2/Google.zip";
      sha256 = "c1f61ae1c4cee3f2c2ffb2912fbbdff48a02c0e47e114dfd6435b15438171d97";
    })
    (fetchurl {
      url = "https://github.com/redhat-documentation/vale-at-red-hat/releases/download/v688/RedHat.zip";
      sha256 = "d22fe8c5440dc71dbd52d5758d3f8db705a9896f85f0a4c215e1fbfb05795f93";
    })
    (fetchurl {
      url = "https://github.com/vale-cli/proselint/releases/download/v0.4.0/proselint.zip";
      sha256 = "e09f637e4a7beab802c3fb7c9259ec2b2f383fdd4b24b329e3fe50a715a45e67";
    })
  ];
  redhatLicense = fetchurl {
    url = "https://raw.githubusercontent.com/redhat-documentation/vale-at-red-hat/v688/LICENSE";
    sha256 = "7f8ae7549de044f0f338ecd8c9363f0f061c265f8be3c772044eed69fcc8a1f5";
  };
  profiles = {
    microsoft = {
      style = "Microsoft";
      overrides = "";
    };
    google = {
      style = "Google";
      overrides = "Google.Spelling = NO";
    };
    redhat = {
      style = "RedHat";
      overrides = ''
        RedHat.Spelling = NO
        # Vale.Repetition already checks repeated words.
        RedHat.RepeatedWords = NO
      '';
    };
  };
in
  stdenvNoCC.mkDerivation {
    pname = "editorial-lint";
    version = "1.1.0";
    src = ./.;
    nativeBuildInputs = [unzip];
    nativeInstallCheckInputs = [python3];
    dontBuild = true;

    installPhase = ''
      runHook preInstall
      mkdir -p "$out/bin" "$out/share/editorial-lint/styles" "$out/share/editorial-lint/profiles"
      for archive in ${lib.escapeShellArgs (map toString styleArchives)}; do
        unzip -q "$archive" -d "$out/share/editorial-lint/styles"
      done
      # Upstream incorrectly describes every PM time as night. Keep its matching logic.
      substituteInPlace "$out/share/editorial-lint/styles/proselint/DateRedundancy.yml" \
        --replace-fail ${lib.escapeShellArg "message: '''a.m.'' is always morning; ''p.m.'' is always night.'"} \
        ${lib.escapeShellArg "message: 'Avoid repeating the time of day when AM or PM already specifies it.'"}
      install -m644 ${redhatLicense} "$out/share/editorial-lint/styles/RedHat/LICENSE"
      ${lib.concatStringsSep "\n" (lib.mapAttrsToList (name: profile: ''
          substitute vale.ini "$out/share/editorial-lint/profiles/${name}.ini" \
            --replace-fail '@styles@' "$out/share/editorial-lint/styles" \
            --replace-fail '@style@' '${profile.style}' \
            --replace-fail '@overrides@' ${lib.escapeShellArg profile.overrides}
        '')
        profiles)}
      substitute editorial-lint.sh "$out/bin/editorial-lint" \
        --replace-fail '#!/usr/bin/env -S zsh -f' '#!${zsh}/bin/zsh -f' \
        --replace-fail '@vale@' '${vale}/bin/vale' \
        --replace-fail '@profiles@' "$out/share/editorial-lint/profiles"
      chmod +x "$out/bin/editorial-lint"
      runHook postInstall
    '';

    doInstallCheck = true;
    installCheckPhase = ''
      runHook preInstallCheck
      python3 test_editorial_lint.py "$out/bin/editorial-lint"
      runHook postInstallCheck
    '';

    meta = {
      description = "Check document sources with selectable, pinned Vale style profiles";
      mainProgram = "editorial-lint";
      platforms = vale.meta.platforms;
    };
  }
