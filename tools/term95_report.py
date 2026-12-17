"""Both arms use the certified machine and inventory code. Only dispatch changes."""
import json
import term95_runs as d
import off92_report as ref
from off92_report import check,write,cli


def compare(root,driver,prior,enabled="PC"):
    meta,data=ref.read(root,driver)
    earlier=json.loads((prior/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]==earlier["jars"]["C"]!=meta["jars"]["C"],"control")
    return ref.analyze(meta,data,enabled=enabled)


def report(root,out):
    write(compare(root,d,d.old.EXP),out)


if __name__=="__main__":
    cli(report)
