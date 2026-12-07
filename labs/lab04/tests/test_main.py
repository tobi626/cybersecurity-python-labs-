import json
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client, main
from labs.lab04.tests.factories import CVE_ID, make_payload

SAMPLE_REPORT = {
    "cve_id": "CVE-2099-10001",
    "variant": 6,
    "description": "Synthetic vulnerability for offline API testing.",
    "vuln_status": "Analyzed",
    "cvss_version": "3.1",
    "score": 9.8,
    "score_source": "nvd@nist.gov",
    "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
    "rule": {"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"},
    "observed": "HIGH",
    "decision": "review",
}


@pytest.fixture
def no_fetch(monkeypatch):
    """Падає, якщо програма спробує отримати дані з мережі."""
    fake = Mock(side_effect=AssertionError("мережевий запит не очікувався"))
    monkeypatch.setattr(api_client, "fetch_response", fake)
    return fake


def test_local_run_prints_report(sample_path, capsys, no_fetch):
    code = main.main(["--cve", CVE_ID, "--input", str(sample_path)])
    out, err = capsys.readouterr()
    assert code == 0
    assert json.loads(out) == SAMPLE_REPORT
    assert err == ""
    no_fetch.assert_not_called()


def test_local_output_keeps_unicode(tmp_path, capsys, no_fetch):
    payload = make_payload()
    payload["vulnerabilities"][0]["cve"]["descriptions"] = [
        {"lang": "en", "value": "Тест — юнікод"}
    ]
    path = tmp_path / "unicode.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 0
    assert "Тест — юнікод" in capsys.readouterr().out


def test_invalid_json_file(tmp_path, capsys, no_fetch):
    path = tmp_path / "broken.json"
    path.write_text('{"vulnerabilities": [', encoding="utf-8")

    code = main.main(["--cve", CVE_ID, "--input", str(path)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "неправильний JSON" in err
    assert "Traceback" not in err


def test_missing_file(tmp_path, capsys, no_fetch):
    path = tmp_path / "absent.json"
    code = main.main(["--cve", CVE_ID, "--input", str(path)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "не знайдено" in err


def test_non_utf8_file(tmp_path, capsys, no_fetch):
    path = tmp_path / "cp1251.json"
    path.write_bytes('{"опис": 1}'.encode("cp1251"))
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 1
    assert "UTF-8" in capsys.readouterr().err


def test_wrong_structure_in_file(tmp_path, capsys, no_fetch):
    path = tmp_path / "other.json"
    path.write_text(json.dumps(make_payload(cve_id="CVE-2099-20002")), "utf-8")
    code = main.main(["--cve", CVE_ID, "--input", str(path)])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert "структурі" in err


def test_not_found_in_file_is_success(tmp_path, capsys, no_fetch):
    path = tmp_path / "empty.json"
    path.write_text('{"totalResults": 0, "vulnerabilities": []}', encoding="utf-8")
    assert main.main(["--cve", CVE_ID, "--input", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "not_found"


@pytest.mark.parametrize(
    "cve",
    ["cve-2021-44228", "CVE-21-44228", "CVE-2021-442", "CVE-2021-44228 ", "x"],
)
def test_invalid_cve_argument(cve, capsys, no_fetch):
    with pytest.raises(SystemExit) as caught:
        main.main(["--cve", cve])
    assert caught.value.code == 2
    assert "CVE" in capsys.readouterr().err


def test_cve_argument_is_required(capsys):
    with pytest.raises(SystemExit) as caught:
        main.main([])
    assert caught.value.code == 2


@pytest.mark.parametrize("variant", [0, 16, True, "6", 6.0])
def test_invalid_variant_number(monkeypatch, sample_path, capsys, variant):
    monkeypatch.setattr(main, "VARIANT_NUMBER", variant)
    code = main.main(["--cve", CVE_ID, "--input", str(sample_path)])
    out, err = capsys.readouterr()
    assert code == 2
    assert out == ""
    assert "варіанта" in err


def test_other_variant_uses_its_rule(monkeypatch, sample_path, capsys):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 8)
    assert main.main(["--cve", CVE_ID, "--input", str(sample_path)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["variant"] == 8
    assert report["decision"] == "other"


def test_network_mode_uses_fetch(monkeypatch, capsys):
    fake = Mock(return_value=make_payload())
    monkeypatch.setattr(api_client, "fetch_response", fake)
    assert main.main(["--cve", CVE_ID]) == 0
    fake.assert_called_once_with(CVE_ID)
    assert json.loads(capsys.readouterr().out)["decision"] == "review"


def http_error(status):
    response = Mock(spec=requests.Response)
    response.status_code = status
    return requests.exceptions.HTTPError(f"{status} for url", response=response)


@pytest.mark.parametrize(
    "error, message",
    [
        (requests.exceptions.ConnectionError("secret details"), "з'єднатися"),
        (requests.exceptions.ReadTimeout("secret details"), "таймауту"),
        (requests.exceptions.ConnectTimeout("secret details"), "таймауту"),
        (http_error(404), "HTTP-помилку 404"),
        (http_error(503), "HTTP-помилку 503"),
        (api_client.UnexpectedStatusError(204), "статус 204"),
        (
            requests.exceptions.JSONDecodeError("Invalid JSON", "{", 1),
            "не є коректним JSON",
        ),
        (requests.exceptions.TooManyRedirects("secret details"), "TooManyRedirects"),
    ],
)
def test_network_errors(monkeypatch, capsys, error, message):
    monkeypatch.setenv("NVD_API_KEY", "fake-secret-key")
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))

    code = main.main(["--cve", CVE_ID])
    out, err = capsys.readouterr()
    assert code == 1
    assert out == ""
    assert message in err
    assert "fake-secret-key" not in err
    assert "secret details" not in err
    assert "Traceback" not in err


def test_full_chain_with_fake_requests_get(monkeypatch, capsys):
    """CLI + справжній api_client, підмінено лише requests.get."""
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.return_value = make_payload()
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert main.main(["--cve", CVE_ID]) == 0
    assert fake_get.call_args.kwargs["params"] == {"cveId": CVE_ID}
    assert fake_get.call_args.kwargs["timeout"] == (3.05, 10)
    assert json.loads(capsys.readouterr().out)["decision"] == "review"
