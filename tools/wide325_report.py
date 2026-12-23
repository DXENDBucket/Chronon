"""Repeat the identity audit after widening observation to FULL tasks with no old ticket."""
from reply325_report import compare,cli
import wide325_runs as d

def report(root,out):compare(root,out,d)

if __name__=="__main__":cli(report)
