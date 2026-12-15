"""Check the standalone Meter release in a temporary loopback-only NeoForge server."""
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

from deadlines import BIN, ROOT, WORK, HOST, FLAGS, PROPS, SNAPSHOT, ARGS, LIBRARIES

METER = ROOT / "dist/chronon-meter-neoforge-1.21.1-0.1.0-alpha.1.jar"
LOG = WORK / "meter-smoke.log"


def run():
    if "eula=true" not in (HOST / "eula.txt").read_text().splitlines():
        raise RuntimeError("Requires a server installation with an accepted EULA")
    with zipfile.ZipFile(METER) as release:
        classes = {n for n in release.namelist() if n.endswith(".class")}
        if classes != {"dev/chronon/meter/Meter.class", "dev/chronon/meter/TickWindow.class"}:
            raise ValueError(classes)
    WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        cwd = Path(tmp)
        shutil.copytree(LIBRARIES, cwd / "libraries")
        shutil.copyfile(HOST / "eula.txt", cwd / "eula.txt")
        (cwd / "server.properties").write_text(PROPS, encoding="ascii")
        (cwd / "mods").mkdir()
        shutil.copyfile(METER, cwd / "mods" / METER.name)
        with zipfile.ZipFile(SNAPSHOT) as snapshot:
            snapshot.extractall(cwd / "world")
        with LOG.open("wb") as stream, subprocess.Popen(
            [BIN / "java", *FLAGS, "@" + ARGS.as_posix(), "nogui"], cwd=cwd,
            stdin=subprocess.PIPE, stdout=stream, stderr=subprocess.STDOUT
        ) as process:
            def wait_for(token, count=1):
                end = time.monotonic() + 120
                while time.monotonic() < end and process.poll() is None:
                    if LOG.read_bytes().count(token) >= count:
                        return
                    time.sleep(0.2)
                raise RuntimeError(LOG)

            def command(text):
                process.stdin.write((text + "\n").encode("ascii"))
                process.stdin.flush()

            try:
                wait_for(b"Done (")
                time.sleep(0.4)
                command("chronon")
                wait_for(b"[Chronon] n=")
                time.sleep(6)
                command("chronon")
                wait_for(b"[Chronon] n=100 ", 1)
                wait_for(b"[Chronon] n=", 2)
                command("stop")
                if process.wait(timeout=60):
                    raise RuntimeError(LOG)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    messages = re.findall(r"\[Chronon\] n=\d+ .*", LOG.read_text(encoding="utf8", errors="replace"))
    if len(messages) != 2 or not messages[-1].startswith("[Chronon] n=100 "):
        raise RuntimeError(LOG)
    print(*messages, sep="\n")


if __name__ == "__main__":
    run()
