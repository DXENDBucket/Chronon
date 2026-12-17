import events70_runs as d
from member63_runs import inputs, check, stats, write, reporter

SIZES = (4096, 61440, 122880)
FANOUTS = (1, 4)
JOBS = range(4)
ARM_ORDER = (0, 1, 3, 2)
BLOCKS = 12
WARMUP = 4
TICKS = 8
IDENTITY = ('job', 'n', 'fanout', 'block', 'arm', 't')
FIELDS = frozenset((*IDENTITY, 'hash', 'wall_ns', 'cpu_ns', 'alloc_B', 'heap_B'))


def expected_hash(n):
    h = 1
    for j in range(2 * n):
        key = (j * 7919 + 23) & 1048575
        h = (31 * h + key + j) & ((1 << 64) - 1)
    return h if h < (1 << 63) else h - (1 << 64)


HASHES = {n: expected_hash(n) for n in SIZES}


def verify(job: int, raw: list[dict[str, str]]) -> list[dict[str, int]]:
    check(job in JOBS, f'invalid job: {job}')
    count = len(SIZES) * len(FANOUTS) * BLOCKS * len(ARM_ORDER) * TICKS
    check(len(raw) == count, f'job {job}: expected {count} rows, got {len(raw)}')
    formal = []
    i = 0
    for n in SIZES:
        for fanout in FANOUTS:
            for block in range(BLOCKS):
                for base in ARM_ORDER:
                    arm = (base + block + job) % 4
                    for t in range(TICKS):
                        row = raw[i]
                        i += 1
                        where = f'job {job}, data row {i}'
                        check(row.keys() == FIELDS, f'{where}: wrong fields')
                        try:
                            r = {k: int(v) for k, v in row.items()}
                        except ValueError as exc:
                            raise ValueError(f'{where}: invalid integer') from exc
                        expected = (job, n, fanout, block, arm, t)
                        check(tuple(r[k] for k in IDENTITY) == expected,
                              f'{where}: expected job,n,fanout,block,arm,t={expected}')
                        check(r['hash'] == HASHES[n], f'{where}: wrong hash')
                        check(r['wall_ns'] > 0, f'{where}: nonpositive wall_ns')
                        for k in ('cpu_ns', 'alloc_B', 'heap_B'):
                            check(r[k] >= 0, f'{where}: negative {k}')
                        if block >= WARMUP:
                            formal.append(r)
    return formal


def metrics(rows, n):
    events = len(rows) * 2 * n
    return {
        **stats(rows),
        'ns_per_event': sum(r['wall_ns'] for r in rows) / events,
        'bytes_per_event': sum(r['alloc_B'] for r in rows) / events,
        'over100_pct': 100 * sum(r['wall_ns'] > 100_000 for r in rows) / len(rows),
    }


def report(root, out):
    groups = {}
    seen = 0
    for job, raw in inputs(root, d.JAVA, [d.DRIVER]):
        check(seen < len(JOBS) and job == seen, f'expected job {seen}, got {job}')
        for r in verify(job, raw):
            key = (r['n'], r['fanout'], r['arm'], job)
            groups.setdefault(key, []).append(r)
        seen += 1
    check(seen == len(JOBS), f'expected {len(JOBS)} jobs, got {seen}')

    summary, process, pairs = [], [], []
    for n in SIZES:
        for fanout in FANOUTS:
            group = {'n': n, 'fanout': fanout}
            for arm in range(4):
                label = {**group, 'arm': arm}
                pooled = []
                for job in JOBS:
                    rows = groups[n, fanout, arm, job]
                    pooled.extend(rows)
                    process.append({**label, 'job': job, **metrics(rows, n)})
                summary.append({**label, **metrics(pooled, n)})
            for job in JOBS:
                for arm in range(1, 4):
                    hi = groups[n, fanout, arm, job]
                    lo = groups[n, fanout, arm - 1, job]
                    # Verification aligns both arms by block and tick.
                    dw = da = 0
                    for a, b in zip(hi, lo, strict=True):
                        dw += a['wall_ns'] - b['wall_ns']
                        da += a['alloc_B'] - b['alloc_B']
                    pairs.append({
                        **group, 'job': job, 'arm': arm, 'base_arm': arm - 1,
                        'delta_mean_us': dw / (1000 * len(hi)),
                        'delta_alloc_B': da / len(hi),
                    })
    write(out, summary=summary, process=process, pairs=pairs)


if __name__ == '__main__':
    reporter(report)
