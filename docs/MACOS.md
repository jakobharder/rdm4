# Local macOS ARM64 build

The fork follows `lukts30/rdm4` master. The old `jakob/plant` patch is not part of
this build: the same upstream `rdm4-bin` handles ordinary models and plants.
Plants use real glTF `COLOR_0` and `COLOR_1` vertex colors. Skin weights are no
longer copied into plant color channels.

On an Apple Silicon Mac with Xcode Command Line Tools and Nix installed:

```sh
python3 tools/build_macos.py
```

The recipe runs the locked release workspace tests and builds
`aarch64-apple-darwin` in the repository's Nix development shell. It checks the
Mach-O architecture and prints its dynamic library dependencies, then creates
`dist/rdm4-macos-arm64.tar.gz` containing the CLI, license, README and build
provenance. It neither publishes a release nor changes the upstream CI workflow.

Upstream's development shell supplies the macOS x86_64 glTF Validator. That test
dependency needs Rosetta on Apple Silicon. The resulting rdm4 executable itself
is native ARM64 and does not require Rosetta.

An explicitly selected native Rust toolchain can run the same recipe outside
Nix when permitted by the project workflow:

```sh
python3 tools/build_macos.py --toolchain host --validator /path/to/validator-directory
```

This requires Rust/Cargo and glTF Validator on PATH (or the validator option).
The recipe always tests before packaging, including CLI conversions in paths
with spaces. Tests cover models, animations,
byte-preserving RDM serialization and upstream's two plant color channels.

Embedded DDS texture conversion via the CLI's `--diffusetexture` option remains
Windows-only in upstream. Mesh/animation conversion without that option is the
scope of this macOS build. The VS Code extension has its own portable texconv
integration for DDS → PNG.

After local validation, the build recipe and macOS test coverage can be proposed
upstream separately from any future macOS CI/release integration.
