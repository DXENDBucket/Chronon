from statistics import mean

from scale59_report import prev, old, check, interval, BUDGET, debt


N = 61_440
FORMAL_LO, FORMAL_HI = 121, 481
FORMAL_TICKS = FORMAL_HI - FORMAL_LO
WINDOWS = (
    (0, 9),
    (9, FORMAL_LO),
    *((lo, lo + 40) for lo in range(FORMAL_LO, FORMAL_HI, 40)),
    (FORMAL_HI, 521),
)


def _status(slow):
    if any(all(slow[i:i + 3]) for i in range(len(slow) - 2)):
        return "sustained"
    return "mixed" if any(slow) else "within"


def _stage(job, rows, gauges):
    check(len(rows) == 521 and len(gauges) == 12, "stage coverage")
    # balance[i] is the incoming debt at step i, before charging that row.
    balance = [0]
    for step, row in enumerate(rows):
        check(row["step"] == step and row["size"] == N, "row alignment")
        made = N if step >= 16 and step % 8 == 0 else 0
        check(row["made"] == made, "delivery cadence")
        balance.append(debt((row,), balance[-1])[0])

    windows, totals = [], []
    for no, (lo, hi) in enumerate(WINDOWS):
        part = rows[lo:hi]
        t = gauges[no]
        interval(part, t)
        if FORMAL_LO <= lo < FORMAL_HI:
            totals.append(sum(row["wall_ns"] for row in part))
        windows.append(dict(
            job=job, n=N, window=no, first_tick=part[0]["tick"],
            **prev.stats(part), debt_start_us=old.micro(balance[lo]),
            debt_peak_us=old.micro(max(balance[lo:hi + 1])),
            debt_end_us=old.micro(balance[hi]),
            end_pending=part[-1]["pending"], end_q=part[-1]["qout"], **t,
        ))

    samples = rows[FORMAL_LO:FORMAL_HI]
    info = prev.stats(samples)
    last = samples[-1]
    check(info["made"] == 45 * N and last["pending"] == 5 * N and rows[-1]["pending"] == 0, "formal delivery")
    formal = gauges[2:11]
    elapsed = sum(t["ns"] for t in formal)
    whole = last["begin_ns"] + last["wall_ns"] - samples[0]["begin_ns"]
    check(whole > 0, "formal span")
    slow = [total > 40 * BUDGET for total in totals]
    end = balance[FORMAL_HI]
    stage = dict(
        job=job, n=N, status=_status(slow), slow_windows=sum(slow),
        **info, debt_start_us=old.micro(balance[FORMAL_LO]),
        debt_peak_us=old.micro(max(balance[FORMAL_LO:FORMAL_HI + 1])),
        debt_end_us=old.micro(end), balance_pass=not any(slow) and end <= balance[FORMAL_LO],
        end_q=last["qout"], end_pending=last["pending"],
        process_cores=round(sum(t["cpu_ns"] for t in formal) / elapsed, 3),
        min_free_MiB=round(min(t["free_B"] for t in formal) / 2**20, 2),
        collections=sum(t["gc_count"] for t in formal),
        gc_ms=sum(t["gc_ms"] for t in formal),
        active_us=old.micro(sum(totals) / FORMAL_TICKS),
        span_us=old.micro(whole / FORMAL_TICKS),
        observed_items_sec=round(info["made"] * 1e9 / whole, 1),
    )
    return stage, windows, samples, balance


def analyze(data):
    stages, windows, audit, events, recovery = [], [], [], [], []
    pooled = {}
    for job, (rows, gauges) in data.items():
        stage, raw, samples, balance = _stage(job, rows, gauges)
        audit.append(dict(job=job, **prev.chronological(rows)))
        stages.append(stage)
        windows.extend(raw)
        group, part = pooled.setdefault(job[-1], ([], []))
        group.append(stage)
        part.extend(samples)

        for label, delivery in (("finish", True), ("progress", False)):
            subset = [row for row in samples if bool(row["made"]) == delivery]
            events.append(dict(job=job, n=N, kind=label, **prev.stats(subset)))

        for row in samples:
            if not row["made"]:
                continue
            step = row["step"]
            # Post-delivery balance and seven following ticks (including actual tail rows).
            clear_step = next((s for s in range(step, step + 8)
                               if balance[s + 1] == 0), None)
            cycle = rows[step:step + 8]
            check(len(cycle) == 8 and sum(t["made"] for t in cycle) == N, "cycle coverage")
            cost = sum(t["wall_ns"] for t in cycle)
            recovery.append(dict(job=job, n=N, step=step, tick=row["tick"],
                                 cycle_us=old.micro(cost), over_budget=int(cost > BUDGET * 8),
                                 span_us=old.micro(rows[step + 8]["begin_ns"] - row["begin_ns"]),
                                 recovered=clear_step is not None,
                                 clear_step=clear_step, debt_us=old.micro(balance[step+1]),
                                 next_us=old.micro(balance[step+8])))

    summary = []
    for arm, (group, rows) in pooled.items():
        counts = {status: sum(t["status"] == status for t in group)
                  for status in ("within", "mixed", "sustained")}
        summary.append(dict(
            arm=arm, n=N, processes=len(group), **counts, **prev.stats(rows),
            slow_windows=sum(t["slow_windows"] for t in group),
            balance_pass=sum(t["balance_pass"] for t in group),
            min_mean_us=min(t["mean_us"] for t in group),
            max_mean_us=max(t["mean_us"] for t in group),
            mean_span_us=round(mean(t["span_us"] for t in group), 3),
            mean_end_debt_us=round(mean(t["debt_end_us"] for t in group), 3),
            mean_gc_ms=round(mean(t["gc_ms"] for t in group), 2),
        ))
    return dict(summary=summary, stages=stages, windows=windows, audit=audit,
                events=events, recovery=recovery)
