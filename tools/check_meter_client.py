"""Recompile Meter against a local 1.21.1 NeoForge launcher profile, without starting it."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

from meter_smoke import BIN, METER, ROOT


def check(profile, libraries):
    config = json.loads(profile.read_text(encoding="utf-8-sig"))
    args = config["arguments"]["game"]

    def version(flag):
        return args[args.index(flag) + 1]

    mc = version("--fml.mcVersion")
    nf = version("--fml.neoForgeVersion")
    mapped = mc + "-" + version("--fml.neoFormVersion")
    if mc != "1.21.1":
        raise ValueError(mc)
    forge = libraries / "net/neoforged/neoforge" / nf
    jars = [forge / f"neoforge-{nf}-{kind}.jar" for kind in ("client", "universal")]
    jars.append(libraries / "net/minecraft/client" / mapped / f"client-{mapped}-srg.jar")
    for lib in config["libraries"]:
        rel = lib.get("downloads", {}).get("artifact", {}).get("path")
        if rel and (libraries / rel).is_file():
            jars.append(libraries / rel)
    for p in jars:
        if not p.resolve().is_relative_to(libraries.resolve()) or not p.is_file():
            raise ValueError(p)
    src = ROOT / "chronon-meter/src/main/java"
    files = sorted(src.rglob("*.java"))
    with tempfile.TemporaryDirectory() as tmp:
        classes = Path(tmp)
        options = ["-proc:none", "-g", "--release", "21", "-encoding", "UTF-8", "-d", classes,
                   "-classpath", os.pathsep.join(p.as_posix() for p in jars), *files]
        argfile = classes / "client.args"
        argfile.write_text("\n".join('"' + str(o).replace("\\", "/") + '"' for o in options), encoding="utf8")
        subprocess.run([BIN / "javac", "@" + str(argfile)], check=True)
        with zipfile.ZipFile(METER) as release:
            actual = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob("*.class")}
            expected = {n: release.read(n) for n in release.namelist() if n.endswith(".class")}
            if not actual or actual != expected:
                raise ValueError("Class files differ. Check JDK build, classpath and Meter version.")
    print(f"Minecraft {mc}, NeoForge {nf}, {len(actual)} identical classes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="launcher version JSON")
    parser.add_argument("--libraries", type=Path, help="default is .minecraft/libraries")
    options = parser.parse_args()
    check(options.profile, options.libraries or options.profile.resolve().parents[2] / "libraries")
