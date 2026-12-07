import copy
import json
import math

import pytest

from labs.lab04 import analysis
from labs.lab04.tests.factories import CVE_ID, make_metric, make_payload

VARIANT = 6
RULE = {"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"}


def decide(payload, variant=VARIANT):
    record = analysis.extract_record(payload, CVE_ID)
    return analysis.build_report(record, CVE_ID, variant)


@pytest.mark.parametrize(
    "score, integrity, expected",
    [
        (6.9, "HIGH", "other"),
        (7.0, "HIGH", "review"),
        (7.1, "HIGH", "review"),
        (10, "HIGH", "review"),
        (9.8, "LOW", "other"),
        (9.8, "NONE", "other"),
        (0, "HIGH", "other"),
    ],
)
def test_rule_decision(score, integrity, expected):
    payload = make_payload([make_metric(score=score, integrity=integrity)])
    report = decide(payload)
    assert report["decision"] == expected
    assert report["observed"] == integrity
    assert report["score"] == score


def test_threshold_equality_is_review():
    """Окремий тест межі: заміна >= на > у правилі має його зламати."""
    payload = make_payload([make_metric(score=7.0)])
    assert decide(payload)["decision"] == "review"


def test_full_report_for_review():
    assert decide(make_payload()) == {
        "cve_id": CVE_ID,
        "variant": 6,
        "description": "Test vulnerability.",
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 9.8,
        "score_source": "nvd@nist.gov",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "rule": RULE,
        "observed": "HIGH",
        "decision": "review",
    }


def test_sample_file_gives_review(sample_path):
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    report = decide(payload)
    assert report["decision"] == "review"
    assert report["description"] == "Synthetic vulnerability for offline API testing."
    assert report["score"] == 9.8


@pytest.mark.parametrize("variant", [8, 9, 15])
def test_sample_file_gives_other_for_variants_8_to_15(sample_path, variant):
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    assert decide(payload, variant)["decision"] == "other"


def test_not_found():
    payload = {"resultsPerPage": 0, "totalResults": 0, "vulnerabilities": []}
    assert analysis.extract_record(payload, CVE_ID) is None
    assert decide(payload) == {
        "cve_id": CVE_ID,
        "variant": 6,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": RULE,
        "observed": None,
        "decision": "not_found",
    }


def test_rejected_ignores_high_score():
    report = decide(make_payload(status="Rejected"))
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Test vulnerability."
    assert report["score"] is None
    assert report["observed"] is None
    assert report["cvss_version"] is None


def test_rejected_does_not_validate_broken_metrics():
    payload = make_payload(status="Rejected")
    payload["vulnerabilities"][0]["cve"]["metrics"] = None
    assert decide(payload)["decision"] == "rejected"


def test_missing_status_is_insufficient_data():
    payload = make_payload()
    del payload["vulnerabilities"][0]["cve"]["vulnStatus"]
    report = decide(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_metrics_is_insufficient_data():
    payload = make_payload()
    del payload["vulnerabilities"][0]["cve"]["metrics"]
    report = decide(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] == "Analyzed"
    assert report["score"] is None


def test_missing_v31_key_is_insufficient_data():
    payload = make_payload()
    payload["vulnerabilities"][0]["cve"]["metrics"] = {"cvssMetricV2": [{}]}
    assert decide(payload)["decision"] == "insufficient_data"


def test_empty_v31_list_is_insufficient_data():
    assert decide(make_payload(metrics=[]))["decision"] == "insufficient_data"


def test_missing_variant_field_is_insufficient_data():
    metric = make_metric()
    del metric["cvssData"]["integrityImpact"]
    report = decide(make_payload([metric]))
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


def test_optional_report_fields_may_be_missing():
    metric = make_metric()
    del metric["source"]
    del metric["cvssData"]["version"]
    del metric["cvssData"]["vectorString"]
    report = decide(make_payload([metric]))
    assert report["score_source"] is None
    assert report["cvss_version"] is None
    assert report["vector"] is None
    assert report["decision"] == "review"


def test_primary_has_priority_over_earlier_secondary():
    metrics = [
        make_metric(score=5.0, integrity="LOW", metric_type="Secondary", source="a"),
        make_metric(score=9.1, integrity="HIGH", metric_type="Primary", source="b"),
        make_metric(score=3.0, integrity="LOW", metric_type="Primary", source="c"),
    ]
    report = decide(make_payload(metrics))
    assert report["score"] == 9.1
    assert report["score_source"] == "b"
    assert report["decision"] == "review"


def test_without_primary_first_metric_is_used():
    metrics = [
        make_metric(score=5.0, integrity="HIGH", metric_type="Secondary", source="a"),
        make_metric(score=9.0, integrity="HIGH", metric_type="Secondary", source="b"),
    ]
    report = decide(make_payload(metrics))
    assert report["score"] == 5.0
    assert report["score_source"] == "a"
    assert report["decision"] == "other"


def test_first_non_empty_english_description():
    payload = make_payload()
    payload["vulnerabilities"][0]["cve"]["descriptions"] = [
        {"lang": "es", "value": "Descripción"},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "English text"},
    ]
    assert decide(payload)["description"] == "English text"


