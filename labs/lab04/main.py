"""CLI: перегляд запису CVE з NVD за правилом варіанта."""

import argparse
import json
import re
import sys
from pathlib import Path

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


def cve_type(value: str) -> str:
    """Тип аргументу --cve: повний збіг із шаблоном, регістр має значення."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError("очікується формат CVE-РРРР-NNNN")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Перегляд запису CVE в NVD")
    parser.add_argument("--cve", required=True, type=cve_type, help="ідентифікатор CVE")
    parser.add_argument("--input", help="локальний JSON-файл замість запиту до NVD")
    return parser


def load_response(path: str) -> object:
    """Читає UTF-8 JSON-файл. Помилки: OSError, ValueError."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _variant_ok(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 15


def main(argv: list[str] | None = None) -> int:
    """Повертає код завершення: 0 успіх, 1 помилка даних, 2 помилка аргументів."""
    if not _variant_ok(VARIANT_NUMBER):
        print("Помилка: номер варіанта має бути цілим від 1 до 15", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)  # при помилці argparse дає SystemExit(2)

    try:
        if args.input:
            payload = load_response(args.input)  # без мережі
        else:
            payload = api_client.fetch_response(args.cve)
    except api_client.ApiError as exc:
        print(f"Помилка отримання даних: {exc}", file=sys.stderr)
        return 1
    except OSError:
        print("Помилка: не вдалося прочитати файл", file=sys.stderr)
        return 1
    except ValueError:
        print("Помилка: файл не є коректним UTF-8 JSON", file=sys.stderr)
        return 1

    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except ValueError as exc:
        print(f"Помилка перевірки даних: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())