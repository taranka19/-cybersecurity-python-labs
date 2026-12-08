import json
from pathlib import Path

import pytest

from labs.lab04 import api_client, main

CVE = "CVE-2099-10001"
SAMPLE = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


@pytest.fixture(autouse=True)
def variant_15(monkeypatch):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 15)


def test_local_run_makes_report_without_network(monkeypatch, capsys):
    def no_network(_):
        raise AssertionError("мережа не має використовуватися")

    monkeypatch.setattr(main.api_client, "fetch_response", no_network)
    code = main.main(["--cve", CVE, "--input", str(SAMPLE)])
    out = capsys.readouterr()
    report = json.loads(out.out)
    assert code == 0 and out.err == ""
    assert report["decision"] == "other"  # AC=LOW, а потрібне HIGH
    assert report["variant"] == 15 and report["score"] == 9.8


def test_online_path_uses_client(monkeypatch, capsys):
    payload = {"vulnerabilities": []}
    monkeypatch.setattr(main.api_client, "fetch_response", lambda cve: payload)
    assert main.main(["--cve", CVE]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "not_found"


def test_api_error_goes_to_stderr(monkeypatch, capsys):
    def boom(_):
        raise api_client.ApiError("HTTP-помилка, статус 503")

    monkeypatch.setattr(main.api_client, "fetch_response", boom)
    assert main.main(["--cve", CVE]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "503" in out.err and "Traceback" not in out.err


def test_missing_file(tmp_path, capsys):
    assert main.main(["--cve", CVE, "--input", str(tmp_path / "no.json")]) == 1
    assert capsys.readouterr().err != ""


def test_invalid_json_file(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main.main(["--cve", CVE, "--input", str(bad)]) == 1
    assert capsys.readouterr().out == ""


def test_invalid_structure_file(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    assert main.main(["--cve", CVE, "--input", str(bad)]) == 1
    assert "перевірки" in capsys.readouterr().err


@pytest.mark.parametrize("cve", ["cve-2099-10001", "CVE-2099-1", "CVE-99-10001", "x"])
def test_bad_cve_argument(cve):
    with pytest.raises(SystemExit) as info:
        main.main(["--cve", cve])
    assert info.value.code == 2


def test_missing_cve_argument():
    with pytest.raises(SystemExit) as info:
        main.main([])
    assert info.value.code == 2


@pytest.mark.parametrize("bad", [0, 16, True, "15", None])
def test_bad_variant(monkeypatch, capsys, bad):
    monkeypatch.setattr(main, "VARIANT_NUMBER", bad)
    assert main.main(["--cve", CVE, "--input", str(SAMPLE)]) == 2
    assert capsys.readouterr().out == ""