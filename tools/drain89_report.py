import drain89_runs as d
from chain84_report import cli,paired,write


def report(root,out):
    with d.bind():
        write(paired(root,d.f,d,89),out)


if __name__=="__main__":
    cli(report)
