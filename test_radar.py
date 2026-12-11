import csv
import hashlib
import itertools
import json
import random
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from radar import Task, html, load_capacity, load_tasks, plan, summary

ROOT = Path(__file__).parent
START = date(2026, 12, 13)
NEXT = START + timedelta(days=1)


class PlannerTests(unittest.TestCase):
    def test_deadline_and_priority(self):
        tasks = [Task("later", "s", "l", NEXT, 3, 3),
                 Task("urgent", "s", "o", START, 2, 1),
                 Task("urgent2", "s", "t", START, 1, 3)]
        result = plan(tasks, {NEXT: 5, START: 2}, START)
        self.assertEqual(result["days"][0]["blocks"],
                         [{"id": "urgent2", "minutes": 1}, {"id": "urgent", "minutes": 1}])
        self.assertEqual(result["unplanned"], [{"id": "urgent", "minutes": 1,
                                               "reason": "capacity"}])

    def test_split_over_days(self):
        result = plan([Task("task", "s", "Title", NEXT, 9, 1)], {START: 3, NEXT: 7}, START)
        self.assertEqual([d["blocks"][0]["minutes"] for d in result["days"]], [3, 6])
        self.assertEqual(summary(result), (9, 9, 0, 0))

    def test_overdue_and_horizon(self):
        previous = START - timedelta(days=1)
        tasks = [Task("old", "s", "Old", previous, 4, 1), Task("future", "s", "New", NEXT, 5, 1)]
        result = plan(tasks, {previous: 200, START: 0}, START)
        self.assertEqual([row["reason"] for row in result["unplanned"]],
                         ["overdue", "outside_horizon"])

    def test_empty_horizon(self):
        result = plan([Task("t", "s", "title", START, 2, 1)],
                      {START - timedelta(days=1): 80}, START)
        self.assertEqual(result["days"], [])
        self.assertEqual(summary(result), (2, 0, 2, 1))

    def test_seeded_invariants_and_optimality_on_small_instances(self):
        rng = random.Random(147)
        for scenario in range(120):
            days = [START + timedelta(days=i) for i in range(3)]
            tasks = [Task(str(i), "s", "t", rng.choice(days), rng.randint(1, 2), 1)
                     for i in range(3)]
            capacities = {day: rng.randint(0, 2) for day in days}
            with self.subTest(scenario=scenario):
                result = plan(tasks, capacities, START)
                used = Counter()
                for day in result["days"]:
                    self.assertLessEqual(sum(b["minutes"] for b in day["blocks"]), day["capacity"])
                    for block in day["blocks"]:
                        self.assertLessEqual(date.fromisoformat(day["day"]),
                                             tasks[int(block["id"])].due)
                        used[block["id"]] += block["minutes"]
                left = {r["id"]: r["minutes"] for r in result["unplanned"]}
                for task in tasks:
                    self.assertEqual(used[task.id] + left.get(task.id, 0), task.minutes)
                units = [task for task in tasks for _ in range(task.minutes)]
                choices = [[None] + [day for day in days if day <= t.due] for t in units]
                best = max(sum(day is not None for day in sequence)
                           for sequence in itertools.product(*choices)
                           if all(sequence.count(day) <= capacities[day] for day in days))
                self.assertEqual(sum(used.values()), best)

    def test_report_escapes_labels_and_keeps_placeholder_literals(self):
        unsafe = '<em class="x">{{NEED}}</em>'
        value = plan([Task("t", unsafe, unsafe, START, 2, 1)], {START: 2}, START)
        page = html(value)
        self.assertNotIn(unsafe, page)
        self.assertIn("&lt;em", page)
        self.assertIn("{{NEED}}", page)


class ContractTests(unittest.TestCase):
    def test_invalid_csv_has_line_number(self):
        cases = [
            (load_tasks, "id,subject,title,due,minutes,priority\nx,s,t,2026-12-13,-1,2\n"),
            (load_tasks, "id,subject,title,due,minutes,priority\nx,s,t,2026-12-13,1,2,x\n"),
            (load_capacity, "day,minutes\n2026-12-13,1441\n"),
        ]
        for loader, content in cases:
            with self.subTest(loader=loader.__name__, content=content):
                with tempfile.TemporaryDirectory() as work:
                    file = Path(work) / "bad.csv"
                    file.write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "bad.csv:2"):
                        loader(file)

    def test_cli_build_is_deterministic_and_outputs_reconcile(self):
        with tempfile.TemporaryDirectory() as work:
            runs = [Path(work) / str(i) for i in range(2)]
            for output in runs:
                process = subprocess.run([sys.executable, "radar.py", "--start", str(START),
                                          "--out", str(output), "--revision", "test"],
                                         cwd=ROOT, check=True, capture_output=True, text=True)
                self.assertIn("Unplanned: 165", process.stdout)
            self.assertEqual({p.name for p in runs[0].iterdir()},
                             {"report.html", "schedule.csv", "plan.json", "manifest.json"})
            manifest = json.loads((runs[0] / "manifest.json").read_text())
            self.assertEqual(manifest["revision"], "test")
            for file in runs[0].iterdir():
                self.assertEqual(file.read_bytes(), (runs[1] / file.name).read_bytes())
            for name, digest in manifest["outputs"].items():
                self.assertEqual(hashlib.sha256((runs[0] / name).read_bytes()).hexdigest(), digest)
            report = json.loads((runs[0] / "plan.json").read_text(encoding="utf-8"))
            with (runs[0] / "schedule.csv").open(newline="", encoding="utf-8") as file:
                total_csv = sum(int(row["minutes"]) for row in csv.DictReader(file))
            self.assertEqual(total_csv, summary(report)[1])
            self.assertEqual(total_csv, 555)

    def test_cli_returns_nonzero_with_diagnostic(self):
        process = subprocess.run([sys.executable, "radar.py", "--start", str(START),
                                  "--tasks", "missing-input.csv"],
                                 cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(process.returncode, 2)
        self.assertIn("missing-input.csv", process.stderr)


if __name__ == "__main__":
    unittest.main()
