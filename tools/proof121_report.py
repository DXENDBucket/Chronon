"""Check both deployed builds against independent earlier manifests, never add separate stage gains."""
import json
import proof121_runs as d
from off92_report import read,analyze,write,cli,check


def report(root,out):
    m,data=read(root,d)
    for arm,driver in (("P",d.old),("C",d.current)):
        prior=json.loads((driver.EXP/"runs/manifest.json").read_text())
        check(prior["jars"][arm]==m["jars"][arm],"reference")
    write(analyze(m,data),out)


if __name__=="__main__":
    cli(report)
