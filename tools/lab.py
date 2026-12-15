"""Chronon dedicated-server lab. No edits to the source installation."""
import argparse, gzip, hashlib, json, os, platform, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".local"
HOST = Path(os.environ.get("CHRONON_HOST", ROOT.parent / "ServerTest")).resolve()
BIN = Path(os.environ.get("JDK21", "C:/Program Files/Java/jdk-21")) / "bin"
LIB = WORK / "libraries"
NF = Path("libraries/net/neoforged/neoforge/21.1.228")
ARGS = NF / ("win_args.txt" if os.name == "nt" else "unix_args.txt")
FLAGS = ["-Xms1G", "-Xmx3G", "-XX:+UseG1GC", "-Dfile.encoding=UTF-8"]
SNAP = WORK / "snapshot"
NATIVE = ROOT / "target/release" / ("chronon_bridge.dll" if os.name=="nt" else
          "libchronon_bridge.dylib" if sys.platform=="darwin" else "libchronon_bridge.so")
MODULES = ("chronon-core-java", "chronon-bridge", "chronon-neoforge")
PROPS = """level-type=minecraft\\:flat
level-seed=1002026
generate-structures=false
server-ip=127.0.0.1
server-port=0
enable-status=false
enable-query=false
enable-rcon=false
white-list=true
view-distance=6
simulation-distance=6
spawn-animals=false
spawn-monsters=false
spawn-npcs=false
difficulty=peaceful
"""
COMMANDS = ["gamerule doMobSpawning false", "gamerule doWeatherCycle false",
            "gamerule doDaylightCycle false", "gamerule randomTickSpeed 0",
            "setworldspawn 32 -60 32", "forceload add 0 0 63 63"]

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def manifest(directory):
    return {p.relative_to(directory).as_posix(): digest(p)
            for p in sorted(directory.rglob("*")) if p.is_file()}

def server(tag, flags=(), setup=False):
    # Only the disposable directory owned by this lab is reset.
    run = WORK / "instance"
    if run.exists():
        if not (run / ".chronon").is_file() or run.resolve().parent != WORK.resolve():
            raise RuntimeError("Foreign instance directory")
        shutil.rmtree(run)
    run.mkdir()
    (run / ".chronon").touch()
    shutil.copyfile(HOST / "eula.txt", run / "eula.txt")
    (run / "server.properties").write_text(PROPS, encoding="ascii")
    if not setup:
        shutil.copytree(SNAP, run / "world")
        shutil.copyfile(WORK / "plan.csv", run / "plan.csv")
        (run / "mods").mkdir()
        shutil.copyfile(WORK / (tag + ".jar"), run / "mods/chronon.jar")
    # The official args file uses relative paths. Keep the class path local.
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(run / "libraries"), str(LIB)],
                       check=True, stdout=subprocess.DEVNULL)
    else:
        (run / "libraries").symlink_to(LIB, target_is_directory=True)
    cmd = [str(BIN / "java"), *FLAGS, *flags, "@"+ARGS.as_posix(), "nogui"]
    log = WORK / (tag + ".log")
    with log.open("w", encoding="utf8") as f, subprocess.Popen(
            cmd, cwd=run, stdin=subprocess.PIPE, stdout=f, stderr=subprocess.STDOUT,
            text=True) as p:
        try:
            if setup:
                for _ in range(240):
                    if p.poll() is not None:
                        raise RuntimeError(log)
                    if "Done (" in log.read_text(encoding="utf8", errors="replace"):
                        break
                    time.sleep(1)
                else:
                    raise TimeoutError(log)
                print(*COMMANDS, sep="\n", file=p.stdin, flush=True)
                time.sleep(12)
                print("save-all flush\nstop", file=p.stdin, flush=True)
            if p.wait(timeout=360):
                raise RuntimeError(log)
        finally:
            if p.poll() is None:
                p.kill()
    if setup:
        if not (run / "world/level.dat").exists() or "16 chunks" not in log.read_text(errors="replace"):
            raise RuntimeError(log)
        shutil.copytree(run / "world", SNAP, ignore=shutil.ignore_patterns("session.lock"))
    return run

def prepare():
    if "eula=true" not in (HOST / "eula.txt").read_text().splitlines():
        raise RuntimeError("Requires a configured server with existing EULA acceptance")
    WORK.mkdir(exist_ok=True)
    if not LIB.exists():
        shutil.copytree(HOST / "libraries", LIB)
    if not SNAP.exists():
        server("prepare", setup=True)

if __name__ == "__main__":
    prepare()
