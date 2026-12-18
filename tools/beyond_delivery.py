"""Reproduce eight reports and the 18-process timing explorer without running Minecraft."""
import argparse
from pathlib import Path
import tempfile
from beyond_objects import verify
import delivery_chart

REPORTS=("series149","series150","lease151","stream152","last153","stream154","deep155","capacity156")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,149,{})
    if delivery_chart.render()!=(delivery_chart.ROOT/"docs/delivery.html").read_bytes():
        raise ValueError("different timing explorer")
    print("docs/delivery.html matched")
