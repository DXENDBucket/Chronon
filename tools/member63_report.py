"""Verify Member63 CSV samples and write offline reports."""
from collections import defaultdict
from functools import cache

import member63_runs as m

SCENARIOS = tuple((n, layout) for n in (4096, 55296) for layout in ('linear', 'shuffled'))
ARMS = ('P', 'H', 'F', 'R')
COLS = 'n layout round position arm t wall_ns cpu_ns alloc_B heap_B hits made hash'.split()
MASK = (1 << 64) - 1


@cache
def oracle(n, layout):
    ids = list(range(n))
    if layout == 'shuffled':
        seed = 1002026
        for i in range(n - 1, 0, -1):
            seed = (seed * 25214903917 + 11) & ((1 << 48) - 1)
            j = (seed >> 16) % (i + 1)
            ids[i], ids[j] = ids[j], ids[i]
    hashes = []
    for progress in range(8):
        h = 1
        for ident in ids:
            h = (31 * h + 16 * ident + progress) & MASK
        hashes.append(h if h < 1 << 63 else h - (1 << 64))
    return hashes


def integer(text, where):
    m.check(isinstance(text, str) and 0 < len(text) <= 20, where)
    try:
        value = int(text)
    except ValueError:
        m.check(False, where)
    m.check(str(value) == text and -(1 << 63) <= value < 1 << 63, where)
    return value


def verify(raw):
    m.check(len(raw) == len(SCENARIOS) * 4 * 4 * 32, 'row count')
    rows, blocks = [], defaultdict(list)
    for i, record in enumerate(raw):
        where = f'CSV line {i + 2}'
        m.check(tuple(record) == tuple(COLS), f'{where}: columns')
        row = {k: v if k in ('layout', 'arm') else integer(v, f'{where}: {k}')
               for k, v in record.items()}
        n, layout, rnd, pos, arm, t = (row[k] for k in COLS[:6])
        scene = n, layout
        m.check(scene in SCENARIOS and arm in ARMS, f'{where}: scenario or arm')
        if i % 32 == 0:
            block = scene, rnd, pos, arm
            m.check((rnd, pos) == divmod(len(blocks[scene]), 4) and rnd < 4,
                    f'{where}: round or position order')
            blocks[scene].append(arm)
        m.check((scene, rnd, pos, arm) == block and t == i % 32, f'{where}: block order')
        progress = (t + 1) % 8
        m.check((row['hits'], row['made'], row['hash']) ==
                (n, n if progress == 0 else 0, oracle(*scene)[progress]), f'{where}: oracle')
        m.check(row['wall_ns'] > 0 and row['cpu_ns'] >= 0 and row['alloc_B'] >= 0
                and row['heap_B'] > 0, f'{where}: measurements')
        rows.append(row)
    for scene in SCENARIOS:
        arms = blocks[scene]
        m.check(len(arms) == 16, f'{scene}: block count')
        for i in range(4):
            m.check(set(arms[4*i:4*i+4]) == set(ARMS), f'{scene}: round {i}')
            m.check(set(arms[i::4]) == set(ARMS), f'{scene}: position {i}')
    return rows


def report(root, out):
    pooled, summary, process, pairs = defaultdict(list), [], [], []
    for job, raw in m.inputs(root, m.JAVA, []):
        groups = defaultdict(list)
        for i, row in enumerate(verify(raw)):
            m.check((row["n"], row["layout"]) == SCENARIOS[i // 512], "scenario sequence")
            arm = "PHFR"[((0,1,3,2)[row["position"]] + job + row["round"]) % 4]
            m.check(row["arm"] == arm, "treatment sequence")
            key = row['n'], row['layout'], row['arm']
            groups[key].append(row)
            pooled[key].append(row)
        for n, layout in SCENARIOS:
            cell = dict(n=n, layout=layout)
            for arm in ARMS:
                process.append(dict(job=job, **cell, arm=arm, **m.stats(groups[n, layout, arm])))
            for a, b in (('H', 'F'), ('H', 'R'), ('F', 'P')):
                left, right = groups[n, layout, a], groups[n, layout, b]
                delta = sum(x['wall_ns'] - y['wall_ns'] for x, y in zip(left, right)) / len(left)
                pairs.append(dict(job=job, **cell, contrast=f'{a}-{b}',
                                  delta_ns=delta, delta_ns_per_machine=delta / n))
    for n, layout in SCENARIOS:
        for arm in ARMS:
            summary.append(dict(n=n, layout=layout, arm=arm, **m.stats(pooled[n, layout, arm])))
    m.write(out, summary=summary, process=process, pairs=pairs)


if __name__ == '__main__':
    m.reporter(report)
