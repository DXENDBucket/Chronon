import epoch67_runs as d
from scale59_report import pressure
import cross61_report as r
from epoch67_runs import check, lab


TOTALS = ('before', 'finished', 'dirty', 'notify', 'bd', 'bn',
          'seen', 'bseen', 'power', 'silent', 'store')


def verify(rows, job):
    check(job in d.JOBS, f'unknown job: {job}')
    check(len(rows) == 50, f'{job}: expected 50 ticks')
    summary = []
    for segment in range(5):
        eligible = live = segment < 4
        powered = True
        input_count, progress, output = 1, 0, 0
        totals = dict.fromkeys(TOTALS, 0)
        first = None
        for t in range(segment * 10, (segment + 1) * 10):
            if t == 18:
                powered = True

            expected = dict.fromkeys(TOTALS, 0)
            fast = live and job != 'host67'
            expected['power'] = int(fast)
            if (fast or powered) and input_count:
                if progress < 8:
                    progress += 1
                    expected['dirty'] = 1
                    expected['silent' if fast else 'notify'] = 1

                if progress == 8:
                    expected['before'] = 1
                    if t == 17:
                        powered = False
                    if t in (17, 27) and job != 'mutant67':
                        live = False

                    if t != 37:
                        fast = live and job != 'host67'
                        expected['power'] += int(fast)
                        if fast or powered:
                            input_count, progress = 0, 0
                            output += 1
                            expected['finished'] = 1
                            expected['dirty'] += 1
                            expected['silent' if fast else 'notify'] += 1
                            expected['bd'] = 2
                            expected['store' if fast else 'bn'] = 2
                            if first is None:
                                first = t

            # Placement at 27 is sourced at B.east(), not at either watched block.
            # Placement at 40 happens before collection starts.
            expected['seen'] = expected['notify'] if segment == 4 else 0
            expected['bseen'] = expected['bn'] if t == 27 else 0
            expected.update(t=t, eligible=int(eligible), active=int(live),
                            input=input_count, progress=progress, output=output)
            actual = rows[t]
            check(actual.keys() == expected.keys(), f'{job} tick {t}: columns')
            for column, value in expected.items():
                check(actual[column] == value, f'{job} tick {t}: {column}')
            for column in TOTALS:
                totals[column] += expected[column]

        summary.append(dict(job=job, segment=segment, first=first, **totals))
    return summary


def report(root, out):
    runs = root / 'runs'
    filenames = [job + '.csv' for job in d.JOBS]
    meta = r.old.manifest(runs, filenames)
    check(meta['jobs'] == d.JOBS and meta['sources'] == d.sources()
          and set(meta['jars'])=={'A',*d.JOBS} and len(set(meta['jars'].values()))==4
          and meta['flags'] == lab.FLAGS and meta['properties'] == lab.PROPS,
          'driver')
    rows = []
    for job, filename in zip(d.JOBS, filenames, strict=True):
        rows.extend(verify(pressure(runs / filename), job))
    r.write(dict(summary=rows), out)


if __name__ == '__main__':
    r.cli(report)
