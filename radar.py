"""Build a deadline-aware study plan and reproducible reports."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import date
from html import escape
from pathlib import Path


@dataclass(frozen=True)
class Task:
    id: str
    subject: str
    title: str
    due: date
    minutes: int
    priority: int


def rows(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        if reader.fieldnames != fields:
            raise ValueError(f"{path.name}: expected headers {','.join(fields)}")
        for line, row in enumerate(reader, 2):
            if None in row or any(v is None or not v.strip() for v in row.values()):
                raise ValueError(f"{path.name}:{line}: incomplete or extra fields")
            yield line, {k: v.strip() for k, v in row.items()}


def load_tasks(path):
    tasks = []
    ids = set()
    for line, row in rows(path, ["id", "subject", "title", "due", "minutes", "priority"]):
        try:
            key = row["id"]
            minutes, priority = int(row["minutes"]), int(row["priority"])
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", key) or key in ids:
                raise ValueError("invalid or duplicate task id")
            if not 1 <= minutes <= 10080 or not 1 <= priority <= 3:
                raise ValueError("minutes must be 1..10080, priority 1..3")
            tasks.append(Task(key, row["subject"], row["title"], date.fromisoformat(row["due"]),
                              minutes, priority))
            ids.add(key)
        except ValueError as exc:
            raise ValueError(f"{path.name}:{line}: {exc}") from exc
    if not tasks:
        raise ValueError(f"{path.name}: no tasks")
    return tasks


def load_capacity(path):
    capacity = {}
    for line, row in rows(path, ["day", "minutes"]):
        try:
            day, minutes = date.fromisoformat(row["day"]), int(row["minutes"])
            if day in capacity or not 0 <= minutes <= 1440:
                raise ValueError("duplicate day or capacity outside 0..1440")
            capacity[day] = minutes
        except ValueError as exc:
            raise ValueError(f"{path.name}:{line}: {exc}") from exc
    if not capacity:
        raise ValueError(f"{path.name}: no days")
    return capacity


def plan(tasks, capacity, start):
    """Allocate earliest deadlines first, clipping all work to its deadline."""
    days = {day: {"day": day.isoformat(), "capacity": cap, "blocks": []}
            for day, cap in sorted(capacity.items()) if day >= start}
    remaining = {day: value["capacity"] for day, value in days.items()}
    stops = []
    for task in sorted(tasks, key=lambda x: (x.due, -x.priority, x.id)):
        left = task.minutes
        for day in days:
            if day > task.due or not left:
                break
            used = min(left, remaining[day])
            if used:
                days[day]["blocks"].append({"id": task.id, "minutes": used})
                remaining[day] -= used
                left -= used
        if left:
            status = ("overdue" if task.due < start else
                      "outside_horizon" if not days or task.due > max(days) else "capacity")
            stops.append({"id": task.id, "minutes": left, "reason": status})
    return {"start": start.isoformat(),
            "tasks": [asdict(task) | {"due": task.due.isoformat()}
                      for task in sorted(tasks, key=lambda x: x.id)],
            "days": list(days.values()), "unplanned": stops}


def summary(report):
    """Aggregate minutes and number of tasks not fully covered."""
    need = sum(t["minutes"] for t in report["tasks"])
    left = sum(t["minutes"] for t in report["unplanned"])
    return need, need - left, left, len(report["unplanned"])


def write_csv(report, path):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["day", "task_id", "minutes"])
        for day in report["days"]:
            writer.writerows((day["day"], block["id"], block["minutes"])
                             for block in day["blocks"])


def html(report):
    need, used, left, count = summary(report)
    tasks = {t["id"]: t for t in report["tasks"]}
    subjects = sorted({t["subject"] for t in tasks.values()})
    options = "".join(f'<option value="{escape(s)}">{escape(s)}</option>' for s in subjects)
    panels = []
    for day in report["days"]:
        allocations = day["blocks"]
        planned = sum(b["minutes"] for b in allocations)
        blocks = []
        for b in allocations:
            t = tasks[b["id"]]
            blocks.append(f'<li data-subject="{escape(t["subject"])}">'
                          f'<span><small>{escape(t["subject"])}</small><br>'
                          f'<b>{escape(t["title"])}</b></span><i>{b["minutes"]} мин</i></li>')
        bars = f'<progress value="{planned}" max="{max(day["capacity"], 1)}"></progress>'
        panels.append(f'<article><div class="dayhead"><b>{day["day"]}</b>'
                      f'<small>{planned} / {day["capacity"]} мин</small></div>{bars}'
                      f'<ul>{"".join(blocks) or "<li>Нет блоков</li>"}</ul></article>')
    labels = {"overdue": "срок уже прошёл", "outside_horizon": "не хватает дней в календаре",
              "capacity": "не хватило времени к сроку"}
    risks = []
    for risk in report["unplanned"]:
        t = tasks[risk["id"]]
        risks.append(f'<li data-subject="{escape(t["subject"])}"><span>'
                     f'<small>{escape(t["subject"])} · срок {t["due"]}</small><br>'
                     f'<b>{escape(t["title"])}</b><br><small>{labels[risk["reason"]]}</small>'
                     f'</span><i>{risk["minutes"]} мин</i></li>')
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    fields = {"START": report["start"], "NEED": need, "USED": used, "LEFT": left, "COUNT": count,
              "OPTIONS": options, "DAYS": "".join(panels),
              "RISKS": "".join(risks) or "<li>Всё помещается в доступное время.</li>"}
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: str(fields[m[1]]), template)


def generate(tasks_path, capacity_path, out, start, revision):
    report = plan(load_tasks(tasks_path), load_capacity(capacity_path), start)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(html(report), encoding="utf-8", newline="\n")
    (out / "plan.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8", newline="\n")
    write_csv(report, out / "schedule.csv")
    manifest = {"revision": revision, "start": start.isoformat(),
                "inputs": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in
                           [("tasks", tasks_path), ("capacity", capacity_path)]},
                "outputs": {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
                            for name in ("report.html", "plan.json", "schedule.csv")}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
                                      newline="\n")
    need, used, left, count = summary(report)
    print(f"Requested: {need} min | Scheduled: {used} min | Unplanned: {left} min "
          f"across {count} tasks")
    print(f"Generated: {out} (HTML, CSV, JSON, SHA-256 manifest)")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, default=Path("tasks.csv"))
    parser.add_argument("--capacity", type=Path, default=Path("capacity.csv"))
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--revision", default="local")
    args = parser.parse_args(argv)
    try:
        generate(args.tasks, args.capacity, args.out, args.start, args.revision)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Input or output error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
