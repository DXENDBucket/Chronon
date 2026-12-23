"""Recompute three ordinary pairs with priority and reply observers off."""
from reply325_report import compare,cli
import move326_runs as d

def report(root,out):compare(root,out,d)

if __name__=="__main__":cli(report)
