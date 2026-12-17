"""Verify the original host method and report the measured regime."""
import stress111_runs as d
import batch107_report as base
from off92_report import write,cli,check


def report(root,out):
    result=base.tables(root,d)
    check(len(result["summary"])==9 and all(t["made"]==45*t["n"] for t in result["summary"]),"sizes")
    write(result,out)


if __name__=="__main__":
    cli(report)
