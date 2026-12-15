"""A two-state cost model. Costs here are additive estimates, not observed schedules."""
from itertools import product
from math import ceil, floor
from statistics import median

POLICIES = ("SCAN", "BITMAP", "EAGER", "HOLD8", "WAIT8", "BALANCE", "MINIMAX")


def threshold(service, move):
    """Single sparse run, start and finish in scan. Ratio on avoidable cost only."""
    delta = service[0][0] - service[0][1]
    cost = move[0][1] + move[1][0]
    if delta <= 0 or cost <= 0:
        return None
    def worst(n):
        return (cost + (n-1)*delta) / min(cost, n*delta)
    r = cost / delta
    n = min({max(1, floor(r)), ceil(r)}, key=lambda j: (worst(j), j))
    return dict(saving=delta, round_trip=cost, profitable=floor(r)+1,
                minimax=n, ratio=worst(n), balance=ceil(r), balance_ratio=worst(ceil(r)))


def calibrate(records):
    train = [r for r in records if r.fork < 3]

    def cost(path, k, switched=False):
        return median(r.ns for r in train if r.path == path and r.k == k and (r.was != r.event) == switched)

    service = [[cost("SCAN", k), cost("BITMAP", k)] for k in (100, 10000)]
    enter = max(0, cost("EAGER", 100, True) - cost("EAGER", 100))
    leave = max(0, cost("EAGER", 10000, True) - cost("EAGER", 10000))
    return dict(service=service, move=[[0, enter], [leave, 0]])


def optimum(word, service, move):
    """Start in scan. Free terminal state. O(T) time and two costs of working space."""
    a, b = 0, float("inf")
    for x in word:
        s, e = service[x]
        a, b = min(a, b + move[1][0]) + s, min(b, a + move[0][1]) + e
    return min(a, b)


def steps(word, policy, service, move):
    event, age, streak, credit = 0, 8, 0, 0
    limit = threshold(service, move) if policy == "MINIMAX" else None
    for dense in word:
        streak = 0 if dense else streak + 1
        target = 1 - dense
        if policy == "SCAN":
            target = 0
        elif policy == "BITMAP":
            target = 1
        elif policy == "HOLD8" and age < 8:
            target = event
        elif policy == "WAIT8":
            target = int(streak >= 8)
        elif policy == "MINIMAX":
            target = int(streak >= limit["minimax"]) if limit else int(not dense and service[0][0] > service[0][1])
        elif policy == "BALANCE":
            credit = 0 if dense else credit + max(0, service[0][0] - service[0][1])
            target = int(not dense and credit >= move[0][1] + move[1][0])
        if target != event:
            age = 0
        event = target
        age += 1
        yield event


def charge(word, states, service, move):
    prev = total = 0
    for x, current in zip(word, states, strict=True):
        total += move[prev][current] + service[x][current]
        prev = current
    return total


def analyze(model, lengths):
    result = threshold(**model)
    if result and model["service"][1][1]-model["service"][1][0] >= result["round_trip"]:
        # A dense tick is expensive enough to force a reset. Cross-check the closed form.
        for n in range(1, 513):
            optimum_excess = min(result["round_trip"], n*result["saving"])
            base = n*model["service"][0][1] + model["service"][1][0]
            if optimum([0]*n+[1], **model) != base + optimum_excess:
                raise ValueError("single-run reduction")
    # Verify DP against every possible schedule for all nonempty words up to length seven.
    for n in range(1, 8):
        schedules = list(product((0, 1), repeat=n))
        for word in schedules:
            brute = min(charge(word, states, **model) for states in schedules)
            if optimum(word, **model) != brute:
                raise ValueError("offline optimum disagrees with enumeration")
    worst = {p: dict(ratio=0) for p in POLICIES}
    for n in range(1, 13):
        for word in product((0, 1), repeat=n):
            best = optimum(word, **model)
            for p in POLICIES:
                total = charge(word, steps(word, p, **model), **model)
                if total < best:
                    raise ValueError("schedule below optimum")
                ratio = total / best
                if ratio > worst[p]["ratio"]:
                    worst[p] = dict(ratio=ratio, word="".join("SD"[x] for x in word), ns=total, opt_ns=best)
    rows = []
    for length in lengths:
        word = [i // length % 2 for i in range(512)]
        best = optimum(word, **model)
        for p in POLICIES:
            states = list(steps(word, p, **model))
            total = charge(word, states, **model)
            rows.append((length, p, total, best, round(total / best, 5), sum(states)))
    return worst, rows
