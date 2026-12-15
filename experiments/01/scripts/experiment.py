import run
from lab import *

def environment():
    data = dict(java=subprocess.check_output([BIN/"java","-version"],stderr=subprocess.STDOUT).decode(errors="replace"),
                python=sys.version, os=platform.platform(), flags=FLAGS, args=ARGS.as_posix(),
                server_properties=PROPS, commands=COMMANDS,
                libraries=manifest(LIB), snapshot=manifest(SNAP), src=manifest(ROOT/"src"),
                scripts={p.name:digest(p) for p in (ROOT/"scripts").glob("*.py")},
                jars={p.name:digest(p) for p in WORK.glob("*.jar")})
    if os.name == "nt":
        data["machine"]=json.loads(subprocess.check_output(["powershell","-NoProfile","-Command",
            "@{cpu=Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors;"
            "ram=Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity,ConfiguredClockSpeed;"
            "build=(Get-CimInstance Win32_OperatingSystem).Version} | ConvertTo-Json"]))
    return data

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("plan",type=Path)
    cli.add_argument("dest",type=Path)
    cli.add_argument("--paced",action="store_true")
    cli.add_argument("--orders",default="base,observe,index index,observe,base observe,base,index")
    a = cli.parse_args()
    prepare()
    run.build()
    plan = a.plan.read_text()
    a.dest.mkdir(parents=True,exist_ok=False)
    (a.dest/"plan.csv").write_text(plan)
    meta = environment()
    meta.update(orders=a.orders,sprint=not a.paced)
    (a.dest/"environment.json").write_text(json.dumps(meta,indent=2))
    for rep,order in enumerate(a.orders.split(),1):
        for tag in order.split(","):
            run.launch(tag, plan, a.dest/f"{rep}-{tag}.csv.gz", not a.paced)
