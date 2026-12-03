import argparse, csv, json, sys, itertools, re, time, os
from collections import Counter, deque
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = Path(os.environ.get('SATO_OUTPUT', HERE / 'results'))
OUT.mkdir(parents=True, exist_ok=True)
REG = HERE / 'registry.csv'

def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf8')

def table(name, rows):
    with (OUT / name).open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
p = argparse.ArgumentParser()
p.add_argument('model', choices=['deepseek-chat', 'deepseek-reasoner', 'qwen3.8-27b'])
p.add_argument('--mix', nargs=3, type=int, default=[3, 1, 7])
p.add_argument('--replay', action='store_true', help='Replay recorded model selections offline')
args = p.parse_args()
if min(args.mix) < 0:
    p.error('Batch counts must be nonnegative')
model = args.model
with REG.open(encoding='utf-8-sig') as registry:
    rows = list(csv.DictReader(registry))
groups = {}
for code, base, end in zip('ABC', ['BASE-01', 'BASE-02', 'BASE-03'], [1008, 6006, 3010]):
    groups[code] = sorted([r for r in rows if r['base'] == base and int(r['taskID']) <= end], key=lambda r: int(r['sequence']))
if groups['C'][13]['overnight_after'] != 'True':
    raise ValueError('Missing reviewed overnight checkpoint')
parts = {**groups, 'H': groups['C'][:14], 'T': groups['C'][14:]}

def minutes(tokens, k):
    return sum((int(r[k]) for t in tokens for r in parts[t]))
counts = dict(zip('ABC', args.mix))
menu = {}
if sum((minutes(k, 'labor_min') * v for k, v in counts.items())) > 2400:
    raise ValueError('Weekly labor exceeds capacity')
