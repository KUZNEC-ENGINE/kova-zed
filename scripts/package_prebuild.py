#!/usr/bin/env python3
"""Build a portable precompiled Zed extension archive."""
from pathlib import Path
import zipfile,tomllib,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
v=tomllib.loads((ROOT/'extension.toml').read_text(encoding='utf-8-sig'))['version']
required=['extension.toml','extension.wasm','README.md','LICENSE','VERSION']
dirs=['languages','snippets','icon_themes','icons','licenses']
files=[ROOT/n for n in required]
for n in dirs: files.extend(p for p in (ROOT/n).rglob('*') if p.is_file())
files.extend((ROOT/'grammars').glob('*.wasm'))
assert all((ROOT/'grammars'/f'{n}.wasm').is_file() for n in ['kova','kon','toml'])
out=ROOT/'dist';out.mkdir(exist_ok=True)
zip_path=out/f'kova-zed-{v}-prebuilt.zip'
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(files): z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(zip_path) as z: assert z.testzip() is None
sha=hashlib.sha256(zip_path.read_bytes()).hexdigest()
(out/(zip_path.name+'.sha256')).write_text(f'{sha}  {zip_path.name}\n')
print(f'{zip_path.name}: {zip_path.stat().st_size} bytes, SHA256 {sha}')

