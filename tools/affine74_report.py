from functools import cache

import affine74_runs as d
from member63_runs import check, inputs, reporter, stats, write

SIZES = (4096, 61440, 122880)
SCENARIOS = range(5)
ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1), (2, 0, 1), (1, 0, 2))
TICKS = 32
FIELDS = 'job n scenario b arm t hash table_ns wall_ns cpu_ns alloc_B heap_B'.split()
MASK = (1 << 64) - 1
SIGN = 1 << 63
STRIPE = 0x0101010101010101


@cache
def _expected_hash(n, scenario, t):
    h = 1 + t
    for word in range(n // 64):
        offset = (word * 7 + t * 13) & 63
        if scenario == 0:
            bits = 0
        elif scenario == 1:
            bits = 1 << offset
        elif scenario == 2:
            bits = ((STRIPE << offset) | (STRIPE >> (64 - offset))) & MASK
        elif scenario == 3:
            bits = MASK if (word + t) % 8 == 0 else 0
        else:
            bits = MASK
        # Deliver Before and Finished for each set bit in ascending order.
        while bits:
            bit = bits & -bits
            i = word * 64 + bit.bit_length() - 1
            h = ((31 * h + i + SIGN) & MASK) - SIGN
            h = ((31 * h + i + SIGN) & MASK) - SIGN
            bits ^= bit
    return h


def _integer(value):
    if type(value) is int or isinstance(value, str):
        return int(value)
    raise ValueError('not an integer')


def verify(job, raw):
    check(0 <= job < 4, f'invalid job: {job}')
    check(len(raw) == len(SIZES) * len(SCENARIOS) * 12 * 3 * TICKS,
          f'job {job}: wrong row count')
    source = iter(raw)
    samples = []
    table_ns = None
    for n in SIZES:
        for scenario in SCENARIOS:
            hashes = [_expected_hash(n, scenario, t) for t in range(TICKS)]
            for b in range(12):
                for arm in ORDERS[(b + job) % len(ORDERS)]:
                    for t, expected in enumerate(hashes):
                        key = job, n, scenario, b, arm, t
                        src = next(source)
                        try:
                            row = {field: _integer(src[field]) for field in FIELDS}
                        except (KeyError, TypeError, ValueError) as exc:
                            raise ValueError(f'{key}: missing or non-integer field') from exc
                        check(tuple(row[f] for f in FIELDS[:6]) == key,
                              f'{key}: out-of-order row')
                        check(row['hash'] == expected, f'{key}: hash mismatch')
                        check(all(row[f] >= 0 for f in FIELDS[7:]),
                              f'{key}: negative measurement')
                        if table_ns is None:
                            table_ns = row['table_ns']
                        check(row['table_ns'] == table_ns, f'{key}: inconsistent table_ns')
                        if b >= 6:
                            samples.append(row)
    return samples


def _metrics(rows):
    return dict(stats(rows),
                table_ns=sum(r['table_ns'] for r in rows) / len(rows),
                le_100us=sum(r['wall_ns'] <= 100_000 for r in rows))


def report(root, out):
    pooled = {}
    process, pairs, summary = [], [], []
    jobs = 0
    for job, raw in inputs(root, d.JAVA, [d.DRIVER]):
        check(job == jobs and jobs < 4, f'expected job {jobs}, got {job}')
        jobs += 1
        groups = {}
        for row in verify(job, raw):
            key = row['n'], row['scenario'], row['arm']
            groups.setdefault(key, []).append(row)
        metrics = {}
        for key, rows in sorted(groups.items()):
            n, scenario, arm = key
            pooled.setdefault(key, []).extend(rows)
            metrics[key] = _metrics(rows)
            process.append(dict(job=job, n=n, scenario=scenario, arm=arm, **metrics[key]))
        for n in SIZES:
            for scenario in SCENARIOS:
                for a, b in ((0, 1), (0, 2), (1, 2)):
                    x, y = metrics[n, scenario, a], metrics[n, scenario, b]
                    pairs.append(dict(n=n, scenario=scenario, job=job, pair=f'{a}-{b}',
                                      mean_delta_us=x['mean_us'] - y['mean_us'],
                                      p99_delta_us=x['p99_us'] - y['p99_us']))
    check(jobs == 4, f'expected 4 jobs, got {jobs}')
    for (n, scenario, arm), rows in sorted(pooled.items()):
        summary.append(dict(n=n, scenario=scenario, arm=arm, **_metrics(rows)))
    pairs.sort(key=lambda row: (row['n'], row['scenario'], row['job'], row['pair']))
    write(out, summary=summary, process=process, pairs=pairs)


if __name__ == '__main__':
    reporter(report)
