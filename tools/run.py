from lab import *

def build():
    jars = sorted(LIB.rglob("*.jar"))
    cp = [WORK / NF / "neoforge-21.1.228-server.jar"]
    cp.extend(p for p in jars if not p.name.endswith(("-unpacked.jar", "-slim.jar")))
    classes = WORK / "classes"
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir()
    args = ["-proc:none", "-encoding", "UTF-8", "--release", "21", "-d", classes, "-classpath",
            os.pathsep.join(p.as_posix() for p in cp),
            *(p for module in MODULES for p in sorted((ROOT/module/"src/main/java").rglob("*.java")))]
    (WORK / "javac.args").write_text("\n".join('"' + str(a).replace("\\","/") + '"' for a in args),encoding="utf8")
    subprocess.run([BIN/"javac", "@"+str(WORK/"javac.args")], check=True)
    meta = classes / "META-INF"
    meta.mkdir()
    (meta/"neoforge.mods.toml").write_text("""modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="chronon"
version="0.1.0"
displayName="Chronon Lab"
[[mixins]]
config="chronon.mixins.json"
""")
    for tag in ("base","observe"):
        mixins = ["Tick"] + (["Movement","Section","Query"] if tag=="observe" else [])
        (classes/"chronon.mixins.json").write_text(json.dumps({
            "required":True, "minVersion":"0.8", "package":"chronon.mixin",
            "compatibilityLevel":"JAVA_21", "mixins":mixins, "injectors":{"defaultRequire":1}}))
        subprocess.run([BIN/"jar","--create","--file",WORK/(tag+".jar"),"-C",classes,"."],check=True)

def launch(tag, plan, out, sprint=True):
    if tag not in ("base","observe","index","java","rust"):
        raise ValueError(tag)
    (WORK/"plan.csv").write_text(plan)
    flags = ["-Dchronon.lab=true", "-Dchronon.sprint="+str(sprint).lower(),
             "-Dchronon.enabled="+str(tag in ("index","java","rust")).lower()]
    if tag in ("java","rust"):
        flags.append("-Dchronon.batch="+tag.upper())
    if tag=="rust":
        flags.append("-Dchronon.native="+str(NATIVE.resolve(strict=True)))
    kind = "observe" if tag=="observe" else "base"
    print(time.ctime(), tag, out, flush=True)
    run = server(kind, flags)
    raw = (run/"ticks.csv").read_bytes()
    out.write_bytes(gzip.compress(raw,mtime=0))

if __name__=="__main__":
    prepare()
    build()
    for tag in sys.argv[1:] or ["base","observe"]:
        launch(tag, "smoke,384,1024,0,10,80,30\ncrowd,384,1024,1,750,80,30\n", WORK/(tag+".csv.gz"))
