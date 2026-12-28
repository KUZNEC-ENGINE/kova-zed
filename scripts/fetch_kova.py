from pathlib import Path
import hashlib,sys,urllib.request,tarfile,zipfile,tomllib,os
root=Path(__file__).resolve().parents[1]
v=tomllib.loads((root/'extension.toml').read_text(encoding='utf-8-sig'))['version']
osname,arch=sys.argv[1:3]
ext='.zip' if osname=='windows' else '.tar.gz'
asset=f'kova-{osname}-{arch}{ext}'
base=f'https://github.com/kovalang-org/kova/releases/download/v{v}/'
d=root/'.toolchain';d.mkdir(exist_ok=True)
def get(name):
    with urllib.request.urlopen(base+name,timeout=120) as resp:return resp.read()
sums=dict((b.lstrip('*'),a.lower()) for a,b in (line.split(maxsplit=1) for line in get('SHA256SUMS').decode().splitlines() if line.strip()))
data=get(asset)
assert hashlib.sha256(data).hexdigest()==sums[asset],'SHA256 mismatch'
archive=d/asset;archive.write_bytes(data)
out=d/'compiler';out.mkdir(exist_ok=True)
if ext=='.zip':
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            assert (out/i.filename).resolve().is_relative_to(out.resolve())
        z.extractall(out)
else:
    with tarfile.open(archive) as z:z.extractall(out,filter='data')
exe=next(out.rglob('kova.exe' if osname=='windows' else 'kova'))
if osname!='windows':exe.chmod(exe.stat().st_mode|0o111)
(d/'compiler-path.txt').write_text(str(exe.resolve()))
print(exe)

