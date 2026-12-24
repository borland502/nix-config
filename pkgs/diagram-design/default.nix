{
  lib,
  stdenvNoCC,
  fetchFromGitHub,
  makeWrapper,
  python3,
}: let
  revision = "aadb0331b392a43329d6bae45f5976e22a519a24";
  python = python3.withPackages (ps: [ps.playwright]);
in
  stdenvNoCC.mkDerivation {
    pname = "diagram-design";
    version = "0-unstable-${builtins.substring 0 8 revision}";
    src = fetchFromGitHub {
      owner = "cathrynlavery";
      repo = "diagram-design";
      rev = revision;
      hash = "sha256-rWbYda9aQUssgVOplubY/MIyKg6yhypVV5dS2iOspgA=";
    };
    nativeBuildInputs = [makeWrapper];
    dontBuild = true;
    dontConfigure = true;

    installPhase = ''
      runHook preInstall
      library="$out/share/diagram-design"
      mkdir -p "$library/scripts" "$out/bin"
      cp LICENSE "$library/"
      cp -R skills/diagram-design/assets "$library/"
      mkdir -p "$library/references"
      cp -R skills/diagram-design/references/{type-*,import-*,primitive*,presets,animation.md,drawing-checklist.md,layout-budget.md,output-spec.md,profiles.md,semantic-patterns.md,style-guide.md,visual-type-guide.md} "$library/references/"
      cp skills/diagram-design/scripts/{*_extract,export_png,export_svg,self_check,verify_geometry,verify_problem_investigation}.py "$library/scripts/"
      cp ${./diagram_design.py} "$library/diagram_design.py"
      cp ${../../chezmoi/dot_config/colors/monokai.toml} "$library/monokai.toml"
      echo ${revision} > "$library/revision"

      # PNG uses a local browser. PDF conversion belongs to the installed htmlpdf.
      substituteInPlace "$library/scripts/export_png.py" \
        --replace-fail "import pathlib" $'import os\nimport pathlib' \
        --replace-fail 'chromium.launch()' 'chromium.launch(executable_path=os.environ["DIAGRAM_BROWSER"])' \
        --replace-fail 'browser.new_page(' 'browser.new_page(offline=True, service_workers="block", '

      makeWrapper ${python}/bin/python3 "$out/bin/diagram-design" \
        --set PYTHONNOUSERSITE 1 --unset PYTHONPATH \
        --add-flags "-P $library/diagram_design.py"
      runHook postInstall
    '';

    doInstallCheck = true;
    installCheckPhase = ''
      runHook preInstallCheck
      ${python}/bin/python3 ${./test_cli.py} "$out/bin/diagram-design" "$PWD/scripts/fixtures"
      runHook postInstallCheck
    '';

    meta = {
      description = "Local diagram examples, structured imports, validation and export";
      homepage = "https://github.com/cathrynlavery/diagram-design";
      license = lib.licenses.mit;
      mainProgram = "diagram-design";
      platforms = lib.platforms.unix;
    };
  }
