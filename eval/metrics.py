"""
Pure metric helpers for eval/run_eval.py — no I/O, no LLM, so they're unit-tested
directly in tests/test_eval.py.
"""
from __future__ import annotations

from typing import Iterable, Optional

NONE_LABEL = "(none)"  # the loop never produced a classification for this email


def confusion_matrix(pairs: Iterable[tuple[str, Optional[str]]], labels: list[str]) -> dict[str, dict[str, int]]:
    """pairs = (expected, predicted). Returns matrix[expected][predicted] = count.
    Predicted labels outside `labels` (including None) land in NONE_LABEL."""
    cols = labels + [NONE_LABEL]
    m = {exp: {pred: 0 for pred in cols} for exp in labels}
    for exp, pred in pairs:
        m[exp][pred if pred in labels else NONE_LABEL] += 1
    return m


def per_class_report(matrix: dict[str, dict[str, int]]) -> dict[str, dict[str, float]]:
    """Precision / recall / F1 / support per row label."""
    labels = list(matrix)
    out = {}
    for lab in labels:
        tp = matrix[lab][lab]
        support = sum(matrix[lab].values())
        predicted = sum(matrix[row][lab] for row in labels)
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[lab] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    return out


def accuracy(matrix: dict[str, dict[str, int]]) -> tuple[int, int]:
    correct = sum(matrix[lab][lab] for lab in matrix)
    total = sum(sum(row.values()) for row in matrix.values())
    return correct, total


def binary_report(pairs: Iterable[tuple[bool, bool]]) -> dict[str, float]:
    """pairs = (expected, predicted) with True = positive (escalate)."""
    tp = fp = fn = tn = 0
    for exp, pred in pairs:
        if exp and pred:
            tp += 1
        elif pred:
            fp += 1
        elif exp:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1}


def matrix_markdown(matrix: dict[str, dict[str, int]]) -> str:
    """Rows = expected, columns = predicted. Drops the (none) column if it's all zero."""
    labels = list(matrix)
    cols = list(next(iter(matrix.values())))
    if all(matrix[r][NONE_LABEL] == 0 for r in labels):
        cols = [c for c in cols if c != NONE_LABEL]
    head = "| expected \\ predicted | " + " | ".join(cols) + " |"
    sep = "|---|" + "---:|" * len(cols)
    rows = []
    for r in labels:
        cells = [f"**{matrix[r][c]}**" if c == r else str(matrix[r][c]) for c in cols]
        rows.append(f"| {r} | " + " | ".join(cells) + " |")
    return "\n".join([head, sep, *rows])
