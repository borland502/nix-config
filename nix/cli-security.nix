# Keep security fixes local to the package set. Prefer stable again once it
# catches up, and stop applying backports when a fixed release becomes available.
{
  stable,
  unstable,
}: let
  inherit (stable.lib) versionAtLeast;
  sourceFor = name:
    if versionAtLeast stable.${name}.version unstable.${name}.version
    then stable
    else unstable;
  newer = name: (sourceFor name).${name};
  editorPkgs = sourceFor "neovim-unwrapped";
  editor = editorPkgs.neovim-unwrapped;
  mlr = newer "miller";
in {
  _7zz = newer "_7zz";

  # Backport the x/net update from rclone/rclone@ef60470c51, excluding the
  # unrelated NFS checksums that differ on the 1.76.1 release branch.
  rclone = ((newer "rclone").override {inherit (stable) buildGoModule;}).overrideAttrs (old:
    stable.lib.optionalAttrs (old.version == "1.76.1") {
      patches = (old.patches or []) ++ [./rclone-1.76.1-x-net.patch];
      vendorHash = "sha256-2JeBOxj/bYwuNghGmvAniozX0Ci15fpjYLeQG5tKEjQ=";
    });

  # Match the Go 1.27.5 security update in nixpkgs before channel promotion.
  # Changing the compiler used by buildGoModule also refreshes embedded stdlibs.
  go_1_27 =
    if versionAtLeast stable.go_1_27.version "1.27.5"
    then stable.go_1_27
    else
      stable.go_1_27.overrideAttrs {
        version = "1.27.5";
        src = stable.fetchurl {
          url = "https://go.dev/dl/go1.27.5.src.tar.gz";
          hash = "sha256-cri6xmlmaxpycG8HA7q/iTbzFhg6/UzcR5rbKlmzR3k=";
        };
      };

  # Neovim 0.13 renamed its Linux desktop entry. Home Manager needs the
  # wrapper from the same channel to find the file during the build.
  inherit (editorPkgs) wrapNeovimUnstable;

  # neovim/neovim#43274 fixes CVE-2026-155329 on the 0.13 release line.
  neovim-unwrapped =
    if versionAtLeast editor.version "0.13.1"
    then editor
    else
      editor.overrideAttrs (old: {
        patches =
          (old.patches or [])
          ++ [
            (stable.fetchurl {
              url = "https://github.com/neovim/neovim/commit/46ed26ca674e2819b24bb4a565f14c2b9011662b.patch";
              hash = "sha256-IaCbec+teI1JrOIgarAEJ0aMIC5y6KXaQFCYjDdE7CE=";
            })
            (stable.fetchurl {
              url = "https://github.com/neovim/neovim/commit/0f318746d8fbcd37fd5ce6ae651a9954a9719277.patch";
              hash = "sha256-SqA9PFLZP6nj+KbnRM6V8KWZRj6l8U+e92AIO8ikEZ4=";
            })
          ];
      });

  # Keep Miller beyond the prepipe and regtest advisory ranges.
  miller = (mlr.override {inherit (stable) buildGoModule;}).overrideAttrs (_:
    stable.lib.optionalAttrs (stable.lib.versionOlder mlr.version "6.25.0") {
      version = "6.25.0";
      src = stable.fetchFromGitHub {
        owner = "johnkerl";
        repo = "miller";
        tag = "v6.25.0";
        hash = "sha256-3fEg0DfCDK+4juHRzWO1rbWxu6zkwlEhVU4WOOl3dJY=";
      };
      vendorHash = "sha256-gBoiHx1s67loJSqG3DrtaE/b0WDJXmxYTqz5AMR9ndo=";
    });
}
