"""HTML -> первинні записи (завдання 1)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

CARD_SELECTOR = "main#measurements article.measurement"
PAGE_FILES = ("page_1.html", "page_2.html")
COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


class PageStructureError(Exception):
    """Неправильна структура HTML-сторінки."""


def _text(card, selector: str) -> str:
    """Текст елемента в межах картки; порожній рядок, якщо елемента немає."""
    element = card.select_one(selector)
    return element.get_text(" ", strip=True) if element else ""


def parse_page(html: str, source_file: str) -> list[dict]:
    """Повертає первинні записи зі сторінки. Не читає файли, не аналізує числа."""
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one("main#measurements") is None:
        raise PageStructureError(f"{source_file}: немає контейнера main#measurements")
    cards = soup.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(f"{source_file}: немає карток measurement")

    records = []
    for index, card in enumerate(cards, start=1):
        time_el = card.select_one("time")
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": (card.get("data-id") or "").strip(),
                "observed_at": (time_el.get("datetime") or "").strip()
                if time_el
                else "",
                "group": _text(card, ".group"),
                "x": _text(card, ".x"),
                "y": _text(card, ".y"),
            }
        )
    return records


def load_raw_table(input_dir: Path) -> pd.DataFrame:
    """Читає page_1.html і page_2.html (UTF-8) та повертає один DataFrame.

    FileNotFoundError / UnicodeDecodeError обробляє main.py.
    """
    records: list[dict] = []
    for name in PAGE_FILES:
        html = (Path(input_dir) / name).read_text(encoding="utf-8")
        records.extend(parse_page(html, name))
    return pd.DataFrame(records, columns=COLUMNS)
