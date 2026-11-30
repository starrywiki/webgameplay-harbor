"""Deterministic, hash-checked offline packaging; original files remain untouched."""

from pathlib import Path
import gzip
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "tasks/y8-rubiks-cube-3d/environment"
src = ENV / "vendor/original"
dst = ENV / "game"
expected = json.loads((ROOT / "scripts/original-hashes.json").read_text())
for rel, digest in expected.items():
    assert hashlib.sha256((src / rel).read_bytes()).hexdigest() == digest, (
        "Original asset hash mismatch: " + rel
    )
shutil.copytree(src, dst, dirs_exist_ok=True)
code = gzip.decompress(
    (src / "Build/RubiksWGL_build.asm.code.unityweb").read_bytes()
).decode()
code = code.replace(
    '"use asm";', "var hCreator=0,hController=0,hEvents=[],hSeed=20261130,hEpoch=0; ", 1
)


def inject(name, needle, extra):
    global code
    start = code.index("function " + name + "(")
    pos = code.index(needle, start) + len(needle)
    assert pos < code.index("function ", start + 9), (
        name + " injection escaped its function"
    )
    code = code[:pos] + extra + code[pos:]


inject("Qdf", "e=e|0;", "hCreator=b;")
inject(
    "ydf",
    "e=e|0;",
    'hCreator=b;hController=0;hEvents.push({kind:"menu",epoch:hEpoch});',
)
inject("Qcf", "e=e|0;", "hController=b;")
inject(
    "Gcf",
    "f=f|0;",
    'hEpoch++;hSeed=20261130;hEvents.push({kind:"construct",epoch:hEpoch,size:e});',
)
for name in ["Hdf", "Kdf"]:
    inject(name, "e=e|0;", f'hEvents.push({{kind:"{name}",epoch:hEpoch}});')
for name, axis in [("Rcf", "x"), ("Scf", "y"), ("Tcf", "z")]:
    inject(
        name,
        "g=g|0;",
        f'hEvents.push({{kind:"turn",epoch:hEpoch,axis:"{axis}",layer:d,manual:!!e,mul:f}});',
    )
start = code.index("function cdf(")
end = code.index("function ", start + 9)
part = code[start:end]
part = (
    part.replace("Vdh(0,0,3,0)", "hRand(3)")
    .replace("Vdh(0,0,c[g+28>>2]|0,0)", "hRand(c[g+28>>2]|0)")
    .replace("Vdh(0,0,1,0)", "hRand(1)")
)
code = code[:start] + part + code[end:]
helper = """
function hRand(max){hSeed=(Math.imul(hSeed,1664525)+1013904223)>>>0;return Math.floor((hSeed/4294967296)*max);}
function hSnap(){
 var result={schema:1,epoch:hEpoch,creator:!!hCreator,controller:!!hController,events:hEvents.slice(),seed:20261130,groups:[]};
 if(!hCreator||!hController)return result;
 var statePtr=c[(c[374083]|0)+80>>2]|0;
 result.state=c[statePtr>>2]|0;result.size=c[hController+28>>2]|0;
 result.busy=!!a[hController+52>>0];result.shuffle_remaining=c[hController+32>>2]|0;
 var stack=l,temp=Zq(16),tags=[381671,381672,380940,380941,380938,380939];
 try{for(var k=0;k<tags.length;k++){
  var tag=c[tags[k]]|0,arr=A6g(0,tag,0)|0,points=[];
  for(var i=0;i<(c[arr+12>>2]|0);i++){
   var obj=c[arr+16+(i<<2)>>2]|0;
   qkh(temp,u6g(obj,0)|0,0);points.push([g[temp>>2],g[temp+4>>2],g[temp+8>>2]]);
  }
  result.groups.push({points:points,native:!!Ocf(0,tag,0)});
 }
 result.native_solved=!!Ncf(0,0);
 }finally{l=stack;}
 return result;
}
function hTurn(axis,layer,mul){if(!hController||a[hController+52>>0])throw Error("not ready");return Tah(hController,(axis===0?Rcf:axis===1?Scf:Tcf)(hController,layer,1,mul,0),0);}
"""
pos = code.rindex("return{")
code = code[:pos] + helper + code[pos:]
code = (
    code.replace("return{", "return{__harborSnapshot:hSnap,__harborTurn:hTurn,", 1)
    if code.count("return{") == 1
    else code[: code.rindex("return{")]
    + code[code.rindex("return{") :].replace(
        "return{", "return{__harborSnapshot:hSnap,__harborTurn:hTurn,", 1
    )
)
(dst / "Build/RubiksWGL_build.asm.code.unityweb").write_bytes(code.encode())
framework = gzip.decompress(
    (src / "Build/RubiksWGL_build.asm.framework.unityweb").read_bytes()
).decode()
marker = "(Module.asmGlobalArg,Module.asmLibraryArg,buffer);"
assert framework.count(marker) == 1
framework = framework.replace(
    marker,
    marker
    + "Module.__harborSnapshot=asm.__harborSnapshot;Module.__harborTurn=asm.__harborTurn;",
)
(dst / "Build/RubiksWGL_build.asm.framework.unityweb").write_bytes(framework.encode())

# Keep native menu and viewport; remove fullscreen/footer that can change coordinates.
(
    dst / "index.html"
).write_text("""<!doctype html><meta charset="utf-8"><title>Rubiks Cube 3D — Offline Trial</title>
<style>html,body{margin:0;background:#202936;overflow:hidden}#gameContainer{width:1024px;height:768px}</style>
<script src="Build/UnityLoader.js"></script><div id="gameContainer"></div>
<script>var gameInstance=UnityLoader.instantiate("gameContainer","Build/RubiksWGL_build.json");</script>""")
manifest = {
    "source_page": "https://www.y8.com/games/rubik_s_cube_3d",
    "entry": "https://game317361.konggames.com/gamez/0031/7361/live/index.html?key=y8&value=default",
    "engine": "Unity 2017.4.32f1 / IL2CPP asm.js",
    "files": [],
}
for f in sorted(src.rglob("*")):
    if f.is_file():
        rel = f.relative_to(src).as_posix()
        patched = dst / rel
        manifest["files"].append(
            {
                "path": rel,
                "url": "https://game317361.konggames.com/gamez/0031/7361/live/" + rel,
                "bytes": f.stat().st_size,
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                "offline_sha256": hashlib.sha256(patched.read_bytes()).hexdigest(),
            }
        )
(ENV / "assets-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
print("Prepared", len(manifest["files"]), "assets")
