from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
CVE_ID = "CVE-2099-10001"


def make_response(status_code=200, payload=None):
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload
    return response


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-test-key  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-test-key",
    }


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_key_means_no_key(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_key_is_read_at_call_time(monkeypatch):
    assert "apiKey" not in api_client.build_headers()
    monkeypatch.setenv("NVD_API_KEY", "late-key")
    assert api_client.build_headers()["apiKey"] == "late-key"


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = make_response(payload=payload)
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response(CVE_ID) == payload
    fake_get.assert_called_once_with(
        URL,
        params={"cveId": CVE_ID},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_sends_key_only_in_header(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "fake-test-key")
    fake_get = Mock(return_value=make_response(payload={"vulnerabilities": []}))
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    api_client.fetch_response(CVE_ID)
    _, kwargs = fake_get.call_args
    assert kwargs["headers"]["apiKey"] == "fake-test-key"
    assert kwargs["params"] == {"cveId": CVE_ID}
    assert "fake-test-key" not in fake_get.call_args.args[0]


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ConnectionError("no route"),
        requests.exceptions.ConnectTimeout("connect timeout"),
        requests.exceptions.ReadTimeout("read timeout"),
    ],
)
def test_network_errors_propagate(monkeypatch, error):
    monkeypatch.setattr(api_client.requests, "get", Mock(side_effect=error))
    with pytest.raises(type(error)):
        api_client.fetch_response(CVE_ID)


@pytest.mark.parametrize("status", [404, 403, 500, 503])
def test_http_error_propagates(monkeypatch, status):
    response = make_response(status_code=status)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"{status} error", response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(requests.exceptions.HTTPError) as caught:
        api_client.fetch_response(CVE_ID)
    assert caught.value.response.status_code == status
    response.json.assert_not_called()


@pytest.mark.parametrize("status", [204, 301, 302])
def test_unexpected_status_is_rejected(monkeypatch, status):
    response = make_response(status_code=status)
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(api_client.UnexpectedStatusError) as caught:
        api_client.fetch_response(CVE_ID)
    assert caught.value.status_code == status
    response.json.assert_not_called()


def test_invalid_json_propagates(monkeypatch):
    response = make_response()
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(CVE_ID)


def test_real_network_is_blocked():
    """Перевіряє, що автоматична фікстура забороняє справжні запити."""
    with pytest.raises(AttributeError):
        requests.get(URL, params={"cveId": CVE_ID}, timeout=(3.05, 10))
