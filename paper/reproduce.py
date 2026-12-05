"""Rebuild the setup-scope figures from the reviewed workspace records. Run from repository root."""
from pathlib import Path
import sys, json, csv, ast
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
import itertools
sys.path.insert(0, str(Path('scheduler').resolve()))
from single_worker import schedule, collection_schedule
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from PIL import Image
P = Path('paper')
O = P / 'results'
O.mkdir(exist_ok=True)

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def csvrows(p):
    with open(p, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def writecsv(name, rows):
    with (O / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def save(fig, name):
    for ext in ('png', 'pdf', 'svg'):
        fig.savefig(O / f'{name}.{ext}', dpi=260)
    plt.close(fig)
plt.rcParams.update({'font.family': 'Arial', 'font.size': 8, 'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
colors = ['#49486f', '#8690b8', '#d7bfcf']
base = ['BASE-01', 'BASE-02', 'BASE-03']
last = [1008, 6006, 3010]
allrows = csvrows('benchmark/setup_harness/registry.csv')
for r in allrows:
    if int(r['duration_min']) != max(int(r['labor_min']), int(r['equipment_min'])):
        raise ValueError('Inconsistent reserved duration for unit ' + r['unitID'])
G = [[r for r in allrows if r['base'] == b and int(r['taskID']) <= t] for b, t in zip(base, last)]
details = read(P / 'inputs/ports.json')
port = []
sets = []
for g in G:
    ids = {r['unitID'] for r in g}
    meta = [details[u] for u in ids]
    port.append([sum((v['external'] for v in meta)), sum((bool(ids.intersection(v['upstream'])) for v in meta)), sum((v['output'] for v in meta))])
    sets.append({v['method'] for v in meta})
counts = Counter((tuple((i for i, s in enumerate(sets) if k in s)) for k in set.union(*sets)))

def letter(ax, t):
    ax.text(-0.12, 1.04, t, transform=ax.transAxes, fontsize=10, fontweight='bold')

def top_crop(ax, name, frac):
    im = Image.open(P / 'artwork' / 'Figure_2.png')
    ax.imshow(im.crop((0, 0, im.width, round(im.height * frac))))
    ax.axis('off')
fig = plt.figure(figsize=(7.2, 4.6), layout='constrained')
gs = fig.add_gridspec(3, 3, height_ratios=[0.78, 1, 1.5])
top_crop(fig.add_subplot(gs[0, :]), '2', 0.23)
ax = fig.add_subplot(gs[1, :])
letter(ax, 'b')
for i, g in enumerate(G):
    x = 0
    for r in g:
        v = int(r['duration_min'])
        ax.barh(i, v / 60, left=x / 60, color=colors[1], edgecolor='white', linewidth=0.35, height=0.46)
        x += v
    ax.text(x / 60 + 0.06, i, f'{x // 60} h {x % 60:02d} min', va='center')
ax.set(yticks=range(3), yticklabels=list('ABC'), xlim=(0, 6.15), xlabel='Elapsed setup time per batch (h)')
ax.invert_yaxis()
ax = fig.add_subplot(gs[2, 0])
letter(ax, 'c')
for i, g in enumerate(G):
    z = 0
    for j, (lo, hi) in enumerate([(0, 0), (1, 10), (11, 30), (31, 10000)]):
        n = sum((lo <= int(r['duration_min']) <= hi for r in g))
        ax.bar(i, n, bottom=z, color=['#dedde5', *colors][j], label=['0', '1–10', '11–30', '>30'][j] if not i and j < 2 else None)
        z += n
    ax.text(i, z + 0.45, str(z), ha='center')
ax.set(xticks=range(3), xticklabels=list('ABC'), ylabel='Setup nodes', ylim=(0, 45))
ax.legend(title='Minutes', ncols=2, frameon=False, fontsize=7)
ax = fig.add_subplot(gs[2, 1])
letter(ax, 'd')
for j, n in enumerate(['External', 'Linked', 'Output']):
    ax.bar([i + (j - 1) * 0.24 for i in range(3)], [v[j] for v in port], width=0.23, color=colors[j], label=n)
ax.set(xticks=range(3), xticklabels=list('ABC'), ylabel='Setup nodes')
ax.legend(frameon=False, fontsize=7)
sub = gs[2, 2].subgridspec(2, 1, height_ratios=[3, 1], hspace=0.02)
ax = fig.add_subplot(sub[0])
letter(ax, 'e')
dot = fig.add_subplot(sub[1], sharex=ax)
for x, (k, n) in enumerate(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))):
    ax.bar(x, n, color=colors[1])
    ax.text(x, n + 0.05, str(n), ha='center')
    dot.plot([x, x], [min(k), max(k)], color=colors[0], lw=0.7)
    for i in range(3):
        dot.scatter(x, i, s=10, color=colors[0] if i in k else '#eeeeee')
dot.set(yticks=range(3), yticklabels=list('ABC'), xticks=[])
dot.invert_yaxis()
ax.set(ylabel='Operation classes', ylim=(0, max(counts.values()) + 1))
save(fig, 'Figure_2')
import subprocess
case_dir = O / 'base02_once'
subprocess.run([sys.executable, '-B', str(P / 'search.py')], check=True)

def elapsed(stamp):
    d, time = stamp.split()
    h, m = map(int, time.split(':'))
    return (int(d[1:]) - 1) * 1440 + 60 * h + m - 480
modes = {'Whole setups': 'Reference', 'Checkpoint decomposition': 'SATO'}
segments = csvrows(case_dir / 'segments.csv')
campaign = csvrows(case_dir / 'nodes.csv')
handoffs = csvrows(case_dir / 'collections.csv')
for rows in (campaign, handoffs):
    for row in rows:
        row['plan'] = modes[row['plan']]
writecsv('setup_work_orders.csv', campaign)
writecsv('collection_clocks.csv', handoffs)
plans = {name: [dict(start=elapsed(r['start']), end=elapsed(r['end']), label=r['segment'], shift=int(r['shift'])) for r in segments if r['plan'] == key] for key, name in modes.items()}
assert [v[-1]['end'] for v in plans.values()] == [10380, 6220]
assert all((sum((e['end'] - e['start'] for e in v)) == 2290 for v in plans.values()))
from tariff import tariff
inventory = read(P / 'inputs/power.json')
loads = [dict(instrument=e['instrument'], kw=sum(e['components_kw']) + e['daily_kwh'] / 24) for e in inventory]
writecsv('table_s1.csv', loads)
power = sum((r['kw'] for r in loads))
cities = ['Beijing', 'Shanghai', 'Guangzhou', 'Shenzhen']
energy = []
periods = []
for city, mode in itertools.product(cities, plans):
    window = int(plans[mode][-1]['end'])
    minutes_by_rate = Counter()
    charges = Counter()
    kwh = Counter()
    for m in range(window):
        category, price = tariff(city, datetime(2026, 12, 7, 8) + timedelta(minutes=m))
        minutes_by_rate[category, price] += 1
        charges[category] += power * price / 60
        kwh[category] += power / 60
    energy.append(dict(city=city, plan=mode, window_min=window, kWh=sum(kwh.values()), CNY=sum(charges.values()), **{k + '_kWh': v for k, v in kwh.items()}, **{k + '_CNY': v for k, v in charges.items()}))
    for (category, price), minutes in sorted(minutes_by_rate.items()):
        consumption = power * minutes / 60
        periods.append(dict(city=city, plan=mode, period=category, rate=price, minutes=minutes,
                            load_kw=power, kWh=consumption, CNY=consumption*price))
    breakdown = [r for r in periods if r['city']==city and r['plan']==mode]
    assert sum(r['minutes'] for r in breakdown)==window
    assert abs(sum(r['CNY'] for r in breakdown)-sum(charges.values()))<1e-6
writecsv('electricity.csv', energy)
writecsv('tariff_breakdown.csv', periods)
fig = plt.figure(figsize=(7.5, 4.1))
layout = fig.add_gridspec(1, 2, left=0.1, right=0.99, top=0.91, bottom=0.47, wspace=0.25)
axs = {0: [fig.add_subplot(layout[0, 0]), fig.add_subplot(layout[0, 1])]}
for ax, (mode, events), l in zip(axs[0], plans.items(), 'ab'):
    letter(ax, l)
    ax.set_title(mode)
    for e in events:
        label = e['label']
        family = 'ABC'.index(label[0])
        x = e['start'] % 1440 / 60
        w = (e['end'] - e['start']) / 60
        y = e['shift'] - 1
        ax.barh(y, w, left=x, color=colors[family], height=0.65, edgecolor='white')
        ax.text(x + w / 2, y, label, ha='center', va='center', color='white' if family == 0 else '#222', fontsize=7)
    ax.set(ylim=(5.6, -0.6), yticks=range(6), yticklabels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Next Mon'], xlim=(0, 8), xlabel='Hours from shift start')
W, H = fig.get_size_inches() * 72
diameter = 31.82 * 1.5
within = 4
pitch = 133
center_y = 59
fig.text(0.012, 0.41, 'c', fontsize=10, fontweight='bold')
for i, city in enumerate(cities):
    cx = W / 2 + (i - 1.5) * pitch
    fig.text(cx / W, 106 / H, city, ha='center', fontsize=8)
    local = [r for r in energy if r['city'] == city]
    for j, r in enumerate(local):
        x = cx + (j - 0.5) * (diameter + within)
        ax = fig.add_axes([(x - diameter / 2) / W, (center_y - diameter / 2) / H, diameter / W, diameter / H])
        for radius, key in [(1, 'kWh'), (0.76, 'CNY')]:
            ax.pie([r[n + '_' + key] for n in ['Peak', 'Flat', 'Valley']], radius=radius, startangle=90, colors=colors, wedgeprops=dict(width=0.225, edgecolor='white', linewidth=0.35))
        ax.set(xlim=(-1, 1), ylim=(-1, 1))
        ax.text(0, 0, f"¥{r['CNY']:,.0f}", ha='center', va='center', fontsize=8)
        fig.text(x / W, 88 / H, r['plan'], ha='center', fontsize=8)
    fig.text(cx / W, 18 / H, f"Δ ¥{local[0]['CNY'] - local[1]['CNY']:.2f}", ha='center')
save(fig, 'Figure_3')

# Compare all data-bearing panels with the values in the approved artwork.
import os
from split_example import draft
example = draft("Inspect the carton and seal it.")
assert example['nodes'][0]['output_type'] == example['nodes'][1]['input_type']
(O/'draft.json').write_text(json.dumps(example, indent=2))
assert [(details[k]['method'], details[k]['object'], details[k]['line']) for k in ('4','8')] == [('4','100047',61),('5','100047',61)]
assert '4' in details['8']['upstream']
assert all(r['taskID']=='1004' for r in G[0] if r['unitID'] in ('4','8'))
assert port==[[9,23,25],[20,16,30],[13,10,19]],port
assert counts=={(0,1,2):4,(0,):3,(0,1):3,(2,):2,(0,2):1},counts
stats=[]
for label,g,values in zip('ABC',G,port):
    stats.append(dict(sop=label,positions=len(g),elapsed=sum(int(r['duration_min']) for r in g),
                      labor=sum(int(r['labor_min']) for r in g),zero=sum(int(r['duration_min'])==0 for r in g),
                      external=values[0],linked=values[1],declared_output=values[2]))
assert [r['zero'] for r in stats]==[4,0,0]
assert all(int(r['duration_min']) in (0,10) for g in G for r in g)
writecsv('figure2.csv',stats)
writecsv('intersections.csv',[dict(sops=''.join('ABC'[i] for i in k),classes=n) for k,n in sorted(counts.items())])
assert abs(power-21.80825)<1e-8,power
assert [round(r['CNY'],2) for r in energy]==[3958.63,2383.79,3962.56,2391.64,3794.20,2311.53,3540.89,2158.22]
labor={r['unitID']:int(r['labor_min']) for g in G for r in g}
summary=[]
for plan,blocks in plans.items():
    assigned=[r for r in campaign if r['plan']==plan]
    daily=Counter()
    for r in assigned:
        daily[elapsed(r['start'])//1440]+=labor[r['unit']]
    assert len(assigned)==241 and sum(daily.values())==2260
    if plan=='SATO':
        assert [daily[i] for i in range(5)]==[int(r['labor_min']) for r in csvrows('benchmark/setup_harness/reference.csv')]
    summary.append(dict(plan=plan,nodes=len(assigned),labor=sum(daily.values()),shifts=len(daily),
                        occupied=sum(r['end']-r['start'] for r in blocks),window=blocks[-1]['end']))
writecsv('table1.csv',summary)

# Recount the archived annotations; comparison parents follow each family's order.
versions=[]
prior={}
fig,ax=plt.subplots(figsize=(6.8,2.6))
fig.subplots_adjust(left=.04,right=.99,top=.98,bottom=.06)
ax.set(xlim=(-.62,3.38),ylim=(-.55,2.6))
ax.axis('off')
for record in read(P/'inputs/versions.json'):
    family,version=record['version'].split()
    flags=record['changed']
    assert len(flags)==len(record['flag_task_ids'])
    extra=Counter(record['tasks'])-Counter(record['flag_task_ids'])
    assert extra==({2010:4} if record['version']=='A v1.1' else {})
    assert not Counter(record['flag_task_ids'])-Counter(record['tasks'])
    previous=prior.get(family)
    added=sum(flags)
    removed=previous['total']-(len(flags)-added) if previous else 0
    setup=sum(any(a<=task<=b for a,b in record['setup_ranges']) for task in record['tasks'])
    idx=previous['index']+1 if previous else 0
    row=dict(version=record['version'],source=record['source'],index=idx,total=len(flags),
             added=added,removed=removed,setup=setup)
    versions.append(row)
    prior[family]=row
    y=2-'ABC'.index(family)
    if idx:
        ax.annotate('',(idx-.06,y),(idx-.94,y),arrowprops={'arrowstyle':'->','color':colors[1]})
        ax.text(idx-.5,y+.1,f'+{added} / −{removed}',ha='center',color='#ad4756')
    else:
        ax.text(-.4,y,family,weight='bold',va='center')
    ax.scatter(idx,y,color='#ad4756' if idx else colors[0])
    ax.text(idx,y+.16,version,ha='center')
    ax.text(idx,y-.3,record['source'],ha='center')
assert [r['setup'] for r in versions]==[26,56,26,25,30,32,19]
assert [(r['added'],r['removed']) for r in versions if r['index']]==[(169,48),(63,163),(70,72),(78,84)]
writecsv('versions.csv',versions)
save(fig,'lineage')
harness=Path('benchmark/setup_harness')
env=dict(os.environ,SATO_OUTPUT=str(O.resolve()),SATO_LINEAGE=str((O/'lineage').resolve()))
for endpoint in read(harness/'decisions.json'):
    subprocess.run([sys.executable,str(harness/'run.py'),endpoint,'--replay'],check=True,env=env)
    recorded=[r for r in csvrows(harness/'selections.csv') if r['endpoint']==endpoint]
    plan=read(O/(endpoint+'-plan.json'))
    assert plan['days']==[r['pattern'] for r in recorded] and plan['nodes']==241
subprocess.run([sys.executable,str(harness/'plot.py')],check=True,env=env)
subprocess.run([sys.executable,str(P/'merge.py')],check=True)
savings=[2260-float(r['hands_on_min']) for r in csvrows(O/'merge_trial/comparison.csv')]
assert savings==[0,20,38.5]
fig,(ax,b)=plt.subplots(1,2,figsize=(7,2.5),gridspec_kw={'width_ratios':[2,1]},layout='constrained')
events=[r for r in csvrows(O/'merge_trial/work_orders.csv') if r['cap']=='3']
def group_key(r):
    batches=[x.split('-')[0] for x in r['execution_ids'].split(';')]
    return int(r['shift']), '/'.join([batches[0]]+[x[1:] for x in batches[1:]])
offset=Counter()
for (day,label),group in itertools.groupby(events,group_key):
    width=sum(float(r['minutes']) for r in group)/60
    joint='/' in label
    ax.barh(day,width,left=offset[day],color='#b04455' if joint else colors['ABC'.index(label[0])],edgecolor='white')
    ax.text(offset[day]+width/2,day,label,ha='center',va='center',color='white' if joint or label.startswith('A') else 'black')
    offset[day]+=width
ax.set(yticks=range(1,6),yticklabels=['Mon','Tue','Wed','Thu','Fri'],xlabel='Hours from shift start')
ax.invert_yaxis()
b.barh(['Splits only','Pairs','Up to three'],savings,color=colors)
b.invert_yaxis()
b.set_xlabel('Hands-on minutes saved')
letter(ax,'a')
letter(b,'b')
save(fig,'Figure_S1')
print('All publication data checks passed.')

import hashlib
def fingerprint(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if path.name=='electricity.csv':
        for row in rows:
            for key in row:
                if key not in ('city','plan'):row[key]=round(float(row[key]),5)
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()

for name,digest in read(P/'inputs/result_hashes.json').items():
    if fingerprint(O/name)!=digest:
        raise ValueError('Archived data mismatch: '+name)
print('Verified 14 archived tables.')
