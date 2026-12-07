from pathlib import Path
from typing import Any

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"
CVE_ID = "CVE-2099-10001"


def make_metric(
    score: Any = 9.8,
    integrity: Any = "HIGH",
    metric_type: str = "Primary",
    source: str = "nvd@nist.gov",
) -> dict[str, Any]:
    """Створює новий елемент cvssMetricV31 для тестів."""
    return {
        "source": source,
        "type": metric_type,
        "cvssData": {
            "version": "3.1",
            "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            "baseScore": score,
            "attackVector": "NETWORK",
            "integrityImpact": integrity,
        },
    }


def make_payload(
    metrics: Any = None, status: Any = "Analyzed", cve_id: str = CVE_ID
) -> dict[str, Any]:
    """Створює нову синтетичну відповідь NVD з одним записом.

    metrics=None означає одну оцінку Primary 9.8 з integrityImpact=HIGH.
    """
    cve: dict[str, Any] = {
        "id": cve_id,
        "vulnStatus": status,
        "descriptions": [{"lang": "en", "value": "Test vulnerability."}],
        "metrics": {"cvssMetricV31": [make_metric()] if metrics is None else metrics},
    }
    return {"vulnerabilities": [{"cve": cve}]}
