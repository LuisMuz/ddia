"""Shared helpers for API tests. Quiz fixture per section i (1, 2), question numbers 4(i-1)+k:
k=1 single (answer 1), k=2 scenario with options (answer 0), k=3 true_false (true), k=4 open scenario (self-graded).
"""

from __future__ import annotations

from typing import Any


def answers(sections: tuple[int, ...] = (1, 2), correct: bool = True) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in sections:
        base = 4 * (i - 1)
        out += [
            {"question_id": f"ch01.q{base + 1:02d}", "response": 1 if correct else 0},
            {"question_id": f"ch01.q{base + 2:02d}", "response": 0 if correct else 1},
            {"question_id": f"ch01.q{base + 3:02d}", "response": correct},
            {
                "question_id": f"ch01.q{base + 4:02d}",
                "response": "my answer",
                "self_grade": "correct" if correct else "wrong",
            },
        ]
    return out
