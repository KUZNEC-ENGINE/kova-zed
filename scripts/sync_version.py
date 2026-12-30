from pathlib import Path
import re,sys,json,tomllib
root=Path(__file__).resolve().parents[1]
version=sys.argv[1].removeprefix('v')
assert re.fullmatch(r'\d+\.\d+\.\d+',version),'Pass a stable Kova release version'
old=tomllib.loads((root/"extension.toml").read_text(encoding="utf-8-sig"))["version"]
p=root/"README.md"
s=p.read_text()
s=s.replace(f"Version {old} targets the [official Kova v{old} release](https://github.com/kovalang-org/kova/releases/tag/v{old})",f"Version {version} targets the [official Kova v{version} release](https://github.com/kovalang-org/kova/releases/tag/v{version})")
s=s.replace(f"/releases/download/v{old}/kova-zed-{old}-prebuilt.zip",f"/releases/download/v{version}/kova-zed-{version}-prebuilt.zip")
p.write_text(s)
for name in ['extension.toml','Cargo.toml']:
    p=root/name;s=p.read_text(encoding='utf-8-sig');s=re.sub(r'(?m)^version = "[^"]+"',f'version = "{version}"',s,count=1);p.write_text(s)
p=root/'Cargo.lock';s=p.read_text();s=re.sub(r'(name = "kova-zed"\nversion = ")[^"]+(")',rf'\g<1>{version}\2',s);p.write_text(s)
for n in ('kova','kon'):
    p=root/'grammar-src'/n/'tree-sitter.json';d=json.loads(p.read_text());d['metadata']['version']=version;p.write_text(json.dumps(d,indent=2)+'\n')
(root/'VERSION').write_text(version+'\n')
print(f'Version aligned to Kova {version}; run native and extension tests before tagging v{version}.')


