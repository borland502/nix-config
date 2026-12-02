{
  lib,
  stdenv,
  fetchurl,
}: let
  version = "3.29.0";
  releases = {
    x86_64-linux = {
      platform = "Linux_64-bit";
      sha256 = "00356ae1bacd1160aa415664f3ed0d34ce9ef5319c61d31123a97366ea1a2f64";
    };
    aarch64-linux = {
      platform = "Linux_arm64";
      sha256 = "ffff63b3aaf97ca3c7e0a0c5226a8ddf7c21f21f1695e40461b0037d2189ba74";
    };
    x86_64-darwin = {
      platform = "macOS_64-bit";
      sha256 = "5c983d634074ea0a7a9b40e6450dff1035f2b406a3f79b130ec4cddd8ff14675";
    };
    aarch64-darwin = {
      platform = "macOS_arm64";
      sha256 = "62b0eb911aa9255ad4520afa5284d0b8a27f11eea5ffe40390a1eaaca9baab73";
    };
  };
  release = releases.${stdenv.hostPlatform.system} or (throw "Unsupported Vale platform: ${stdenv.hostPlatform.system}");
in
  stdenv.mkDerivation {
    pname = "vale";
    inherit version;
    src = fetchurl {
      url = "https://github.com/vale-cli/vale/releases/download/v${version}/vale_${version}_${release.platform}.tar.gz";
      inherit (release) sha256;
    };
    sourceRoot = ".";
    dontBuild = true;
    installPhase = ''
      runHook preInstall
      install -Dm755 vale "$out/bin/vale"
      install -Dm644 LICENSE "$out/share/licenses/vale/LICENSE"
      runHook postInstall
    '';
    doInstallCheck = true;
    installCheckPhase = ''
      runHook preInstallCheck
      test "$("$out/bin/vale" --version)" = "vale version ${version}"
      runHook postInstallCheck
    '';
    meta = {
      description = "A syntax-aware linter for prose";
      homepage = "https://vale.sh/";
      license = lib.licenses.mit;
      mainProgram = "vale";
      platforms = builtins.attrNames releases;
    };
  }
