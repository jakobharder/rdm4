#!/usr/bin/env python3
"""Build, test and package the native macOS ARM64 CLI without publishing it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = 'aarch64-apple-darwin'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolchain', choices=['nix', 'host'], default='nix',
                        help='Use the repository Nix shell, or an explicitly selected native Rust installation')
    parser.add_argument('--validator', type=Path, help='Directory containing gltf_validator (needed for host tests)')
    parser.add_argument('--out', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        parser.error('Run on an Apple Silicon Mac; this recipe does not cross-compile')
    prefix = ['nix', 'develop', '--command'] if args.toolchain == 'nix' else []
    if shutil.which('nix' if prefix else 'cargo') is None:
        parser.error('Install Nix, or explicitly select --toolchain host with native Rust on PATH')
    env = os.environ.copy()
    if args.validator:
        env['PATH'] = str(args.validator.resolve()) + os.pathsep + env['PATH']
    if not prefix and shutil.which('gltf_validator', path=env['PATH']) is None:
        parser.error('Host tests require gltf_validator on PATH or --validator <directory>')

    def run(command, capture=False):
        return subprocess.run(prefix + command, cwd=ROOT, env=env, check=True,
                              text=True, stdout=subprocess.PIPE if capture else None).stdout

    toolchain = run(['rustc', '--version'], capture=True).strip()
    # Cargo's explicit target keeps the native artifact separate from other builds.
    run(['cargo', 'test', '--release', '--workspace', '--locked', '--target', TARGET])
    run(['cargo', 'build', '--release', '--locked', '--target', TARGET, '--bin', 'rdm4-bin'])
    target_dir = Path(env.get('CARGO_TARGET_DIR', ROOT / 'target'))
    if not target_dir.is_absolute():
        target_dir = ROOT / target_dir
    binary = target_dir / TARGET / 'release/rdm4-bin'
    magic, cpu = struct.unpack('<II', binary.read_bytes()[:8])
    if (magic, cpu) != (0xfeedfacf, 0x100000c):
        raise RuntimeError('Expected a native ARM64 Mach-O executable')
    subprocess.run([str(binary), '--version'], check=True)
    subprocess.run(['otool', '-L', str(binary)], check=True)
    with tempfile.TemporaryDirectory(prefix='rdm4 macos ') as temporary:
        folder = Path(temporary)
        glb = folder / 'fishery.glb'
        mesh = folder / 'fishery.rdm'
        plant = folder / 'plant.rdm'
        for command, result in [
            (['-i', str(ROOT / 'rdm4lib/rdm/fishery_others_lod2.rdm'), '-o', str(glb)], glb),
            (['-i', str(glb), '-g', 'P4h_N4b_G4b_B4b_T2h', '-o', str(mesh)], mesh),
            (['-i', str(ROOT / 'rdm4lib/rdm/gltf/plant_colors.gltf'),
              '-g', 'P4h_N4b_G4b_B4b_T2h_C4b_C4b', '-o', str(plant)], plant),
        ]:
            subprocess.run([str(binary), *command], cwd=ROOT, check=True)
            if not result.is_file() or result.stat().st_size == 0:
                raise RuntimeError(f'CLI smoke test did not produce {result}')
    output = args.out.resolve()
    package = output / 'rdm4-macos-arm64'
    package.mkdir(parents=True, exist_ok=True)
    for source in [binary, ROOT / 'LICENSE', ROOT / 'README.md']:
        shutil.copy2(source, package / source.name)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    changes = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
    (package / 'build.json').write_text(json.dumps({
        'target': TARGET, 'revision': revision, 'working_tree_changes': changes.splitlines(),
        'toolchain': toolchain, 'recipe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'binary_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
    }, indent=2) + '\n')
    archive = output / 'rdm4-macos-arm64.tar.gz'
    with tarfile.open(archive, 'w:gz') as release:
        for name in ['rdm4-bin', 'LICENSE', 'README.md', 'build.json']:
            release.add(package / name, arcname='rdm4-macos-arm64/' + name)
    print(f'Native package: {archive}')


if __name__ == '__main__':
    main()
