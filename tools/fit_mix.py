"""Optional numerical search. Rechecking the certificate only uses the standard library."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from adversary import certify, payoffs, worst_mix


def quantize(keys, values):
    ticks = np.rint(np.maximum(values, 0)*10**9).astype("int64")
    ticks[ticks.argmax()] += 10**9-int(ticks.sum())
    return {str(k): int(x) for k, x in zip(keys, ticks, strict=True) if x > 0}


def fit():
    rows = {}
    word = "SD"*256
    for iteration in range(512):
        if word in rows:
            raise ValueError("repeated witness before convergence")
        rows[word] = [float(x) for x in payoffs(word)]+[-1.]
        # Probabilities over thresholds 1..257 and an upper bound on all admitted rows.
        solution = linprog([0.]*257+[1.], A_ub=list(rows.values()), b_ub=[0.]*len(rows),
                           A_eq=[[1.]*257+[0.]], b_eq=[1.], method="highs",
                           options=dict(primal_feasibility_tolerance=1e-9, dual_feasibility_tolerance=1e-9))
        if not solution.success:
            raise ValueError(solution.message)
        weights = quantize(range(1,258), solution.x[:-1])
        upper, word, _ = worst_mix({int(k):w for k,w in weights.items()})
        if float(upper) - solution.fun < 1e-7:
            mix = dict(weights=weights, dual=quantize(rows, -solution.ineqlin.marginals))
            _, lo, hi, _ = certify(mix)
            print(iteration+1, "constraints", float(lo), float(hi), weights)
            return mix
    raise ValueError("iteration limit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", newline="\n") as out:
        out.write(json.dumps(fit(), indent=2)+"\n")
