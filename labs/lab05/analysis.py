"""Очищення, зведення, обчислення (завдання 2-4)."""

from __future__ import annotations

import math
import re
from datetime import date, datetime

import numpy as np
import pandas as pd
from scipy import stats

CLEAN_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]
VALID_GROUPS = {"group-1", "group-2", "group-3", "group-4"}


class CalculationError(Exception):
    """Помилка обчислення (NaN / нескінченність)."""


class NoCleanRowsError(Exception):
    """Після очищення не залишилось придатних рядків."""


_NUMBER_RE = re.compile(r"[+-]?(\d+([.,]\d*)?|[.,]\d+)")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MISSING_Y = {"", "—"}


def _to_number(text: str) -> float | None:
    """Текст -> число (кома або крапка). None, якщо текст не є числом."""
    text = text.strip()
    if not _NUMBER_RE.fullmatch(text):
        return None
    value = float(text.replace(",", "."))
    return value if math.isfinite(value) else None


def _parse_date(text: str) -> date | None:
    if not _DATE_RE.fullmatch(text):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def _check_row(row) -> tuple[dict | None, str | None]:
    """Повертає (значення, None) для придатного рядка або (None, причина)."""
    record_id = str(row["record_id"]).strip()
    if not record_id:
        return None, "порожній record_id"
    observed = _parse_date(str(row["observed_at"]).strip())
    if observed is None:
        return None, "неправильна дата observed_at"
    group = str(row["group"]).strip()
    if group not in VALID_GROUPS:
        return None, "неправильна група"

    x = _to_number(str(row["x"]))
    if x is None:
        return None, "x не є числом"
    if x < 0:
        return None, "x від'ємне"

    y_text = str(row["y"]).strip()
    y = math.nan
    if y_text not in _MISSING_Y:
        y = _to_number(y_text)
        if y is None:
            return None, "y не є числом"
        if y < 0:
            return None, "y від'ємне"

    return {
        "record_id": record_id,
        "observed_at": observed,
        "group": group,
        "x": x,
        "y": y,
    }, None


def clean_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Повертає (clean, rejected, quality)."""
    valid_rows: list[dict] = []
    rejected_rows: list[dict] = []
    for _, row in raw.iterrows():
        values, reason = _check_row(row)
        if reason is not None:
            rejected_rows.append({**row.to_dict(), "reason": reason})
        else:
            valid_rows.append(
                {
                    "source_file": row["source_file"],
                    "card_index": int(row["card_index"]),
                    **values,
                }
            )

    rejected = pd.DataFrame(rejected_rows, columns=[*raw.columns, "reason"])
    valid = pd.DataFrame(valid_rows, columns=CLEAN_COLUMNS)
    clean = valid.drop_duplicates(subset="record_id", keep="first")
    clean = clean.reset_index(drop=True)
    clean["x"] = clean["x"].astype(float)
    clean["y"] = clean["y"].astype(float)

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": len(valid) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    if quality["raw_count"] != (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    ):
        raise CalculationError("raw_count != rejected + duplicate + clean")
    return clean, rejected, quality


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """group, rows, known_y, missing_y, mean_y, median_y, above_count."""
    rows = []
    for group, part in clean.groupby("group", sort=True):
        known = part["y"].dropna().to_numpy(dtype=float)
        rows.append(
            {
                "group": group,
                "rows": len(part),
                "known_y": len(known),
                "missing_y": len(part) - len(known),
                "mean_y": float(np.mean(known)) if len(known) else None,
                "median_y": float(np.median(known)) if len(known) else None,
                "above_count": int(np.sum(known >= threshold)),
            }
        )
    columns = [
        "group",
        "rows",
        "known_y",
        "missing_y",
        "mean_y",
        "median_y",
        "above_count",
    ]
    return pd.DataFrame(rows, columns=columns)


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """mean_y та std_y (ddof=0) для всіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise CalculationError("середнє або стандартне відхилення не є скінченним")
    return {"mean_y": mean, "std_y": std}


def correlation(x, y) -> dict:
    """{"pairs": int, "r": float | None, "status": str}."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = ~(np.isnan(x) | np.isnan(y))  # повні пари однією маскою
    x, y = x[mask], y[mask]
    pairs = int(x.size)
    if pairs < 3:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}
    if np.all(x == x[0]) or np.all(y == y[0]):
        return {"pairs": pairs, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(x, y).statistic)
    if not math.isfinite(r):
        raise CalculationError("коефіцієнт кореляції не є скінченним")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlations(clean: pd.DataFrame) -> dict:
    """{"overall": ..., "by_group": {...}}."""
    by_group = {}
    for group, part in clean.groupby("group", sort=True):
        by_group[group] = correlation(part["x"], part["y"])
    return {"overall": correlation(clean["x"], clean["y"]), "by_group": by_group}


def analyze(raw: pd.DataFrame, variant: int, threshold: float) -> dict:
    """Повний аналіз без запису файлів.

    Повертає clean, rejected, group_summary та summary (для summary.json).
    """
    clean, rejected, quality = clean_data(raw)
    if clean.empty:
        raise NoCleanRowsError("немає придатних рядків після очищення")
    summary = {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary(clean),
        "correlation": correlations(clean),
    }
    return {
        "clean": clean,
        "rejected": rejected,
        "group_summary": group_summary(clean, threshold),
        "summary": summary,
    }