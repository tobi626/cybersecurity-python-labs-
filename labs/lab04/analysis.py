import math
from typing import Any

CVSS_FIELD_VALUES: dict[str, tuple[str, ...]] = {
    "attackVector": ("NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"),
    "attackComplexity": ("LOW", "HIGH"),
    "privilegesRequired": ("NONE", "LOW", "HIGH"),
    "userInteraction": ("NONE", "REQUIRED"),
    "scope": ("UNCHANGED", "CHANGED"),
    "confidentialityImpact": ("NONE", "LOW", "HIGH"),
    "integrityImpact": ("NONE", "LOW", "HIGH"),
    "availabilityImpact": ("NONE", "LOW", "HIGH"),
}

VARIANT_RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}

REJECTED_STATUS = "Rejected"
CVSS_VERSION = "3.1"


class NVDDataError(ValueError):
    """Відповідь NVD порушує очікуваний контракт даних."""


def _optional_string(container: dict[str, Any], key: str, where: str) -> str | None:
    """Повертає None для відсутнього поля або непорожній рядок для наявного."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise NVDDataError(f"{where}.{key} має бути непорожнім рядком")
    return value


def _english_description(cve: dict[str, Any]) -> str | None:
    """Повертає перший непорожній опис англійською або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise NVDDataError("cve.descriptions має бути списком")
    found = None
    for item in descriptions:
        if not isinstance(item, dict):
            raise NVDDataError("Елемент cve.descriptions має бути об'єктом")
        lang, value = item.get("lang"), item.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise NVDDataError("Опис має містити рядки lang і value")
        if found is None and lang == "en" and value.strip():
            found = value
    return found


def _check_score(score: Any) -> float:
    """Перевіряє baseScore: скінченне число 0–10, не bool і не рядок."""
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise NVDDataError("cvssData.baseScore має бути числом")
    if not math.isfinite(score) or not 0 <= score <= 10:
        raise NVDDataError("cvssData.baseScore має бути скінченним числом від 0 до 10")
    return float(score)


def _select_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Вибирає оцінку CVSS v3.1 і повертає її перевірені поля або None."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise NVDDataError("cve.metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    if not isinstance(items, list):
        raise NVDDataError("metrics.cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        raise NVDDataError("Елементи metrics.cvssMetricV31 мають бути об'єктами")

    selected = next((item for item in items if item.get("type") == "Primary"), items[0])
    cvss_data = selected.get("cvssData")
    if not isinstance(cvss_data, dict):
        raise NVDDataError("cvssData вибраної оцінки має бути об'єктом")

    version = _optional_string(cvss_data, "version", "cvssData")
    if version is not None and version != CVSS_VERSION:
        raise NVDDataError(f"cvssData.version має дорівнювати {CVSS_VERSION!r}")
    return {
        "score": _check_score(cvss_data.get("baseScore")),
        "source": _optional_string(selected, "source", "cvssMetricV31"),
        "version": version,
        "vector": _optional_string(cvss_data, "vectorString", "cvssData"),
        "cvss_data": dict(cvss_data),
    }


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевіряє відповідь NVD і повертає внутрішній запис або None.

    None означає, що пошук повернув порожній список vulnerabilities.
    Внутрішній запис — словник:

    - ``cve_id`` (str): ідентифікатор із відповіді;
    - ``vuln_status`` (str | None): статус NVD;
    - ``description`` (str | None): перший непорожній опис англійською;
    - ``metric`` (dict | None): вибрана оцінка CVSS v3.1 або None, якщо її
      немає чи статус Rejected/відсутній. Містить ``score`` (float),
      ``source``, ``version``, ``vector`` (str | None) і ``cvss_data`` —
      копію cvssData для перевірки поля варіанта.

    Порушення контракту даних піднімає ValueError. payload не змінюється.
    """
    if not isinstance(payload, dict):
        raise NVDDataError("Відповідь має бути JSON-об'єктом")
    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, list):
        raise NVDDataError("Відповідь має містити список vulnerabilities")
    if not vulnerabilities:
        return None
    if len(vulnerabilities) > 1:
        raise NVDDataError("Для одного cveId очікується не більше одного запису")

    item = vulnerabilities[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise NVDDataError("Елемент vulnerabilities має містити об'єкт cve")
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise NVDDataError("cve.id не збігається із запитаним ідентифікатором")

    status = _optional_string(cve, "vulnStatus", "cve")
    record: dict[str, Any] = {
        "cve_id": cve_id,
        "vuln_status": status,
        "description": _english_description(cve),
        "metric": None,
    }
    if status is not None and status != REJECTED_STATUS:
        record["metric"] = _select_metric(cve)
    return record


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта до запису й повертає словник звіту.

    Правило: score >= T і cvssData[field] == expected у тій самій вибраній
    оцінці. Недопустиме значення поля варіанта або номер варіанта піднімає
    ValueError.
    """
    if (
        isinstance(variant, bool)
        or not isinstance(variant, int)
        or variant not in VARIANT_RULES
    ):
        raise NVDDataError("Номер варіанта має бути цілим числом від 1 до 15")
    threshold, field, expected = VARIANT_RULES[variant]
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    if record["vuln_status"] == REJECTED_STATUS:
        report["decision"] = "rejected"
        return report

    metric = record["metric"]
    if record["vuln_status"] is None or metric is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = metric["version"]
    report["score"] = metric["score"]
    report["score_source"] = metric["source"]
    report["vector"] = metric["vector"]

    cvss_data = metric["cvss_data"]
    if field not in cvss_data:
        report["decision"] = "insufficient_data"
        return report
    observed = cvss_data[field]
    if observed not in CVSS_FIELD_VALUES[field]:
        raise NVDDataError(f"cvssData.{field} має недопустиме значення")

    report["observed"] = observed
    matched = metric["score"] >= threshold and observed == expected
    report["decision"] = "review" if matched else "other"
    return report
