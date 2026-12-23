"""Compare the three stock vs array pairs with fine-grained observation disabled."""
from lease322_report import compare,cli
import fifo323_runs as d

def report(root,out):compare(root,out,d)

if __name__=="__main__":cli(report)
