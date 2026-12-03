# PyMuPDF 2.2 from upstream's self-contained wheels, private to htmlpdf.
# nixpkgs builds PyMuPDF 1.27.2.3 against its MuPDF 1.27.2; PyMuPDF 2.2 needs
# MuPDF 1.28.6, so the wheels (which bundle it) are used until nixpkgs catches up.
# Hashes are PyPI's published sha256 digests for each wheel file.
{
  lib,
  stdenv,
  buildPythonPackage,
  python,
  fetchPypi,
  autoPatchelfHook,
}: let
  version = "2.2";
  wheels = {
    aarch64-darwin = {
      platform = "macosx_11_0_arm64";
      sha256 = "bc54f498f0b0cb0f8c082c0171705369bcc0b4d9856810704cfdc1e31b7c9013";
    };
    aarch64-linux = {
      platform = "manylinux_2_28_aarch64";
      sha256 = "c682ff3c7a3ee82364409590f970e66a208774564c6bec642c699797351824b7";
    };
    x86_64-linux = {
      platform = "manylinux_2_28_x86_64";
      sha256 = "62f4e616192d86419f94ce59c9de498e5f735c682908488c1305f4acec8b0dc0";
    };
  };
  wheel = wheels.${stdenv.hostPlatform.system} or (throw "pymupdf ${version}: no upstream wheel for ${stdenv.hostPlatform.system}");
in
  buildPythonPackage {
    pname = "pymupdf";
    inherit version;
    format = "wheel";
    src = fetchPypi {
      pname = "pymupdf";
      inherit version;
      format = "wheel";
      dist = "cp311";
      python = "cp311";
      abi = "abi3";
      inherit (wheel) platform sha256;
    };
    nativeBuildInputs = lib.optionals stdenv.hostPlatform.isLinux [autoPatchelfHook];
    buildInputs = lib.optionals stdenv.hostPlatform.isLinux [stdenv.cc.cc.lib];
    # htmlpdf uses the native PDF and AcroForm APIs. The wheel also declares
    # dependencies for its separate ML layout and Markdown extraction modules.
    pythonRemoveDeps = [
      "networkx"
      "numpy"
      "onnxruntime"
      "psutil"
      "pymupdf-layout"
      "pymupdf_layout"
      "pymupdf4llm"
      "pyyaml"
      "tabulate"
    ];
    # Match the removed dependencies to the installed modules. Core imports
    # layout and Markdown extraction lazily and supports their absence.
    postInstall = ''
      rm -r "$out/${python.sitePackages}/pymupdf/layout" "$out/${python.sitePackages}/pymupdf4llm"
    '';
    pythonImportsCheck = ["pymupdf"];
    meta = {
      description = "Python bindings for MuPDF (upstream wheel)";
      homepage = "https://pymupdf.readthedocs.io";
      license = lib.licenses.agpl3Only;
      platforms = builtins.attrNames wheels;
      sourceProvenance = [lib.sourceTypes.binaryNativeCode];
    };
  }
