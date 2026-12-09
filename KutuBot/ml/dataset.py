import csv, os
from .features import FEATURES

COLS = ["setup_id", "symbol", "opened_at", "box_tf", "direction"] + FEATURES + ["label", "r"]


def append(path, row: dict):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow(row)


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [r for r in csv.DictReader(f)]
