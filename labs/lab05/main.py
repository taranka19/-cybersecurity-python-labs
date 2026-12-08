"""Аргументи та послідовність виконання."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from labs.lab05.analysis import CalculationError, NoCleanRowsError, analyze
from labs.lab05.parsing import PageStructureError, load_raw_table
from shared.student import VARIANT_NUMBER


THRESHOLDS = {15: 500}  # варіант 15: час відповіді, мс
OUTPUT_FILES = ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Лабораторна робота №5")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser


def write_outputs(output_dir: Path, result: dict) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    result["clean"].to_csv(
        output_dir / "clean.csv", index=False, encoding="utf-8", na_rep=""
    )
    result["rejected"].to_csv(
        output_dir / "rejected.csv", index=False, encoding="utf-8", na_rep=""
    )
    result["group_summary"].to_csv(
        output_dir / "group_summary.csv", index=False, encoding="utf-8", na_rep=""
    )
    text = json.dumps(
        result["summary"], ensure_ascii=False, indent=2, allow_nan=False
    )
    (output_dir / "summary.json").write_text(text + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    variant = VARIANT_NUMBER
    if variant not in THRESHOLDS:
        print(f"Помилка: немає налаштувань для варіанта {variant}.", file=sys.stderr)
        return 2
    output_dir: Path = args.output_dir

    # Захист попередніх результатів: цільовий каталог має бути порожнім або новим.
    if output_dir.exists() and (
        not output_dir.is_dir() or any(output_dir.iterdir())
    ):
        print(
            f"Помилка: каталог {output_dir} непорожній, запуск скасовано "
            "без перезапису. Вкажіть новий або порожній каталог.",
            file=sys.stderr,
        )
        return 2

    # 1) Читання, розбір і аналіз усіх вхідних даних.
    try:
        raw = load_raw_table(args.input_dir)
        result = analyze(raw, variant, THRESHOLDS[variant])
    except FileNotFoundError as error:
        print(f"Помилка: файл не знайдено: {error.filename}", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print("Помилка: вхідний файл не є коректним UTF-8.", file=sys.stderr)
        return 1
    except PageStructureError as error:
        print(f"Помилка структури сторінки: {error}", file=sys.stderr)
        return 1
    except NoCleanRowsError as error:
        print(f"Помилка: {error}.", file=sys.stderr)
        return 1
    except CalculationError as error:
        print(f"Помилка обчислення: {error}.", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Помилка читання {args.input_dir}: {error.strerror}", file=sys.stderr)
        return 1

    # 2) Запис результатів.
    try:
        write_outputs(output_dir, result)
    except OSError as error:
        print(
            f"Помилка запису в {output_dir}: {error.strerror}. "
            "Результат неповний.",
            file=sys.stderr,
        )
        return 1

    # 3) Повідомлення про успіх - лише після запису всіх файлів.
    print(f"Готово. Файли збережено в {output_dir}: {', '.join(OUTPUT_FILES)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())