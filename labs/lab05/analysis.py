import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_MARKERS = ("", "—")
DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"
MIN_PAIRS = 3


class ComputationError(ArithmeticError):
    """Обчислення дало NaN або нескінченність."""


class NoValidRowsError(ValueError):
    """Після очищення не лишилося жодного придатного рядка."""


@dataclass
class AnalysisResult:
    """Усі таблиці та підсумок, підготовлені до запису."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    group_summary: pd.DataFrame
    summary: dict[str, Any]


def _to_numbers(text: pd.Series) -> pd.Series:
    """Перетворює текст із комою або крапкою на числа; помилковий текст дає NaN."""
    prepared = text.astype(str).str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(prepared, errors="coerce").astype(float)


def _valid_numbers(numbers: pd.Series) -> pd.Series:
    """Позначає скінченні невід'ємні числа."""
    return numbers.notna() & np.isfinite(numbers) & numbers.ge(0)


def clean_data(
    raw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Застосовує правила очищення й повертає (clean, rejected, quality).

    Порядок: обов'язкові поля, числа x і y, відхилення непридатних рядків,
    видалення повторів record_id із збереженням першої появи.
    """
    table = raw.reset_index(drop=True).copy()
    for column in ("record_id", "observed_at", "group", "x", "y"):
        table[column] = table[column].fillna("").astype(str).str.strip()

    dates = pd.to_datetime(table["observed_at"], format="%Y-%m-%d", errors="coerce")
    date_ok = table["observed_at"].str.fullmatch(DATE_PATTERN) & dates.notna()

    x_numbers = _to_numbers(table["x"])
    y_missing = table["y"].isin(MISSING_Y_MARKERS)
    y_numbers = _to_numbers(table["y"]).where(~y_missing)

    checks = [
        (table["record_id"].eq(""), "порожній record_id"),
        (~date_ok, "observed_at не є календарною датою YYYY-MM-DD"),
        (~table["group"].isin(GROUPS), "group не входить до group-1 – group-4"),
        (~_valid_numbers(x_numbers), "x не є скінченним невід'ємним числом"),
        (
            ~y_missing & ~_valid_numbers(y_numbers),
            "y не є скінченним невід'ємним числом або пропуском",
        ),
    ]
    reason = pd.Series("", index=table.index, dtype=object)
    for failed, message in checks:
        reason = reason.mask(reason.eq("") & failed, message)

    bad = reason.ne("")
    rejected = raw.reset_index(drop=True).loc[bad, list(raw.columns)].copy()
    rejected["reason"] = reason[bad]

    valid = table.loc[~bad].copy()
    valid["observed_at"] = dates[~bad]
    valid["x"] = x_numbers[~bad]
    valid["y"] = y_numbers[~bad]
    clean = valid.drop_duplicates(subset="record_id", keep="first")
    clean = clean.reset_index(drop=True)

    quality = {
        "raw_count": len(table),
        "rejected_count": int(bad.sum()),
        "duplicate_count": len(valid) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    total = (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )
    if quality["raw_count"] != total:
        raise ComputationError("raw_count не дорівнює rejected + duplicate + clean")
    return clean, rejected.reset_index(drop=True), quality


def summarize_groups(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Будує зведення за групами: кількості, середнє, медіана та y >= T."""
    grouped = clean.groupby("group", sort=True)
    summary = grouped.agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    summary["above_count"] = clean["y"].ge(threshold).groupby(clean["group"]).sum()
    summary = summary.reset_index().sort_values("group").reset_index(drop=True)
    summary["above_count"] = summary["above_count"].astype(int)
    return summary[
        ["group", "rows", "known_y", "missing_y", "mean_y", "median_y", "above_count"]
    ]


def numpy_summary(y: pd.Series) -> dict[str, float | None]:
    """Обчислює середнє та стандартне відхилення (ddof=0) відомих y."""
    values = y.dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise ComputationError("масив y містить нескінченні значення")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise ComputationError("середнє або стандартне відхилення не є скінченним")
    return {"mean_y": mean, "std_y": std}


def pearson(x: pd.Series, y: pd.Series) -> dict[str, Any]:
    """Обчислює коефіцієнт Пірсона за повними парами (x, y) одного рядка."""
    complete = x.notna() & y.notna()
    x_values = x[complete].to_numpy(dtype=float)
    y_values = y[complete].to_numpy(dtype=float)
    pairs = int(complete.sum())
    if pairs < MIN_PAIRS:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}
    if np.ptp(x_values) == 0 or np.ptp(y_values) == 0:
        return {"pairs": pairs, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(x_values, y_values).statistic)
    if not math.isfinite(r):
        raise ComputationError("коефіцієнт Пірсона не є скінченним")
    return {"pairs": pairs, "r": r, "status": "ok"}


def correlations(clean: pd.DataFrame) -> dict[str, Any]:
    """Повертає кореляцію для всього набору й окремо для кожної групи."""
    by_group = {
        str(group): pearson(part["x"], part["y"])
        for group, part in clean.groupby("group", sort=True)
    }
    return {"overall": pearson(clean["x"], clean["y"]), "by_group": by_group}


def analyze(raw: pd.DataFrame, threshold: float, variant: int) -> AnalysisResult:
    """Очищує первинну таблицю та обчислює всі показники звіту."""
    clean, rejected, quality = clean_data(raw)
    if clean.empty:
        raise NoValidRowsError("після очищення не лишилося придатних рядків")
    summary = {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary(clean["y"]),
        "correlation": correlations(clean),
    }
    return AnalysisResult(
        clean=clean,
        rejected=rejected,
        group_summary=summarize_groups(clean, threshold),
        summary=summary,
    )
