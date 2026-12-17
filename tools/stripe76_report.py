import stripe76_runs as d
from member63_runs import inputs, check, stats, write, reporter

SIZES = (61440, 122880)
ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1), (2, 0, 1), (1, 0, 2))
TICKS = 32
FIELDS = ('job n scenario b arm t edits made hash editHash expanded changes '
          'build_ns build_B wall_ns cpu_ns alloc_B heap_B').split()


def verify(job, raw, suite=0):
    check(suite in (0, 1, 2), f'invalid suite: {suite}')
    check(0 <= job < 4, f'invalid job: {job}')
    check(len(raw) == len(SIZES) * 4 * 12 * 3 * TICKS,
          f'job {job}: wrong row count')
    source = iter(raw)
    samples = []
    for n in SIZES:
        for scenario in range(4):
            # All three nonzero static scenarios have a uniform progress distribution.
            uniform = suite == 0 and scenario != 0
            reference = None
            for b in range(12):
                for arm in ORDERS[(b + job) % len(ORDERS)]:
                    pages = (0, n // 8, n // 256)[arm]
                    build = None
                    trace = []
                    for t in range(TICKS):
                        key = job, n, scenario, b, arm, t
                        src = next(source)
                        try:
                            values = [src[field] for field in FIELDS]
                            if any(type(value) not in (int, str) for value in values):
                                raise ValueError('invalid field type')
                            row = dict(zip(FIELDS, map(int, values)))
                        except (KeyError, TypeError, ValueError) as exc:
                            raise ValueError(f'{key}: missing or non-integer field') from exc
                        check(tuple(row[field] for field in FIELDS[:6]) == key,
                              f'{key}: out-of-order row')
                        interference = suite == 2 and t % 8 == 0
                        edits = ((0, 1, n // 256, n // 8)[scenario] if suite == 1
                                 else 2 * (n // 256) if interference else 0)
                        check(row['edits'] == edits, f'{key}: wrong edit count')
                        check(interference or row['editHash'] == 0,
                              f'{key}: unexpected editHash')
                        made = row['made']
                        check(0 <= made <= n, f'{key}: invalid made count')
                        if suite != 1:
                            expected = n // 8 if uniform else n * ((t + 1) % 8 == 0)
                            check(made == expected, f'{key}: wrong made count')
                        check(0 <= row['expanded'] <= pages,
                              f'{key}: invalid expanded page count')
                        check(row['changes'] >= 0 and (arm != 0 or row['changes'] == 0),
                              f'{key}: invalid change count')
                        check(min(row[field] for field in FIELDS[12:]) >= 0,
                              f'{key}: negative time or memory')
                        current_build = row['build_ns'], row['build_B']
                        if t == 0:
                            build = current_build
                        check(current_build == build, f'{key}: inconsistent build metrics')
                        trace.append((made, row['hash'], row['editHash']))
                        if b >= 6:
                            samples.append(row)
                    if reference is None:
                        reference = trace
                    check(trace == reference,
                          f'{(job, n, scenario, b, arm)}: made/hash/editHash mismatch')
    return samples


def _metrics(rows):
    end = [row for row in rows if row['t'] == TICKS - 1]
    return dict(stats(rows),
                build_us=sum(r['build_ns'] for r in rows) / (1000 * len(rows)),
                build_B=sum(r['build_B'] for r in rows) / len(rows),
                expanded_end=sum(r['expanded'] for r in end) / len(end) if end else None,
                changes_end=sum(r['changes'] for r in end) / len(end) if end else None,
                made=sum(r['made'] for r in rows))


def report(root, out, driver=d, suite=0):
    pooled, reference = {}, {}
    process, pairs, summary = [], [], []
    jobs = 0
    for job, raw in inputs(root, driver.JAVA, [driver.DRIVER], extra=driver.EXTRA):
        check(job == jobs and jobs < 4, f'expected job {jobs}, got {job}')
        jobs += 1
        groups = {}
        for row in verify(job, raw, suite):
            n, scenario, arm = row['n'], row['scenario'], row['arm']
            groups.setdefault((n, scenario, arm), []).append(row)
            if row['b'] == 6 and arm == 0:
                key = n, scenario, row['t']
                value = row['made'], row['hash']
                check(reference.setdefault(key, value) == value,
                      f'job {job}, {key}: cross-process made/hash mismatch')
        metrics = {}
        for key, rows in sorted(groups.items()):
            n, scenario, arm = key
            pooled.setdefault(key, []).extend(rows)
            metrics[key] = _metrics(rows)
            process.append(dict(job=job, n=n, scenario=scenario, arm=arm,
                                phase='all', **metrics[key]))
        for n in SIZES:
            for scenario in range(4):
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
