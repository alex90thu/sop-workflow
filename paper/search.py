from functools import lru_cache
from itertools import product

@lru_cache(None)
def solve(a, b, c, p, days, split):
    if a + b + c + p == 0:
        return ()
    if days == 0 or 220 * a + 300 * b + 190 * c + 50 * p > 480 * days:
        return None
    options = []
    for x, y, z, q in product(range(min(2, a) + 1), range(b + 1), range(min(2, c) + 1), range(min(3, c) + 1) if split else [0]):
        t = 50 * p + 220 * x + 300 * y + 190 * z + 140 * q
        if 0 < t <= 480 and z + q <= c:
            options.append((t, -q, x, y, z, q))
    for t, _, x, y, z, q in sorted(options, reverse=True):
        tail = solve(a - x, b - y, c - z - q, q, days - 1, split)
        if tail is not None:
            return ((p, x, y, z, q, t),) + tail
    return None
cases = []
for a, c in product(range(1, 11), range(1, 12)):
    r = solve(a, 1, c, 0, 5, False)
    s = solve(a, 1, c, 0, 5, True)
    if s and (not r):
        cases.append((210 * a + 300 + 190 * c, a, c, s))
cases.sort(reverse=True)
print(cases[:3])
import csv, sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, 'scheduler')
from single_worker import collection_schedule
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
out = Path('paper/results/base02_once')
out.mkdir(parents=True, exist_ok=True)

def write(name, rows):
    with (out / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def fmt(t):
    n = int(t) + 480
    return f'D{1 + n // 1440} {n % 1440 // 60:02d}:{n % 60:02d}'
r = list(csv.DictReader(open('benchmark/setup_harness/registry.csv', encoding='utf-8-sig')))
g = [[x for x in r if x['base'] == b and int(x['taskID']) <= end] for b, end in zip(['BASE-01', 'BASE-02', 'BASE-03'], [1008, 6006, 3010])]
assert [sum((int(x['duration_min']) for x in q)) for q in g] == [220, 300, 190]
assert [sum((int(x['labor_min']) for x in q)) for q in g] == [210, 300, 190]
assert sum((int(x['duration_min']) for x in g[2][:14])) == 140 and g[2][13]['overnight_after'] == 'True'
_, a, c, s = cases[0]
ref = solve(a, 1, c, 0, 6, False)
assert ref and len(ref) == 6
write('candidates.csv', [dict(BASE01=x, BASE02=1, BASE03=z, labor_minutes=w) for w, x, z, _ in cases])
plt.rcParams.update({'font.family': 'Arial', 'font.size': 8, 'svg.fonttype': 'none', 'pdf.fonttype': 42})
fig, axs = plt.subplots(1, 2, figsize=(7.6, 2.9), sharey=True, layout='constrained')
work = []
clocks = []
segments = []
for ax, mode, plan in zip(axs, ['Whole setups', 'Checkpoint decomposition'], [ref, s]):
    pending = []
    serial = Counter()
    batches = {}
    finished = {}
    rules = {}
    for day, (p, x, y, z, q, t) in enumerate(plan):
        assert p == len(pending)
        blocks = [(2, i, 14, 19) for i in pending]
        pending = []
        for f, count, partial in [(0, x, False), (1, y, False), (2, z, False), (2, q, True)]:
            for _ in range(count):
                serial[f] += 1
                i = serial[f]
                end = 14 if partial else len(g[f])
                blocks.append((f, i, 0, end))
                if partial:
                    pending.append(i)
        wd = day + (2 if day >= 5 else 0)
        minute = 0
        for f, i, lo, hi in blocks:
            batch = f'{chr(65 + f)}{i}'
            start = minute
            ts = batches.setdefault(batch, [])
            for node in g[f][lo:hi]:
                eid = batch + '-' + node['unitID']
                assert eid not in finished
                ts.append({'id': eid})
                due = wd * 1440 + minute
                minute += int(node['duration_min'])
                finished[eid] = {'end': wd * 1440 + minute}
                work.append(dict(plan=mode, batch=batch, sequence=node['sequence'], unit=node['unitID'], start=fmt(due), end=fmt(wd * 1440 + minute)))
            rules[batch] = [dict(stopHours=58, milestones=[dict(hours=58, label='culture endpoint')]), dict(stopHours=168, milestones=[dict(hours=168, label='harvest')]), dict(milestones=[dict(hours=h, label='SOP record') for h in [120, 240]])][f]
            label = batch + ('a' if hi < len(g[f]) else 'b' if lo else '')
            ax.barh(day, (minute - start) / 60, left=start / 60, color=['#55577f', '#909bbd', '#dac6d5'][f], edgecolor='white')
            ax.text((start + minute) / 120, day, label, ha='center', va='center', fontsize=7, color='white' if f == 0 else '#222')
            segments.append(dict(plan=mode, shift=day + 1, segment=label, start=fmt(wd * 1440 + start), end=fmt(wd * 1440 + minute)))
        assert minute == t <= 480
    assert not pending and serial == {0: a, 1: 1, 2: c}
    for batch, ts in batches.items():
        assert len(ts) == len(g[ord(batch[0]) - 65])
    events = collection_schedule(dict(batches=batches, collectionRules=rules, collectionFollowupHours=240), finished)
    for e in events['events']:
        clocks.append(dict(plan=mode, batch=e['batch'], setup_complete=fmt(finished[e['setupExecution']]['end']), collection_due=fmt(e['due']), events='; '.join(e['labels'])))
    ax.set(title=mode, xlim=(0, 8), xlabel='Hours within shift', yticks=range(6), yticklabels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Next Mon'])
axs[0].invert_yaxis()
for ext in ['pdf', 'png', 'svg']:
    fig.savefig(out / f'week.{ext}', dpi=240)
write('segments.csv', segments)
write('nodes.csv', work)
write('collections.csv', clocks)
print([(k, v) for k, v in Counter((x['plan'] for x in work)).items()])
