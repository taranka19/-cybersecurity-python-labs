from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def fake_response(status=200, payload=None):
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.json.return_value = payload if payload is not None else {}
    return response


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"totalResults": 0, "vulnerabilities": []}
    response = fake_response(200, payload)
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response("CVE-2099-10001") == payload
    fake_get.assert_called_once_with(
        URL,
        params={"cveId": "CVE-2099-10001"},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


@pytest.mark.parametrize("value", ["", "   "])
def test_headers_blank_key(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-key  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-key",
    }


@pytest.mark.parametrize(
    "exc",
    [
        requests.exceptions.ConnectTimeout("t"),
        requests.exceptions.ReadTimeout("t"),
        requests.exceptions.ConnectionError("secret-details"),
    ],
)
def test_network_errors(monkeypatch, exc):
    monkeypatch.setattr(api_client.requests, "get", Mock(side_effect=exc))
    with pytest.raises(api_client.ApiError) as info:
        api_client.fetch_response("CVE-2099-10001")
    assert "secret-details" not in str(info.value)


def test_http_error_has_status_only(monkeypatch):
    response = fake_response(404)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        "body-secret", response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))
    with pytest.raises(api_client.ApiError) as info:
        api_client.fetch_response("CVE-2099-10001")
    assert "404" in str(info.value)
    assert "body-secret" not in str(info.value)


def test_unexpected_status(monkeypatch):
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=fake_response(204)))
    with pytest.raises(api_client.ApiError):
        api_client.fetch_response("CVE-2099-10001")


def test_invalid_json(monkeypatch):
    response = fake_response(200)
    response.json.side_effect = requests.exceptions.JSONDecodeError("Invalid JSON", "{", 1)
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))
    with pytest.raises(api_client.ApiError):
        api_client.fetch_response("CVE-2099-10001")