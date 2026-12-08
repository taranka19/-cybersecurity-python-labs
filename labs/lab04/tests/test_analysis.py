import copy
import math

import pytest

from labs.lab04 import analysis

CVE = "CVE-2099-10001"
VECTOR = "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H"


def metric(score=9.8, complexity="HIGH", type_="Primary", source="nvd@nist.gov"):
    data = {"version": "3.1", "vectorString": VECTOR, "baseScore": score}
    if complexity is not None:
        data["attackComplexity"] = complexity
    return {"source": source, "type": type_, "cvssData": data}


def payload(metrics=None, status="Analyzed", cve_id=CVE):
    cve = {
        "id": cve_id,
        "descriptions": [{"lang": "en", "value": "Test"}],
    }
    if status is not None:
        cve["vulnStatus"] = status
    if metrics is not None:
        cve["metrics"] = {"cvssMetricV31": metrics}
    return {"vulnerabilities": [{"cve": cve}]}


def run(p, variant=15):
    return analysis.build_report(analysis.extract_record(p, CVE), CVE, variant)


@pytest.mark.parametrize(
    "score, complexity, expected",
    [
        (7.9, "HIGH", "other"),  # нижче порога
        (8.0, "HIGH", "review"),  # на порозі (ловить >= -> >)
        (8.1, "HIGH", "review"),  # вище порога
        (9.8, "LOW", "other"),  # висока оцінка, невідповідна ознака
        (3.0, "LOW", "other"),
    ],
)
def test_variant_15_rule(score, complexity, expected):
    report = run(payload([metric(score, complexity)]))
    assert report["decision"] == expected


def test_report_fields_and_rule():
    report = run(payload([metric(8.0, "HIGH")]))
    assert report["rule"] == {
        "threshold": 8.0,
        "field": "attackComplexity",
        "expected": "HIGH",
    }
    assert report["observed"] == "HIGH"
    assert report["score"] == 8.0
    assert report["score_source"] == "nvd@nist.gov"
    assert report["cvss_version"] == "3.1"
    assert report["vector"] == VECTOR
    assert report["variant"] == 15


def test_not_found():
    report = run({"vulnerabilities": []})
    assert report["decision"] == "not_found"
    assert report["score"] is None and report["description"] is None
    assert report["cve_id"] == CVE and report["rule"]["threshold"] == 8.0


def test_rejected_ignores_high_score():
    report = run(payload([metric(9.9, "HIGH")], status="Rejected"))
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Test"
    assert report["score"] is None and report["observed"] is None


def test_missing_status_is_insufficient():
    report = run(payload([metric()], status=None))
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None and report["score"] is None


@pytest.mark.parametrize("metrics", [None, []])
def test_no_scores_is_insufficient(metrics):
    assert run(payload(metrics))["decision"] == "insufficient_data"


def test_missing_variant_field_is_insufficient():
    report = run(payload([metric(9.0, complexity=None)]))
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.0 and report["observed"] is None


@pytest.mark.parametrize("bad", [None, "MEDIUM", 5, "high"])
def test_bad_variant_field_raises(bad):
    p = payload([metric()])
    p["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]["cvssData"][
        "attackComplexity"
    ] = bad
    with pytest.raises(ValueError):
        run(p)


@pytest.mark.parametrize("bad", ["9.8", True, None, math.inf, math.nan, 10.1, -0.1])
def test_bad_score_raises(bad):
    with pytest.raises(ValueError):
        run(payload([metric(score=bad)]))


def test_primary_beats_earlier_secondary():
    p = payload([metric(9.0, "LOW", "Secondary", "a"), metric(8.5, "HIGH", "Primary", "b")])
    report = run(p)
    assert (report["score"], report["score_source"], report["decision"]) == (8.5, "b", "review")


def test_first_score_when_no_primary():
    p = payload([metric(9.0, "LOW", "Secondary", "a"), metric(8.5, "HIGH", "Secondary", "b")])
    report = run(p)
    assert (report["score"], report["decision"]) == (9.0, "other")


def test_wrong_cve_id_raises():
    with pytest.raises(ValueError):
        run(payload([metric()], cve_id="CVE-2099-99999"))


@pytest.mark.parametrize("bad", [[], None, "x", {"vulnerabilities": {}}])
def test_bad_structure_raises(bad):
    with pytest.raises(ValueError):
        analysis.extract_record(bad, CVE)


def test_wrong_metrics_types_raise():
    p = payload()
    p["vulnerabilities"][0]["cve"]["metrics"] = None
    with pytest.raises(ValueError):
        run(p)


def test_payload_not_mutated():
    p = payload([metric()])
    before = copy.deepcopy(p)
    run(p)
    assert p == before


def test_bad_variant_raises():
    with pytest.raises(ValueError):
        analysis.build_report(None, CVE, 16)