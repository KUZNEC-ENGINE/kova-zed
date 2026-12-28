from pathlib import Path
import subprocess,sys,shutil,tomllib
root=Path(__file__).resolve().parents[1]
osname,arch=sys.argv[1:3]
exe=Path((root/'.toolchain/compiler-path.txt').read_text())
ref=root/'server/kon-reference'
ver=tomllib.loads((root/'extension.toml').read_text(encoding='utf-8-sig'))['version']
assert subprocess.check_output([exe,'--version'],stderr=subprocess.STDOUT,text=True).startswith('kova '+ver)
for args in (['test','--release'],['build','--release']):
    subprocess.run([exe,*args],cwd=ref,check=True)
suffix='.exe' if osname=='windows' else ''
parser=ref/'kova-out/release'/('kon'+suffix)
subprocess.run([sys.executable,root/'tests/lsp_smoke.py',exe,parser],check=True)
dist=root/'dist';dist.mkdir(exist_ok=True)
shutil.copy2(parser,dist/f'kon-{osname}-{arch}{suffix}')

