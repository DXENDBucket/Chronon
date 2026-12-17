"""Verify the original host method and report the measured regime."""
import guard108_runs as d
import batch107_report as base
from off92_report import write,cli,check


def report(root,out):
    result=base.tables(root,d)
    total,=result["lifecycle"]
    check(total["ticks"]==12297 and total["made"]==94371840 and total["saves"]==2,"full coverage")
    write(result,out)


if __name__=="__main__":
    cli(report)
