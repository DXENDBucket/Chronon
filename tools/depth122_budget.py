"""Conditional budgets with other wall time held constant. Kept separate from observations."""
from fractions import Fraction
from math import inf


def encoding_frontier(rows,limit=50_000_000):
    """Hold the rest of each tick fixed, including work outside observed encoding calls."""
    needed=[]
    times=[]
    for r in rows:
        wall,encoded=r["wall_ns"],r["encode_ns"]
        if not 0<=encoded<=wall:
            raise ValueError("encoding interval")
        rest=wall-encoded
        times.append((rest,encoded))
        if wall<=limit:
            needed.append(1)
        elif rest>=limit:
            needed.append(inf)
        else:
            needed.append(Fraction(encoded,limit-rest))
    if not needed:
        raise ValueError("empty group")
    n=len(times)
    allowed=n//100
    threshold=sorted(needed,reverse=True)[allowed]
    for scale in (1,2,4,8,inf):
        denom=1 if scale==inf else scale
        # Keep comparisons exact even on the threshold.
        values=sorted(rest*denom+(0 if scale==inf else cost) for rest,cost in times)
        yield dict(ticks=n,allowed=allowed,scale="free" if scale==inf else scale,
                   mean_us=round(sum(values)/(denom*n*1000),3),
                   p99_us=values[-1-allowed]/(denom*1000),
                   over50=sum(x>limit*denom for x in values),
                   required_speedup="no_finite_speedup" if threshold==inf else float(threshold))


def budgets(rows):
    """Return one CSV-ready record per subset and mean tick target."""
    tick_count, period, lines = 12_160, 8, 61_440
    fields = ("wall_ns", "blocks_ns", "encode_ns", "made")
    if not isinstance(rows, list) or len(rows) != tick_count:
        raise ValueError(f"rows must be a list of {tick_count} ticks")

    all_ticks, delivery, ordinary = [], [], []
    for i, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or any(key not in row for key in fields):
            raise ValueError(f"tick {i}: missing required fields or not a dict")
        values = tuple(row[key] for key in fields)
        if any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in values):
            raise ValueError(f"tick {i}: fields must be nonnegative integers")
        wall, blocks, encode, made = values
        if blocks > wall or encode > wall:
            raise ValueError(f"tick {i}: each segment must fit within wall_ns")
        is_delivery = i % period == 0
        if made != (lines if is_delivery else 0):
            raise ValueError(f"tick {i}: made does not match the delivery schedule")

        # Encoding can overlap blocks; subtract only the block segment.
        tick = (wall, blocks, wall - blocks, encode)
        all_ticks.append(tick)
        (delivery if is_delivery else ordinary).append(tick)

    report = []
    for subset, ticks in (("all", all_ticks), ("delivery", delivery), ("ordinary", ordinary)):
        count = len(ticks)
        wall_sum, blocks_sum, retained_sum, encode_sum = map(sum, zip(*ticks))
        retained = sorted(tick[2] for tick in ticks)
        p99_rank = (99 * count + 99) // 100
        mean_us_divisor = count * 1_000
        stats = {
            "subset": subset,
            "count": count,
            "wall_mean_us": wall_sum / mean_us_divisor,
            "blocks_mean_us": blocks_sum / mean_us_divisor,
            "retained_wall_mean_us": retained_sum / mean_us_divisor,
            "retained_wall_p99_us": retained[p99_rank - 1] / 1_000,
            "encode_mean_us": encode_sum / mean_us_divisor,
        }
        for target_us in (10_000, 1_000, 100):
            target_ns = target_us * 1_000
            target_total = target_ns * count
            remaining_total = target_total - retained_sum
            # Use exact totals for boundary checks before converting to CSV values.
            if wall_sum <= target_total:
                speedup, status = 1, "already_met"
            elif remaining_total <= 0:
                speedup, status = "", "no_finite_speedup"
            else:
                speedup, status = blocks_sum / remaining_total, "speedup_required"
            report.append({
                **stats,
                "target_us": target_us,
                "remaining_mean_budget_us": remaining_total / mean_us_divisor,
                "min_blocks_speedup": speedup,
                "status": status,
                "over_target_with_free_blocks_count": sum(ns > target_ns for ns in retained),
                "budget_ns_per_line_per_tick": target_ns / lines,
            })
    return report
