from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StudentVariant:
    student_id: str
    suffix: str
    tens_digit: int
    ones_digit: int
    d1: int
    d2: int
    boundary_style: str
    spatial_style: str


BOUNDARY_STYLES = {
    0: "angular",
    1: "curvilinear",
    2: "hybrid",
}

SPATIAL_STYLES = {
    0: "clustered",
    1: "dispersed",
    2: "chain-linked",
}


def normalize_student_id(student_id: str | int) -> str:
    sid = str(student_id).strip()
    if not sid.isdigit():
        raise ValueError(f"student_id must contain digits only, got {student_id!r}")
    if len(sid) < 2:
        raise ValueError("student_id must contain at least two digits")
    return sid


def variant_from_student_id(student_id: str | int) -> StudentVariant:
    sid = normalize_student_id(student_id)
    suffix = sid[-2:]
    tens = int(suffix[0])
    ones = int(suffix[1])
    d1 = tens % 3
    d2 = ones % 3
    return StudentVariant(
        student_id=sid,
        suffix=suffix,
        tens_digit=tens,
        ones_digit=ones,
        d1=d1,
        d2=d2,
        boundary_style=BOUNDARY_STYLES[d1],
        spatial_style=SPATIAL_STYLES[d2],
    )


def representative_student_id(d1: int, d2: int, prefix: str = "500450") -> str:
    if d1 not in BOUNDARY_STYLES or d2 not in SPATIAL_STYLES:
        raise ValueError("d1 and d2 must be in {0, 1, 2}")
    return f"{prefix}{d1}{d2}"