bounds = [range(min(counts['C' if k in 'TH' else k], 540 // minutes(k, 'duration_min')) + 1) for k in 'TABCH']
for t, a, b, c, h in itertools.product(*bounds):
    tokens = 'T' * t + 'A' * a + 'B' * b + 'C' * c + 'H' * h
    if c + h + t <= counts['C'] and 420 <= minutes(tokens, 'labor_min') <= 540 and (minutes(tokens, 'duration_min') <= 540):
        menu[len(menu) + 1] = tokens
if not menu:
    raise ValueError('No admissible shift for this mix')
catalog = {k: [dict(pos=i, unit=r['unitID'], elapsed=int(r['duration_min']), labor=int(r['labor_min'])) for i, r in enumerate(g, 1)] for k, g in groups.items()}
payload = dict(demand=counts, registry=str(REG.relative_to(ROOT)), nodes=catalog, checkpoint='C after position 14', day_patterns=menu)
messages = [dict(role='system', content=(HERE / 'AGENT.md').read_text(encoding='utf-8-sig')), dict(role='user', content=json.dumps(payload))]
if args.replay:
    if args.mix != [3, 1, 7]:
        p.error('Recorded decisions apply only to the published case')
    recorded = iter(json.loads((HERE / 'decisions.json').read_text())[model])
else:
    cfg = {'base_url': os.environ['SATO_BASE_URL'], 'api_key': os.environ['SATO_API_KEY']}

def call():
    if args.replay:
        return {'choices': [{'message': {'content': json.dumps({'pick': next(recorded)})}}]}
    options = {'reasoning_effort': 'low', 'stream': True, 'stream_options': {'include_usage': True}} if model == 'deepseek-reasoner' else {}
    req = Request(cfg['base_url'].rstrip('/') + '/chat/completions', data=json.dumps(dict(model=model, messages=messages, max_tokens=16000 if model == 'deepseek-reasoner' else 3500, **options)).encode(), headers={'Authorization': 'Bearer ' + cfg['api_key'], 'Content-Type': 'application/json'})
    for attempt in range(4):
        try:
            with urlopen(req, timeout=600) as f:
                if not options.get('stream'):
                    return json.load(f)
                parts = []
                usage = {}
                finish = None
                chunks = 0
                for line in f:
                    if not line.startswith(b'data:'):
                        continue
                    data = line[5:].strip()
                    if data == b'[DONE]':
                        break
                    event = json.loads(data)
                    usage = event.get('usage') or usage
                    for choice in event.get('choices', []):
                        finish = choice.get('finish_reason') or finish
                        delta = choice.get('delta') or {}
                        parts.append(delta.get('content') or '')
                        chunks += 1
                        if chunks % 1000 == 0:
                            print(f'{model}: received {chunks} stream updates', flush=True)
                if not finish:
                    raise ValueError('Incomplete API stream')
                return {'choices':[{'finish_reason':finish, 'message':{'content':''.join(parts)}}], 'usage':usage}
        except (HTTPError, TimeoutError) as ex:
            if isinstance(ex, HTTPError) and ex.code not in (429, 502, 503, 504) or attempt == 3:
                raise
            print(f'Retrying after {type(ex).__name__}', flush=True)
            time.sleep(60)

def validate(ids):
    if not isinstance(ids, list) or len(ids) != 5 or (not all((type(i) == int and i in menu for i in ids))):
        raise ValueError('Need five legal integer pattern IDs.')
    days = [menu[i] for i in ids]
    total = Counter(''.join(days))
    errors = []
    pending = 0
    for d, day in enumerate(days, 1):
        if day.count('T') != pending:
            errors.append(f'Day {d}: needs {pending} tails.')
        pending = day.count('H')
    if pending or not total['H']:
        errors.append('End with zero pending tails and use at least one split.')
    got = [total['A'], total['B'], total['C'] + total['H']]
    if got != args.mix:
        errors.append(f'Counts were {got}; need {args.mix}.')
    if errors:
        raise ValueError(' '.join(errors))
    return days

def viable_options():
    from functools import lru_cache

    @lru_cache(None)
    def ok(n, a, b, c, t, split):
        if n == 0:
            return (a, b, c, t) == (0, 0, 0, 0) and split
        return any((ok(*state) for _, state in choices(n, a, b, c, t, split)))

    def choices(n, a, b, c, t, split):
        for i, s in menu.items():
            aa = a - s.count('A')
            bb = b - s.count('B')
            cc = c - s.count('C') - s.count('H')
            if min(aa, bb, cc) >= 0 and s.count('T') == t:
                yield (i, (n - 1, aa, bb, cc, s.count('H'), split or 'H' in s))
    state = (5, *args.mix, 0, False)
    selected = []
    while state[0]:
        options = {i: st for i, st in choices(*state) if ok(*st)}
        if not options:
            raise ValueError('No complete schedule under these constraints.')
        metrics = {i: [menu[i].count('H'), minutes(menu[i],'labor_min'), minutes(menu[i],'duration_min')] for i in options}
        prompt = 'The search has already checked all future shifts. Make a local preference choice only; a weekly proof is unnecessary. Candidate metrics [new overnight splits, hands-on minutes, elapsed minutes]: ' + json.dumps(metrics) + '. Choose the next shift only. These pattern IDs preserve a feasible continuation: ' + json.dumps({i: menu[i] for i in options}) + '. Reply only with {"pick":integer}.'
        messages.append(dict(role='user', content=prompt))
        for retry in range(3):
            print(f'{model}: requesting shift {6-state[0]}, attempt {retry+1}', flush=True)
            answer = call()
            raw = answer['choices'][0]['message']['content'] or ''
            history.append(dict(request=list(messages), response=answer))
            if not args.replay:
                write(model + '-trace.json', history)
            messages.append(dict(role='assistant', content=raw))
            try:
                pick = json.loads(re.sub('^\\s*```(?:json)?\\s*|\\s*```\\s*$', '', raw.strip()))['pick']
                if type(pick) != int or pick not in options:
                    raise ValueError()
                break
            except (KeyError, ValueError, TypeError):
                messages.append(dict(role='user', content=prompt))
        else:
            raise RuntimeError('No valid shift selection.')
        selected.append(pick)
        state = options[pick]
    return validate(selected)
history = []
days = viable_options()
attempt = len(history)
line = []
serial = Counter()
pending = deque()
chains = {}
finished = {}
schedule = []
for d, s in enumerate(days):
    offset = 0
    for tok in s:
        k = 'C' if tok in 'HT' else tok
        if tok == 'T':
            batch = pending.popleft()
        else:
            serial[k] += 1
            batch = f'{k}{serial[k]}'
            if tok == 'H':
                pending.append(batch)
        start = offset
        for r in parts[tok]:
            stop = offset + int(r['duration_min'])
            eid = batch + '-' + r['sequence']
            if eid in finished:
                raise ValueError('Duplicate node execution: ' + eid)
            line.append(dict(day=d + 1, batch=batch, segment=tok, node_position=r['sequence'], unit_id=r['unitID'], task_id=r['taskID'], start_min=offset, end_min=stop, labor_min=r['labor_min'], execution_id=eid))
            chains.setdefault(batch, []).append(dict(id=eid))
            finished[eid] = dict(end=1440 * d + offset + int(r['duration_min']))
            offset = stop
        schedule.append(dict(day=d + 1, batch=batch, token=tok, start=start, end=offset))
if serial != counts or pending:
    raise ValueError('Incomplete batch counts or pending handover')
for batch, chain in chains.items():
    if [x['id'] for x in chain] != [batch + '-' + r['sequence'] for r in groups[batch[0]]]:
        raise ValueError('Incomplete or out-of-order node chain for ' + batch)
for day in range(1, 6):
    daily = [r for r in line if r['day'] == day]
    elapsed = 0
    for row in daily:
        if row['start_min'] != elapsed or row['end_min'] < elapsed:
            raise ValueError('Invalid execution interval')
        elapsed = row['end_min']
    if elapsed > 540 or not 420 <= sum((int(r['labor_min']) for r in daily)) <= 540:
        raise ValueError('Invalid shift length')
if sum((int(r['labor_min']) for r in line)) > 2400:
    raise ValueError('Weekly labor exceeds capacity')
table(model + '-nodes.csv', line)
sys.path.insert(0, str(ROOT / 'scheduler'))
from single_worker import collection_schedule
rules = [dict(stopHours=58, milestones=[dict(hours=58, label='culture endpoint')]), dict(stopHours=168, milestones=[dict(hours=168, label='harvest')]), dict(milestones=[dict(hours=h, label='SOP record') for h in [120, 240]])]
events = collection_schedule(dict(batches=chains, collectionRules={b: rules['ABC'.index(b[0])] for b in chains}, collectionFollowupHours=240), finished)['events']
for e in events:
    absolute = e['due'] + 480
    e['day_from_monday'] = 1 + absolute // 1440
    e['time'] = f'{absolute % 1440 // 60:02}:{absolute % 60:02}'
table(model + '-collections.csv', events)
write(model + '-plan.json', dict(days=days, attempts=attempt, guided_shift_choices=True, segments=schedule, labor=[minutes(s, 'labor_min') for s in days], elapsed=[minutes(s, 'duration_min') for s in days], nodes=len(line)))
print(model, days, attempt, flush=True)
