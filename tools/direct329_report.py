"""Recompute three ordinary pairs with queue and clock observers off."""
from service328_report import compare,cli
import direct329_runs as d

def report(root,out):compare(root,out,d)

if __name__=="__main__":cli(report)
