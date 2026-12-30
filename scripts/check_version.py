#!/usr/bin/env python3
"""Fail a build when the manifests or documentation disagree on the Kova release."""
from pathlib import Path
import json
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]

def check_version() -> str:
    version = (ROOT / 'VERSION').read_text().strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError(f'Invalid VERSION: {version!r}')
    versions = {
        'extension.toml': tomllib.loads((ROOT / 'extension.toml').read_text())['version'],
        'Cargo.toml': tomllib.loads((ROOT / 'Cargo.toml').read_text())['package']['version'],
        'Cargo.lock': next(p['version'] for p in tomllib.loads((ROOT / 'Cargo.lock').read_text())['package'] if p['name'] == 'kova-zed'),
    }
    for name in ('kova', 'kon'):
        path = f'grammar-src/{name}/tree-sitter.json'
        versions[path] = json.loads((ROOT / path).read_text())['metadata']['version']
    for path, actual in versions.items():
        if actual != version:
            raise ValueError(f'{path} has {actual}, expected {version}; run scripts/sync_version.py')
    readme = (ROOT / 'README.md').read_text()
    for link in (f'https://github.com/kovalang-org/kova/releases/tag/v{version}',
                 f'https://github.com/KUZNEC-ENGINE/kova-zed/releases/download/v{version}/kova-zed-{version}-prebuilt.zip'):
        if link not in readme:
            raise ValueError(f'README is missing {link}')
    return version

if __name__ == '__main__':
    print(f'Version alignment verified: {check_version()}')
