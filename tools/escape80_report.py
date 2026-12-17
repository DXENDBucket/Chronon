from functools import cache

import escape80_runs as d
from member63_runs import inputs, check, stats, write, reporter

N = 61440
TICKS = 32
CUTS = (0, 8, 24, 31)
STRIDE = 257
SPECIAL = (N - 1) // STRIDE + 1
MASK = (1 << 64) - 1
ORDER = 'job scenario b arm t'.split()
EVENT = 'attempts made hash seen'.split()
MEASURE = 'open_ns build_ns build_B wall_ns cpu_ns alloc_B heap_B'.split()
FIELDS = set(ORDER + EVENT + MEASURE)


@cache
def expected(cut):
    special = regular = 0
    rows = []
    for t in range(TICKS):
        due_special = special == 7
        due_regular = regular == 7
        cancelled = due_special and t >= cut and t % 8 == 7
        # Machine 0's Before runs before machine 1 advances this tick.
        seen = regular if t >= cut and due_special else -1
        attempts = SPECIAL * due_special + (N - SPECIAL) * due_regular
        made = attempts - SPECIAL * cancelled
        h = 1
        if attempts:
            for i in range(0, N, 1 if due_regular else STRIDE):
                if i % STRIDE == 0:
                    if not due_special:
                        continue
                    if cancelled:
                        h = (31 * h + i) & MASK
                        continue
                h = (961 * h + 32 * i) & MASK
        rows.append((attempts, made, h if h < 1 << 63 else h - (1 << 64), seen))
        regular = (regular + 1) % 8
        if not cancelled:
            special = (special + 1) % 8
    return tuple(rows)


def verify(job, raw):
    check(0 <= job < 4, f'invalid job: {job}')
    check(len(raw) == len(CUTS) * 12 * 2 * TICKS, f'job {job}: wrong row count')
    formal = []
    pos = 0
    for scenario, cut in enumerate(CUTS):
        events = expected(cut)
        for b in range(12):
            first = (b + job) % 2
            for arm in (first, 1 - first):
                builds = []
                for t, event in enumerate(events):
                    msg = f'job {job}, row {pos + 1}'
                    record = raw[pos]
                    pos += 1
                    check(record.keys() == FIELDS, f'{msg}: wrong columns')
                    row = {key: int(value) for key, value in record.items()}
                    check(tuple(row[k] for k in ORDER) == (job, scenario, b, arm, t),
                          f'{msg}: wrong order')
                    check(tuple(row[k] for k in EVENT) == event, f'{msg}: wrong event result')
                    check(all(row[k] >= 0 for k in MEASURE), f'{msg}: negative measurement')
                    limit = row['wall_ns'] if arm == 1 and t == cut else 0
                    check(row['open_ns'] <= limit, f'{msg}: invalid open time')
                    builds.append((row['build_ns'], row['build_B']))
                    if b >= 6:
                        formal.append(row)
                check(all(v == builds[0] for v in builds[1:]) or
                      all(v == (0, 0) for v in builds[1:]),
                      f'job {job}, scenario {scenario}, block {b}, arm {arm}: invalid build data')
    return formal


def metrics(rows, cut, builds):
    blocks = {(r['job'], r['b']) for r in rows}
    opens = [r['open_ns'] for r in rows if r['arm'] == 1 and r['t'] == cut]
    return dict(stats(rows),
                build_us=sum(builds[k] for k in blocks) / (1000 * len(blocks)),
                open_us=sum(opens) / (1000 * len(opens)) if opens else 0.0,
                made=sum(r['made'] for r in rows))


def report(root, out):
    groups = {}
    count = 0
    for job, raw in inputs(root, d.JAVA, [d.DRIVER], extra=d.EXTRA):
        check(job == count and count < 4, f'unexpected job: {job}')
        for row in verify(job, raw):
            groups.setdefault((row['scenario'], row['arm']), []).append(row)
        count += 1
    check(count == 4, f'expected 4 jobs, got {count}')

    summary, process, pairs = [], [], []
    per_job = {}
    for (scenario, arm), rows in sorted(groups.items()):
        cut = CUTS[scenario]
        builds = {(r['job'], r['b']): r['build_ns'] for r in rows if r['t'] == 0}
        phases = (
            ('all', rows),
            ('cut', [r for r in rows if r['t'] == cut]),
            ('pre', [r for r in rows if r['t'] < cut]),
            ('post', [r for r in rows if r['t'] > cut]),
        )
        for phase, selected in phases:
            if selected:
                summary.append(dict(scenario=scenario, arm=arm, phase=phase,
                                    **metrics(selected, cut, builds)))
        for job in range(count):
            selected = [r for r in rows if r['job'] == job]
            per_job[job, scenario, arm] = metrics(selected, cut, builds)

    for (job, scenario, arm), values in sorted(per_job.items()):
        process.append(dict(job=job, scenario=scenario, arm=arm, phase='all', **values))
    for scenario in range(len(CUTS)):
        for job in range(count):
            a, b = (per_job[job, scenario, arm] for arm in (0, 1))
            mean_diff = a['mean_us'] - b['mean_us']
            pairs.append(dict(scenario=scenario, job=job, mean_diff_us=mean_diff,
                              net_diff_us=mean_diff + (a['build_us'] - b['build_us']) / TICKS,
                              p99_diff_us=a['p99_us'] - b['p99_us']))
    write(out, summary=summary, process=process, pairs=pairs)


if __name__ == '__main__':
    reporter(report)
