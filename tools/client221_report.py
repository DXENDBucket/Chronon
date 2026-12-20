"""Verify the installed Demo 10 runtime and recorded on-screen requests without starting Minecraft."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
import client_installer as build
from qa_history import report_matches

EXP=build.ROOT/"experiments/221"
COLD="grid=0 recipe=stone charge=12/16 supply=3(4)/0(12)"
EMPTY="line=0 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=0,0,0,0,0,0,0"
FIRST="grid=0 recipe=auto charge=0/16 supply=0(0)/0(0)"
STONE=FIRST.replace("auto","stone")
ZERO="bank=0 slot=7 stone,slate,cap=0,0,0"
FOUR=ZERO.replace("bank=0","bank=4")
OLD=[FIRST,EMPTY,STONE,ZERO,FOUR,STONE]
NEW=[FIRST,EMPTY,"dispatch=0 off",STONE,
     "dispatch=0 split 0 4 7 8 a=0,0,0 b=0,0,0 next=0",
     "grid=0 recipe=stone charge=0/16 supply=3(0)/0(0)",
     COLD,"line=0 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=0,0,2,0,0,0,0",
     "dispatch=0 split 0 4 7 8 a=2,0,8 b=1,0,8 next=4",
     "bank=0 slot=7 stone,slate,cap=2,0,8","bank=4 slot=7 stone,slate,cap=1,0,8",
     "grid=2 recipe=auto charge=0/16 supply=2(0)/2(0)",EMPTY.replace("line=0","line=2"),
     "dispatch=2 off","dispatch=2 collect 0 4 7 stone a=2,0,8 b=1,0,8 next=0",
     ZERO,FOUR,"outlet=2 direct",COLD]


def check(ok,label):
    if not ok: raise ValueError(label)


def files():
    tools=Path(__file__).resolve().parent
    paths=[build.RELEASE,build.RELEASE.parent/"Install Chronon Demo10.cmd",
           build.SRC.parent/"installer10.png",*build.SRC.parent.rglob("*.java"),
           *(tools/name for name in ("client_installer.py","client_smoke.py","test_client_installer.py",
                                      "client221_report.py","live_client.py","power216_runs.py","factory222_runs.py")),
           *EXP.glob("*/smoke.json"),*EXP.glob("*/workshop.png")]
    return {p.relative_to(build.ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def verify():
    expected_files=json.loads((EXP/"sha256.json").read_text(encoding="ascii"))
    check(report_matches(expected_files,files(),"tools/client221_report.py"),"changed source, installer or evidence")
    print(len(expected_files),"SHA-256 checks")
    package=sha256(build.RELEASE.read_bytes()).hexdigest()
    with ZipFile(build.RELEASE) as archive:
        entry=sha256(archive.read("chronon-client.jar")).hexdigest()
    for mode,demo,expected in [("demo10",10,NEW),("legacy",9,OLD),("vanilla","vanilla",[])]:
        root=EXP/mode
        report=json.loads((root/"smoke.json").read_text(encoding="utf8"))
        check(report["installer"]==package and report["entry"]==entry and report["demo"]==demo,"release "+mode)
        check(report["profile"]=="1.21.1-Chronon-Demo10","profile "+mode)
        client=report["client"]
        check(client["libraries"]==55 and client["jar"]=="30c73b1c5da787909b2f73340419fdf13b9def88","game "+mode)
        check(client["loadingFrames"]>=2 and client["replies"]==expected,"client sequence "+mode)
        image=(root/"workshop.png").read_bytes()
        check(sha256(image).hexdigest()==client["framebuffer"] and image.startswith(b"\x89PNG\r\n\x1a\n") and
              image[16:24]==bytes.fromhex("0000050000000320"),"1280x800 screenshot "+mode)
        required={"same GLFW window","loading","join","chat"}
        if demo=="vanilla": required.add("unsupported command tree")
        else: required.update(("cold","grid","stock","recipe","cancel"))
        if demo==10: required.update(("split","collect","supply","direct","3 physical stone bricks"))
        check(required.issubset(report["checked"]),"checks "+mode)
        print(mode,len(expected),"replies",client["loadingFrames"],"loading frames")
    print("installer",package)
    print("client",entry)


if __name__=="__main__":
    verify()
