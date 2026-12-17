"""Compare live state with chunk records captured before shutdown."""
import persist85_runs as d
from persist85_runs import check, lab
from line48_report import nbt, integer, inventory
from cross61_report import old, write, cli
from scale59_report import pressure


CELLS = (
    ("out", "minecraft:barrel", "minecraft:stone"),
    ("input", "stone_line:press", "minecraft:cobblestone"),
    ("hopper", "minecraft:hopper", "minecraft:cobblestone"),
    ("source", "minecraft:barrel", "minecraft:cobblestone"),
)


def expected(t):
    return dict(source=max(0, 2 - t // 8), hopper=int(t < 24),
                input=int(8 <= t < 32), progress=t % 8 if 8 <= t < 32 else 0,
                out=min(3, max(0, t // 8 - 1)), cool=8 - t % 8 if t < 32 else 0)


def snapshot(raw):
    root = nbt.compound(nbt.decode(raw))
    check(integer(root, b"xPos") == integer(root, b"zPos") == 1, "wrong chunk")
    typ, (element, entries) = root[b"block_entities"]
    check(typ == 9 and element == 10 and len(entries) == len(CELLS), "block entity list")
    cells = {tuple(integer(e, k) for k in (b"x", b"y", b"z")): e for e in entries}
    check(set(cells) == {(18, y, 20) for y in range(4, 8)}, "block entity coordinates")

    state = {}
    for y, (name, block, item) in enumerate(CELLS, 4):
        tag = cells[18, y, 20]
        check(tag[b"id"] == (8, block.encode("ascii")), f"{name}: block entity id")
        stacks = inventory(tag)
        if not stacks:
            state[name] = 0
        else:
            check(set(stacks) == {0}, f"{name}: unexpected slots")
            kind, count = stacks[0]
            check(kind == item and 1 <= count <= 64, f"{name}: unexpected stack")
            state[name] = count
    state["progress"] = integer(cells[18, 5, 20], b"Work")
    state["cool"] = integer(cells[18, 6, 20], b"TransferCooldown")
    return state


def verify(rows, job, saved):
    check(len(rows) == max(d.STEPS)+1, f"{job}: incomplete timeline")
    check(set(saved) == set(d.STEPS), f"{job}: save points")
    memory = []
    for t, row in enumerate(rows):
        model = expected(t)
        state = {key: row[key] for key in model}
        check(row["t"] == t and state == model,
              f"{job} step {t}: {state} != {model}")
        check(row["live"] == 1 and row["dirty"] in (0, 1) and row["after"] in (0, 1) and
              (row["elapsed_ns"] > 0 if t in d.STEPS else
               row["elapsed_ns"] == 0 and row["dirty"] == row["after"]), "capture")
        memory.append(state)

    summary = []
    for t in d.STEPS:
        disk = saved[t]
        matches = disk == memory[t]
        # A missing notification does not guarantee a stale disk record.
        check(job == "missing85" or matches, f"{job} save {t}: {disk} != {memory[t]}")
        summary.append(dict(job=job, t=t, matches=int(matches),
                            **{k: rows[t][k] for k in ("dirty", "after", "elapsed_ns")},
                            **memory[t], **{"disk_"+k: disk[k] for k in memory[t]}))
    return summary


def digest_map(values, names):
    return (isinstance(values, dict) and set(values) == set(names) and
            all(isinstance(s, str) and len(s) == 64 and
                all(c in "0123456789abcdef" for c in s) for s in values.values()))


def report(root, out):
    path = root / "runs"
    csvs = [f"{job}.csv" for job in d.JOBS]
    bins = [f"{job}-{t}.bin" for job in d.JOBS for t in d.STEPS]
    meta = old.manifest(path, csvs + bins)
    check(meta["jobs"] == d.JOBS and meta["flags"] == lab.FLAGS and
          meta["properties"] == lab.PROPS and meta["sources"] == d.sources() and
          meta["generated"] == d.hashes() and "plans" not in meta, "build metadata")
    # The original region files and jars are not part of the capture.
    check(digest_map(meta["regions"], bins), "region digests")
    check(digest_map(meta["jars"], ["A", *d.JOBS]), "jar digests")

    summary = []
    for job in d.JOBS:
        rows = pressure(path / f"{job}.csv")
        saved = {t: snapshot((path / f"{job}-{t}.bin").read_bytes()) for t in d.STEPS}
        summary.extend(verify(rows, job, saved))
    write(dict(summary=summary), out)


if __name__ == "__main__":
    cli(report)
