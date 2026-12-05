"""Sensitivity to the merge rule with the published shift and segment assignment fixed."""
from pathlib import Path
from decimal import Decimal as D
from collections import defaultdict
import csv, sys
sys.path.insert(0, 'scheduler')
from single_worker import collection_schedule
O = Path('paper/results/merge_trial')
O.mkdir(exist_ok=True)

def read(p):
    with open(p, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def save(name, rows):
    with (O / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def stamp(m):
    seconds = int(m * 60) + 8 * 3600
    return f'D{seconds // 86400 + 1} {seconds // 3600 % 24:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}'
units = {r['unitID']: r for r in read('benchmark/setup_harness/registry.csv')}
src = [r for r in read(O.parent / 'base02_once/nodes.csv') if r['plan'] == 'Checkpoint decomposition']
days = defaultdict(list)
for r in src:
    day = int(r['start'].split()[0][1:])
    if not days[day] or days[day][-1][0]['batch'] != r['batch']:
        days[day].append([])
    days[day][-1].append(r)
eligible = {'226', '227', '228', '229', '230'}
summary = []
output = []
collections = []
for cap in (1, 2, 3):
    ends = {}
    chains = defaultdict(list)
    prev = {}
    labor = D(0)
    total = D(0)
    joint = 0
    for day, blocks in days.items():
        now = D((day - 1) * 1440)

        def emit(rs):
            global now, labor, total, joint
            u = units[rs[0]['unit']]
            n = len(rs)
            assert all((r['unit'] == u['unitID'] for r in rs))
            if n > 1:
                assert u['unitID'] in eligible and len({r['batch'] for r in rs}) == n
            factor = n * D('.9') ** (n - 1)
            duration = D(u['duration_min']) * factor
            end = now + duration
            ids = []
            for r in rs:
                b = r['batch']
                seq = int(r['sequence'])
                eid = b + '-' + r['unit']
                assert eid not in ends and seq == len(chains[b]) + 1
                if b in prev:
                    old, old_day, checkpoint = prev[b]
                    assert old <= now and (now - old <= 240 if day == old_day else checkpoint)
                prev[b] = (end, day, u['overnight_after'] == 'True')
                ends[eid] = {'end': end}
                chains[b].append({'id': eid})
                ids.append(eid)
            output.append(dict(cap=cap, shift=day, start=stamp(now), end=stamp(end), minutes=duration, execution_ids=';'.join(ids)))
            joint += int(n > 1)
            labor += D(u['labor_min']) * factor
            total += duration
            now = end
        i = 0
        while i < len(blocks):
            group = [blocks[i]]
            i += 1
            while i < len(blocks) and len(group) < cap and all(([r['unit'] for r in b[:5]] == ['226', '227', '228', '229', '230'] for b in [group[0], blocks[i]])):
                group.append(blocks[i])
                i += 1
            if len(group) > 1:
                for rs in zip(*(b[:5] for b in group)):
                    emit(rs)
                group = [b[5:] for b in group]
            for b in group:
                for r in b:
                    emit([r])
        assert now - (day - 1) * 1440 <= 480
    assert len(ends) == 241 and {b: len(t) for b, t in chains.items()} == {b: sum((1 for r in src if r['batch'] == b)) for b in chains}
    rules = {b: {'stopHours': 58, 'milestones': [{'hours': 58, 'label': 'culture endpoint'}]} if b[0] == 'A' else {'stopHours': 168, 'milestones': [{'hours': 168, 'label': 'harvest'}]} if b[0] == 'B' else {'milestones': [{'hours': h, 'label': 'SOP record'} for h in (120, 240)]} for b in chains}
    for e in collection_schedule(dict(batches=chains, collectionRules=rules, collectionFollowupHours=240), ends)['events']:
        collections.append(dict(cap=cap, batch=e['batch'], setup_complete=stamp(ends[e['setupExecution']]['end']), due=stamp(e['due']), event='; '.join(e['labels'])))
    summary.append(dict(cap=cap, joint_appointments=joint, occupied_min=total, hands_on_min=labor, last_setup=stamp(max((v['end'] for v in ends.values())))))
save('work_orders.csv', output)
save('collection_clocks.csv', collections)
save('comparison.csv', summary)
print(summary)