def test_extract_does_not_modify_payload():
    payload = make_payload()
    original = copy.deepcopy(payload)
    decide(payload)
    assert payload == original


@pytest.mark.parametrize("integrity", [None, "high", "MEDIUM", 1, True])
def test_invalid_variant_field_raises(integrity):
    payload = make_payload([make_metric(integrity=integrity)])
    record = analysis.extract_record(payload, CVE_ID)
    with pytest.raises(ValueError):
        analysis.build_report(record, CVE_ID, VARIANT)


@pytest.mark.parametrize(
    "score", ["9.8", True, None, math.nan, math.inf, -0.1, 10.1, [9.8]]
)
def test_invalid_score_raises(score):
    payload = make_payload([make_metric(score=score)])
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE_ID)


def test_missing_score_raises():
    metric = make_metric()
    del metric["cvssData"]["baseScore"]
    with pytest.raises(ValueError):
        analysis.extract_record(make_payload([metric]), CVE_ID)


def broken(change):
    payload = make_payload()
    change(payload["vulnerabilities"][0]["cve"])
    return payload


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param([], id="payload-not-dict"),
        pytest.param({}, id="no-vulnerabilities"),
        pytest.param({"vulnerabilities": None}, id="vulnerabilities-null"),
        pytest.param(
            {"vulnerabilities": make_payload()["vulnerabilities"] * 2},
            id="two-records",
        ),
        pytest.param({"vulnerabilities": [{}]}, id="no-cve"),
        pytest.param(make_payload(cve_id="CVE-2099-99999"), id="other-cve-id"),
        pytest.param(make_payload(status=""), id="empty-status"),
        pytest.param(make_payload(status=None), id="null-status"),
        pytest.param(make_payload(metrics={"a": 1}), id="v31-not-list"),
        pytest.param(
            broken(lambda cve: cve["metrics"].update(cvssMetricV31=None)),
            id="v31-null",
        ),
        pytest.param(make_payload(metrics=["bad"]), id="v31-item-not-dict"),
        pytest.param(broken(lambda cve: cve.update(metrics=None)), id="metrics-null"),
        pytest.param(
            broken(lambda cve: cve.update(descriptions="text")),
            id="descriptions-not-list",
        ),
        pytest.param(
            broken(lambda cve: cve.update(descriptions=[{"lang": "en"}])),
            id="description-without-value",
        ),
        pytest.param(
            broken(
                lambda cve: cve["metrics"]["cvssMetricV31"][0].update(cvssData=None)
            ),
            id="cvssdata-null",
        ),
        pytest.param(
            broken(
                lambda cve: cve["metrics"]["cvssMetricV31"][0]["cvssData"].update(
                    version="3.0"
                )
            ),
            id="wrong-version",
        ),
        pytest.param(
            broken(
                lambda cve: cve["metrics"]["cvssMetricV31"][0]["cvssData"].update(
                    vectorString=""
                )
            ),
            id="empty-vector",
        ),
        pytest.param(
            broken(lambda cve: cve["metrics"]["cvssMetricV31"][0].update(source=5)),
            id="source-not-string",
        ),
    ],
)
def test_broken_structure_raises(payload):
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE_ID)


@pytest.mark.parametrize("variant", [0, 16, True, "6", 6.0])
def test_invalid_variant_raises(variant):
    with pytest.raises(ValueError):
        analysis.build_report(None, CVE_ID, variant)
