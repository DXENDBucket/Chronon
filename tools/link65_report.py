from pathlib import Path

import cross61_report as r
import link65_runs as d
from link65_runs import lab
from mask56_runs import check
from scale59_report import pressure


def verify(rows, fast: bool):
    samples = {}
    for i, row in enumerate(rows):
        step, station = row['step'], row['id']
        key = (step, station)
        check(key == divmod(i, 9), 'sample order')
        check(0 <= step < 24 and 0 <= station < 9 and key not in samples,
              f'line65: invalid or duplicate sample {key}')
        samples[key] = row
    check(len(samples) == 24 * 9, 'line65: missing samples')

    summary = []
    for station in range(9):
        source = hopper = output = cool = skips = 0
        pull = push = -1
        for step in range(24):
            # Station 4 grows after the step 2 sample, before the next tick.
            if (step == 2 and station in (1, 2, 3, 5, 6)) or (step == 3 and station == 4):
                source = 1
            locked = station == 5 and 2 <= step < 5
            valid = station != 6 or step < 2
            loot = station == 7 and step == 2

            # The direct pickup sets cooldown before the natural tick.
            if station == 8 and step == 2:
                hopper, cool, pull = 1, 8, step
            cool = max(0, cool - 1)
            if cool == 0 and not locked:
                moved = False
                if hopper:
                    hopper, output, push = 0, output + 1, step
                    moved = True
                # A successful push does not suppress the same tick's pull.
                if loot:
                    loot = False
                elif source:
                    source, hopper, pull = 0, 1, step
                    moved = True
                elif fast and valid:
                    skips += 1
                if moved:
                    cool = 8

            expected = dict(step=step, id=station, source=-1 if loot else source,
                            hopper=hopper, out=output, cool=cool,
                            last=297 + step, game=297 + step, loot=int(loot),
                            skips=skips)
            actual = samples[step, station]
            check(actual == expected,
                  f'line65: fast={fast} id={station} step={step}: '
                  f'expected {expected}, got {actual}')
        summary.append(dict(id=station, pull=pull, push=push, skips=skips))
    return summary


def report(root, out):
    runs = Path(root) / 'runs'
    filenames = [job + '.csv' for job in d.JOBS]
    meta = r.old.manifest(runs, filenames)
    check(meta['jobs'] == d.JOBS and meta['sources'] == d.sources()
          and set(meta['jars']) == {'A','False','True'} and len(set(meta['jars'].values())) == 3
          and meta['flags'] == lab.FLAGS and meta['properties'] == lab.PROPS,
          'driver')
    rows = []
    for job, filename in zip(d.JOBS, filenames):
        rows.extend(dict(job=job, **row)
                    for row in verify(pressure(runs / filename), job != 'base65'))
    r.write(dict(summary=rows), out)


if __name__ == '__main__':
    r.cli(report)
