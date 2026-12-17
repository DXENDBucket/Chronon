"""Compare timed trials without extra timers. Verify the exact reference jar."""
import record104_runs as d
from term95_report import compare,write,cli


def report(root,out):
    write(compare(root,d,d.prev.EXP),out)


if __name__=="__main__":
    cli(report)
