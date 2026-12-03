"""Schedule fixed, fully expanded batch chains for one worker. Times are minutes."""
from decimal import Decimal
from itertools import combinations
import json
import sys


def minutes(value):
    value = Decimal(str(value))
    if not value.is_finite() or value < 0:
        raise ValueError("Expected non-negative minutes")
    return value


def collection_schedule(case, finished):
    """Absolute minutes on the shift calendar; each setup chain ends at culture start."""
    horizon = minutes(case.get("collectionFollowupHours", 24)) * 60
    clocks = []
    events = []
    for batch, chain in case["batches"].items():
        anchor = chain[-1]["id"]
        start = finished[anchor]["end"]
        rule = case.get("collectionRules", {}).get(batch, {})
        stop = minutes(rule["stopHours"]) * 60 if "stopHours" in rule else None
        window = min(horizon, stop) if stop is not None else horizon
        clocks.append({"batch": batch, "setupExecution": anchor, "cultureStart": start,
                       "firstDue": start + 1440 if stop is None or stop >= 1440 else None,
                       "repeatMinutes": 1440, "stop": start + stop if stop is not None else None})
        offsets = {day * 24: ["daily_collection"] for day in range(1, int(window // 1440) + 1)}
        for event in rule.get("milestones", []):
            offset = minutes(event["hours"])
            if offset * 60 <= horizon:
                offsets.setdefault(offset, []).append(event["label"])
        for offset, labels in offsets.items():
            events.append({"batch": batch, "setupExecution": anchor, "elapsedHours": offset,
                           "due": start + offset * 60, "labels": labels, "workerRole": "collection"})
    return {"followupMinutesPerBatch": horizon, "clocks": clocks,
            "events": sorted(events, key=lambda e: e["due"])}


def schedule(case):
    shifts = [(minutes(a), minutes(b)) for a, b in case["shifts"]]
    if not shifts or any(a >= b for a, b in shifts) or any(
        end > start for (_, end), (start, _) in zip(shifts, shifts[1:])
    ):
        raise ValueError("Expected ordered, disjoint work shifts")
    chains = case["batches"]
    if not chains or not all(chains.values()):
        raise ValueError("Expected nonempty batch chains")
    ids = set()
    for chain in chains.values():
        prior = set()
        for task in chain:
            if task["id"] in ids or task.get("after", {}).get("id") not in prior | {None}:
                raise ValueError("Duplicate id or invalid calendar anchor")
            ids.add(task["id"])
            prior.add(task["id"])
            minutes(task["duration"])

    positions = {batch: 0 for batch in chains}
    finished = {}
    timeline = []
    now = shifts[0][0]
    while len(finished) < len(ids):
        ready = []
        for batch, chain in chains.items():
            pos = positions[batch]
            if pos == len(chain):
                continue
            task = chain[pos]
            previous = finished[chain[pos-1]["id"]] if pos else None
            release = previous["end"] if previous else shifts[0][0]
            anchor = task.get("after")
            if anchor:
                release = max(release, finished[anchor["id"]]["end"] + minutes(anchor["min"]))
            limit = minutes(task.get("maxPause", 240))
            deadline = release + limit if previous else shifts[-1][1]
            if previous and chain[pos-1].get("checkpoint"):
                deadline = shifts[-1][1] if "maxPause" not in task else release + limit
            if anchor and "max" in anchor:
                deadline = min(deadline, finished[anchor["id"]]["end"] + minutes(anchor["max"]))
            ready.append((batch, task, release, deadline, previous))

        candidates = []
        for i, item in enumerate(ready):
            task = item[1]
            # A shared key is an explicit declaration of identical, batchable work.
            key = task.get("mergeKey")
            peers = [p for p in ready[i+1:] if key and p[1].get("mergeKey") == key
                     and minutes(p[1]["duration"]) == minutes(task["duration"])]
            for count in range(len(peers)+1):
                for others in combinations(peers, count):
                    group = (item, *others)
                    size = len(group)
                    duration = minutes(task["duration"])
                    if size > 1:
                        duration *= size * Decimal("0.9") ** (size-1)
                    for day, (opening, closing) in enumerate(shifts):
                        start = max(now, opening, *(p[2] for p in group))
                        end = start + duration
                        if end > closing or any(start > p[3] for p in group):
                            continue
                        # Do not enter a non-interruptible chain late in a shift.
                        fits = True
                        for batch, current, *_ in group:
                            needed = end
                            for successor in chains[batch][positions[batch]+1:]:
                                if current.get("checkpoint"):
                                    break
                                if not successor.get("mergeKey"):
                                    needed += minutes(successor["duration"])
                                current = successor
                            if needed > closing:
                                fits = False
                                break
                        if not fits:
                            continue
                        if any(p[4] and day != p[4]["shift"] and
                               not chains[p[0]][positions[p[0]]-1].get("checkpoint")
                               for p in group):
                            continue
                        candidates.append(((start, min(p[3] for p in group), -size, end),
                                           group, day, start, end))
                        break
        if not candidates:
            return {"status": "no_complete_plan_found", "collectionSchedule": None, "remaining": [
                t["id"] for b, chain in chains.items() for t in chain[positions[b]:]]}
        _, group, day, start, end = min(candidates, key=lambda c: c[0])
        entry = {"start": start, "end": end, "shift": day,
                 "executions": [t["id"] for _, t, *_ in group]}
        timeline.append(entry)
        for batch, task, *_ in group:
            finished[task["id"]] = entry
            positions[batch] += 1
        now = end
    occupied = sum(e["end"]-e["start"] for e in timeline)
    available = sum(max(0, min(b, now)-a) for a, b in shifts)
    original = sum(minutes(t["duration"]) for chain in chains.values() for t in chain)
    return {"status": "all_listed_executions_scheduled", "timeline": timeline,
            "collectionSchedule": collection_schedule(case, finished),
            "occupied": occupied, "idleWithinShiftsBeforeFinish": available-occupied,
            "savedByMerging": original-occupied}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as file:
        print(json.dumps(schedule(json.load(file)), default=str, indent=2))
