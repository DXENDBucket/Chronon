import wheel72_runs as d
from member63_runs import inputs, check, stats, write, reporter

SIZES = (4096, 61440, 122880)
ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1), (2, 0, 1), (1, 0, 2))
TICKS = 32
FIELDS = 'job n scenario b arm t edits made hash build_ns build_B wall_ns cpu_ns alloc_B heap_B'.split()


def verify(job, raw, churn=False):
    scenarios = 5 if churn else 4
    check(0 <= job < 4, f'invalid job: {job}')
    check(len(raw) == len(SIZES) * scenarios * 12 * 3 * TICKS,
          f'job {job}: wrong row count')
    source = iter(raw)
    samples = []
    for n in SIZES:
        for scenario in range(scenarios):
            edits = (0, 1, n // 64, n // 8, n)[scenario] if churn else 0
            expected_made = None
            if not churn:
                batch = (0, n // 64, n, n // 8)[scenario]
                expected_made = [batch if scenario == 3 or (t + 1) % 8 == 0 else 0
                                 for t in range(TICKS)]
            reference = None
            for b in range(12):
                for arm in ORDERS[(b + job) % len(ORDERS)]:
                    build = None
                    trace = []
                    for t in range(TICKS):
                        key = (job, n, scenario, b, arm, t)
                        src = next(source)
                        try:
                            row = {field: int(src[field]) for field in FIELDS}
                        except (KeyError, TypeError, ValueError) as exc:
                            raise ValueError(f'{key}: missing or non-integer field') from exc
                        check(tuple(row[field] for field in FIELDS[:6]) == key,
                              f'{key}: out-of-order row')
                        check(row['edits'] == edits, f'{key}: wrong edit count')
                        made = row['made']
                        check(0 <= made <= n, f'{key}: invalid made count')
                        if expected_made is not None:
                            check(made == expected_made[t], f'{key}: wrong static made count')
                        current_build = row['build_ns'], row['build_B']
                        if t == 0:
                            build = current_build
                        check(current_build == build, f'{key}: inconsistent build metrics')
                        check(min(row[k] for k in FIELDS[9:]) >= 0,
                              f'{key}: negative time')
                        trace.append((made, row['hash']))
                        if b >= 6:
                            samples.append(row)
                    if reference is None:
                        reference = trace
                    check(trace == reference,
                          f'{(job, n, scenario, b, arm)}: made/hash mismatch')
    return samples


def _metrics(rows):
    return dict(stats(rows),
                build_us=sum(r['build_ns'] for r in rows) / (1000 * len(rows)),
                build_B=sum(r['build_B'] for r in rows) / len(rows),
                made=sum(r['made'] for r in rows))


def report(root, out, driver=d, churn=False):
    pooled = {}
    reference = {}
    process, pairs, summary = [], [], []
    jobs = 0
    for job, raw in inputs(root, driver.JAVA, [driver.DRIVER], extra=driver.EXTRA):
        check(job == jobs and jobs < 4, f'expected job {jobs}, got {job}')
        jobs += 1
        groups = {}
        for row in verify(job, raw, churn):
            n, scenario, arm = row['n'], row['scenario'], row['arm']
            groups.setdefault((n, scenario, arm), []).append(row)
            if row['b'] == 6 and arm == 0:
                key = n, scenario, row['t']
                value = row['made'], row['hash']
                check(reference.setdefault(key, value) == value,
                      f'job {job}, {key}: cross-process made/hash mismatch')
        metrics = {}
        for (n, scenario, arm), rows in sorted(groups.items()):
            key = n, scenario, arm
            pooled.setdefault(key, []).extend(rows)
            metrics[key] = _metrics(rows)
            process.append(dict(job=job, n=n, scenario=scenario, arm=arm,
                                phase='all', **metrics[key]))
        for n in SIZES:
            for scenario in range(5 if churn else 4):
                for a, b in ((0, 1), (0, 2), (1, 2)):
                    x, y = metrics[n, scenario, a], metrics[n, scenario, b]
                    delta = x['mean_us'] - y['mean_us']
                    pairs.append(dict(n=n, scenario=scenario, job=job, pair=f'{a}-{b}',
                                      mean_delta_us=delta,
                                      net_delta_us=delta + (x['build_us'] - y['build_us']) / TICKS,
                                      p99_delta_us=x['p99_us'] - y['p99_us']))
    check(jobs == 4, f'expected 4 jobs, got {jobs}')
    for (n, scenario, arm), rows in sorted(pooled.items()):
        finish, quiet = [], []
        for row in rows:
            (finish if row['made'] else quiet).append(row)
        for phase, group in (('all', rows), ('finish', finish), ('quiet', quiet)):
            if group:
                summary.append(dict(n=n, scenario=scenario, arm=arm, phase=phase,
                                    **_metrics(group)))
    pairs.sort(key=lambda row: (row['n'], row['scenario'], row['job'], row['pair']))
    write(out, summary=summary, process=process, pairs=pairs)


if __name__ == '__main__':
    reporter(report)
