"""Exact counterexamples for the two-state scheduler with equal sparse/dense counts."""
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import json
import random

from lab import ROOT
from switch_model import optimum, charge

EXP = ROOT / "experiments/12"
MODEL = ROOT / "experiments/11/model.json"
COST = json.loads(MODEL.read_text())["model"]
(S_SCAN, S_EVENT), (D_SCAN, D_EVENT) = [map(int, row) for row in COST["service"]]
ENTER, LEAVE = int(COST["move"][0][1]), int(COST["move"][1][0])
if D_EVENT - D_SCAN < ENTER + LEAVE or S_SCAN <= S_EVENT:
    raise ValueError("dense resets and a sparse advantage are required")


def schedule(word, n):
    streak = 0
    for x in word:
        streak = 0 if x else streak+1
        yield int(streak >= n)


def costs(word, n):
    bits = [int(x == "D") for x in word]
    return (int(charge(bits, schedule(bits, n), **COST)), int(optimum(bits, **COST)))


def run_cost(length, n, tail=False):
    fee = ENTER + (0 if tail else LEAVE)
    extra = S_SCAN - S_EVENT
    base = length * S_EVENT
    online = length*extra if length < n else (n-1)*extra + fee
    return base + online, base + min(length*extra, fee)


def pack(runs, tail, count, spread):
    # Each closed sparse run uses at least one D. Padding D's can be placed freely.
    if not runs:
        return "D"*count+"S"*tail
    gaps = [1]*len(runs)
    for i in range(count-len(runs)):
        gaps[i % len(runs) if spread else -1] += 1
    return "".join("S"*x+"D"*y for x, y in zip(runs, gaps))+"S"*tail


def worst_mix(weights, count=256):
    """Integer fractional optimization over compositions, including an optional final open run."""
    scale = sum(weights.values())
    if scale <= 0 or any(not isinstance(w, int) or w < 0 for w in weights.values()):
        raise ValueError("invalid distribution")
    def pair(i, tail):
        online = sum(w*run_cost(i, n, tail)[0] for n,w in weights.items())
        return online, scale*run_cost(i, 1, tail)[1]
    closed = [pair(i, False) for i in range(count+1)]
    tails = [pair(i, True) for i in range(count+1)]
    p = q = 1
    while True:
        weight = [q*a-p*b for a, b in closed]
        dp = [0]*(count+1)
        last = [0]*(count+1)
        for size in range(1, count+1):
            best = weight[size]
            pick = size
            for j in range(1, size):
                score = dp[size-j]+weight[j]
                if score > best:
                    best, pick = score, j
            dp[size], last[size] = best, pick
        score, tail = max((dp[count-i]+q*a-p*b, i) for i, (a,b) in enumerate(tails))
        score += (q-p)*count*D_SCAN*scale
        size = count-tail
        runs = []
        while size:
            runs.append(last[size])
            size -= last[size]
        word = pack(runs, tail, count, True)
        online = sum(w*costs(word, n)[0] for n,w in weights.items())
        offline = scale*costs(word, 1)[1]
        if q*online-p*offline != score or score < 0:
            raise ValueError("bad adversarial witness")
        if score == 0:
            return Fraction(p, q), word, pack(runs, tail, count, False)
        p, q = online, offline


def worst(n, count=256):
    return worst_mix({n: 1}, count)


def payoffs(word):
    if len(word)!=512 or word.count("S")!=256 or word.count("D")!=256:
        raise ValueError("invalid trace")
    chunks = word.split("D")
    runs = [len(s) for s in chunks[:-1] if s]
    tail = len(chunks[-1])
    baseline = 256*D_SCAN
    offline = costs(word, 1)[1]
    return [Fraction(baseline + sum(run_cost(i,n)[0] for i in runs)
                     + run_cost(tail,n,True)[0], offline) for n in range(1,258)]


def certify(mix):
    weights = {int(n): w for n,w in mix["weights"].items()}
    dual = mix["dual"]
    if (not weights or not all(1 <= n <= 257 for n in weights) or sum(weights.values())!=10**9
            or sum(dual.values())!=10**9 or any(not isinstance(w,int) or w<=0 for w in dual.values())):
        raise ValueError("invalid certificate")
    upper, witness, _ = worst_mix(weights)
    trials = [Fraction() for _ in range(257)]
    for word, w in dual.items():
        trials = [x+y*w for x,y in zip(trials,payoffs(word))]
    lower = min(trials)/10**9
    if not 0 <= upper-lower < Fraction(1, 10**6):
        raise ValueError((float(lower),float(upper)))
    return weights, lower, upper, witness


def verify_small():
    for count in range(1, 7):
        words = []
        for sparse in combinations(range(2*count), count):
            words.append("".join("S" if j in sparse else "D" for j in range(2*count)))
        for n in range(1, count+2):
            exact = max(Fraction(*costs(w, n)) for w in words)
            value, a, b = worst(n, count)
            if any(x != exact for x in (value, Fraction(*costs(a, n)), Fraction(*costs(b, n)))):
                raise ValueError((count, n, exact, value))
        weights = {1: 2, 3: 1, 6: 5}
        mixed = max(sum(w*Fraction(*costs(word,n)) for n,w in weights.items())/8 for word in words)
        if mixed != worst_mix(weights, count)[0]:
            raise ValueError("mixed adversary")


def sweep():
    return {n: worst(n) for n in range(1, 258)}


def scenarios(frontier):
    best = min(frontier, key=lambda n: frontier[n][0])
    rng = random.Random(20261218)
    shuffled = list("SD"*256)
    rng.shuffle(shuffled)
    # Same number of sparse runs as the 16-tick periodic control, same 256 dense ticks.
    sizes = [1,1,1,1,2,2,3,4,5,7,9,12,16,24,48,120]
    rng.shuffle(sizes)
    cases = dict(alternate="SD"*256, shuffle="".join(shuffled),
                 periodic=("S"*16+"D"*16)*16,
                 tail=pack(sizes, 0, 256, True),
                 block="S"*256+"D"*256, open="D"*256+"S"*256,
                 attack14=frontier[14][1], packed14=frontier[14][2],
                 attack15=frontier[15][1])
    for name, w in cases.items():
        if len(w)!=512 or w.count("S")!=256 or w.count("D")!=256:
            raise ValueError(name)
    return best, cases


if __name__ == "__main__":
    verify_small()
    frontier = sweep()
    best, cases = scenarios(frontier)
    print("best", best, float(frontier[best][0]))
    for n in (1, 8, 13, 14, 15, 16, 17, best, 257):
        print(n, float(frontier[n][0]), [len(s) for s in frontier[n][1].split("D") if s][:25])
    print(len(set(cases.values())), "unique cases")
