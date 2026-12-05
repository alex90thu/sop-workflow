from decimal import Decimal
import unittest

if __package__:
    from .single_worker import schedule
else:
    from single_worker import schedule


class SingleWorkerTests(unittest.TestCase):
    def test_fill_wait(self):
        a = [{"id": "A1", "duration": 10}, {"id": "A2", "duration": 5,
             "after": {"id": "A1", "min": 30, "max": 30}}]
        plan = schedule({"shifts": [[0, 60]], "batches": {
            "A": a, "B": [{"id": "B1", "duration": 20}]}})
        self.assertEqual([t["executions"] for t in plan["timeline"]], [["A1"], ["B1"], ["A2"]])
        self.assertEqual(plan["idleWithinShiftsBeforeFinish"], 10)

    def test_merge_and_branch(self):
        for n, expected in [(2, "18"), (3, "24.3")]:
            batches = {str(i): [{"id": f"{i}a", "duration": 10, "mergeKey": "unit-x"},
                                {"id": f"{i}b", "duration": 5}] for i in range(n)}
            plan = schedule({"shifts": [[0, 60]], "batches": batches})
            self.assertEqual(plan["timeline"][0]["end"], Decimal(expected))
            self.assertEqual(len(plan["timeline"]), n + 1)

    def test_pause_and_overnight(self):
        for gap, checkpoint, ok in [(240, False, True), (241, False, False),
                                    (1440, False, False), (1440, True, True)]:
            shifts = [[0, 10], [gap+10, gap+20]]
            tasks = [{"id": "a", "duration": 10, "checkpoint": checkpoint},
                     {"id": "b", "duration": 5}]
            batches = {"A": tasks}
            if gap != 1440:
                tasks[0]["checkpoint"] = True
                tasks[1]["maxPause"] = 240
            result = schedule({"shifts": shifts, "batches": batches})
            self.assertEqual("timeline" in result, ok)
