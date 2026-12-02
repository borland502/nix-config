{
  lib,
  stdenvNoCC,
  fetchurl,
  unzip,
  vale,
  zsh,
  python3,
}: let
  microsoftVersion = "0.15.2";
  microsoft = fetchurl {
    url = "https://github.com/vale-cli/Microsoft/releases/download/v${microsoftVersion}/Microsoft.zip";
    sha256 = "c696d462128a4440b66d0ca1e8f2de38660209a3134d1ba7ea55ac1a75b7a2b6";
  };
in
  stdenvNoCC.mkDerivation {
    pname = "editorial-lint";
    version = "1.0.0";
    src = ./.;
    nativeBuildInputs = [unzip];
    nativeInstallCheckInputs = [python3];
    dontBuild = true;

    installPhase = ''
      runHook preInstall
      mkdir -p "$out/bin" "$out/share/editorial-lint/styles"
      unzip -q ${microsoft} -d "$out/share/editorial-lint/styles"
      substitute vale.ini "$out/share/editorial-lint/vale.ini" \
        --replace-fail '@styles@' "$out/share/editorial-lint/styles"
      substitute editorial-lint.sh "$out/bin/editorial-lint" \
        --replace-fail '#!/usr/bin/env -S zsh -f' '#!${zsh}/bin/zsh -f' \
        --replace-fail '@vale@' '${vale}/bin/vale' \
        --replace-fail '@config@' "$out/share/editorial-lint/vale.ini"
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
      description = "Check document sources with Vale and pinned Microsoft style rules";
      mainProgram = "editorial-lint";
      platforms = lib.platforms.linux ++ lib.platforms.darwin;
    };
  }
