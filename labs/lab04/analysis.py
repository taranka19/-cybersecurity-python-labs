"""Перевірка відповіді NVD та правило варіанта. Без I/O, середовища й часу."""

import math

# Правила варіантів: (поріг, поле, очікуване значення)
RULES = {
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

# Допустимі значення полів cvssData
ALLOWED = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": {"NONE", "LOW", "HIGH"},
    "integrityImpact": {"NONE", "LOW", "HIGH"},
    "availabilityImpact": {"NONE", "LOW", "HIGH"},
}


def _optional_str(container: dict, key: str, what: str) -> str | None:
    """Відсутнє поле -> None; наявне має бути непорожнім рядком."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what}: очікується непорожній рядок")
    return value


def _english_description(cve: dict) -> str | None:
    """Перший непорожній англійський опис або None."""
    if "descriptions" not in cve:
        return None
    items = cve["descriptions"]
    if not isinstance(items, list):
        raise ValueError("descriptions має бути списком")
    result = None
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("елемент descriptions має бути об'єктом")
        lang, value = item.get("lang"), item.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise ValueError("lang і value мають бути рядками")
        if result is None and lang == "en" and value.strip():
            result = value
    return result


def _select_metric(cve: dict) -> dict | None:
    """Вибирає оцінку v3.1: перша Primary, інакше перша; None, якщо оцінок немає."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise ValueError("metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    items = metrics["cvssMetricV31"]
    if not isinstance(items, list):
        raise ValueError("cvssMetricV31 має бути списком")
    if not items:
        return None
    if not all(isinstance(i, dict) for i in items):
        raise ValueError("елементи cvssMetricV31 мають бути об'єктами")
    for item in items:
        if item.get("type") == "Primary":
            return item
    return items[0]


def _valid_score(score: object) -> bool:
    """bool є підкласом int, тому його відхиляємо окремо."""
    return (
        isinstance(score, (int, float))
        and not isinstance(score, bool)
        and math.isfinite(score)
        and 0 <= score <= 10
    )


def extract_record(payload: object, cve_id: str) -> dict | None:
    """Перевіряє відповідь NVD.

    Повертає None, якщо запис не знайдено, інакше словник:
      cve_id, vuln_status (str|None), description (str|None),
      score_source, cvss_version, vector (str|None),
      score (float|int|None), cvss_data (копія dict|None).
    score і cvss_data = None для Rejected, відсутнього статусу або браку оцінки.
    Некоректна структура -> ValueError. payload не змінюється.
    """
    if not isinstance(payload, dict):
        raise ValueError("відповідь має бути об'єктом")
    vulns = payload.get("vulnerabilities")
    if not isinstance(vulns, list) or len(vulns) > 1:
        raise ValueError("vulnerabilities має бути списком із 0 або 1 елемента")
    if not vulns:
        return None
    item = vulns[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise ValueError("елемент vulnerabilities має містити об'єкт cve")
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise ValueError("cve.id не збігається із запитаним")

    record = {
        "cve_id": cve_id,
        "vuln_status": _optional_str(cve, "vulnStatus", "vulnStatus"),
        "description": _english_description(cve),
        "score_source": None,
        "cvss_version": None,
        "vector": None,
        "score": None,
        "cvss_data": None,
    }
    # Rejected і відсутній статус: оцінки не аналізуємо
    if record["vuln_status"] in (None, "Rejected"):
        return record

    metric = _select_metric(cve)
    if metric is None:
        return record  # брак оцінки, а не помилка

    data = metric.get("cvssData")
    if not isinstance(data, dict):
        raise ValueError("cvssData має бути об'єктом")
    score = data.get("baseScore")
    if not _valid_score(score):
        raise ValueError("baseScore має бути скінченним числом від 0 до 10")
    version = _optional_str(data, "version", "version")
    if version is not None and version != "3.1":
        raise ValueError("version має дорівнювати 3.1")

    record["score"] = score
    record["cvss_version"] = version
    record["vector"] = _optional_str(data, "vectorString", "vectorString")
    record["score_source"] = _optional_str(metric, "source", "source")
    record["cvss_data"] = dict(data)  # копія, щоб не чіпати payload
    return record


def build_report(record: dict | None, cve_id: str, variant: int) -> dict:
    """Застосовує правило варіанта й повертає словник звіту."""
    if variant not in RULES:
        raise ValueError("недопустимий номер варіанта")
    threshold, field, expected = RULES[variant]
    report = {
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
    if record["vuln_status"] == "Rejected":
        report["decision"] = "rejected"
        return report
    if record["vuln_status"] is None or record["cvss_data"] is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record["cvss_version"]
    report["score"] = record["score"]
    report["score_source"] = record["score_source"]
    report["vector"] = record["vector"]

    data = record["cvss_data"]
    if field not in data:  # відсутнє поле варіанта = брак даних
        report["decision"] = "insufficient_data"
        return report
    observed = data[field]
    if not isinstance(observed, str) or observed not in ALLOWED[field]:
        raise ValueError(f"{field}: недопустиме значення")  # null теж тут
    report["observed"] = observed

    if record["score"] >= threshold and observed == expected:
        report["decision"] = "review"
    else:
        report["decision"] = "other"
    return report