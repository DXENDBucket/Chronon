"""Embed only the numeric results. This view never reads the network or local files at runtime."""
import json
import math
from pathlib import Path


def render(stages,windows,layers):
    series=dict(summary=[],windows=[],layers=[])
    for arm in range(2):
        stage=stages[arm]
        layer=[r for r in layers if r["hint"]==arm]
        rolls=windows[arm]
        if (stage["ticks"]!=12160 or [w["step"] for w in rolls]!=list(range(121,12281,40))
            or [r["full"] for r in layer]!=list(range(24))
            or sum(w["over50"] for w in rolls)!=stage["over50"]
            or sum(w["made"] for w in rolls)!=stage["made"]):
            raise ValueError("incomplete plot")
        def row(record,keys):
            values=[record[k] for k in keys]
            if not all(type(x) in (float,int) and math.isfinite(x) for x in values):
                raise ValueError("non-numeric field")
            return values
        series["summary"].append(row(stage,("mean_us","delivery_mean_us","p99_us","over50","items_sec")))
        series["layers"].append([row(r,("delivery_us","blocks_median_us","encoding_ms","over",
                                       "unmarked","skipped")) for r in layer])
        series["windows"].append([row(r,("mean_us","max_us","over50","saves")) for r in rolls])
    template=Path(__file__).with_name("depth122_template.html").read_text(encoding="utf8")
    return template.replace("__DATA__",json.dumps(series,separators=(",",":"),allow_nan=False))
