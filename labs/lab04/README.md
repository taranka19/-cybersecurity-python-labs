# ЛР №4. NVD API та тестування (варіант 15)

## Встановлення
    pip install requests pytest ruff

## Запуск
Локально:

    python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json

Один запит до NVD:

    python -m labs.lab04.main --cve CVE-2021-44228

## Варіант 15
`baseScore >= 8.0` і `attackComplexity == HIGH` в одній вибраній оцінці CVSS v3.1 -> `review`.

## Формат звіту
cve_id, variant, description, vuln_status, cvss_version, score, score_source, vector, rule, observed, decision
(стани: not_found, rejected, insufficient_data, review, other). Коди завершення: 0, 1, 2.

## Перевірка
    python -m pytest labs/lab04/tests -q
    ruff check labs/lab04
    ruff format --check labs/lab04