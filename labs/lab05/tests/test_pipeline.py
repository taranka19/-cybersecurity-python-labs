import json

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import main as lab_main
from labs.lab05.analysis import (
    analyze,
    clean_data,
    correlation,
    group_summary,
)
from labs.lab05.parsing import PageStructureError, parse_page

COLUMNS = ["source_file", "card_index", "record_id", "observed_at", "group", "x", "y"]
DATA_DIR = "labs/lab05/data/variant_15"


def card(record_id, group="group-1", x="1", y="10", date="2026-10-19"):
    return (
        f'<article class="measurement" data-id="{record_id}">'
        f"<h2>Obs <span>1</span></h2>"
        f'<time datetime="{date}">Date: {date}</time>'
        f'<span class="group"> {group} </span>'
        f'<span class="x"> {x} </span><span class="y"> {y} </span></article>'
    )


def raw_df(rows):
    """rows: (record_id, group, x, y[, date]) -> первинна таблиця."""
    records = []
    for i, row in enumerate(rows, start=1):
        record_id, group, x, y, *rest = row
        records.append(
            {
                "source_file": "page_1.html",
                "card_index": i,
                "record_id": record_id,
                "observed_at": rest[0] if rest else "2026-10-19",
                "group": group,
                "x": x,
                "y": y,
            }
        )
    return pd.DataFrame(records, columns=COLUMNS)


def test_parse_page_inside_and_outside_container():
    html = (
        '<html><body><article class="measurement" data-id="OUT">'
        '<span class="x">1</span></article>'
        '<aside><span class="y">999999</span></aside>'
        f'<main id="measurements">{card("A-1", y="12,5")}</main></body></html>'
    )
    records = parse_page(html, "page_1.html")
    assert len(records) == 1
    assert records[0]["record_id"] == "A-1"
    assert records[0]["y"] == "12,5"
    assert records[0]["card_index"] == 1


def test_parse_page_without_container_raises():
    with pytest.raises(PageStructureError):
        parse_page("<html><body></body></html>", "page_1.html")


def test_cleaning_decimal_comma_missing_and_bad_y():
    raw = raw_df(
        [
            ("A", "group-1", "1", "12,5"),
            ("B", "group-1", "2", "—"),
            ("C", "group-1", "3", ""),
            ("D", "group-1", "4", "abc"),
        ]
    )
    clean, rejected, quality = clean_data(raw)
    assert list(clean["record_id"]) == ["A", "B", "C"]
    assert clean["y"].iloc[0] == pytest.approx(12.5)
    assert clean["y"].isna().tolist() == [False, True, True]
    assert list(rejected["record_id"]) == ["D"]
    assert rejected["reason"].iloc[0] != ""
    assert quality["missing_y_count"] == 2


def test_zero_is_a_known_value_and_negative_is_rejected():
    raw = raw_df([("A", "group-1", "0", "0"), ("B", "group-1", "1", "-5")])
    clean, rejected, _ = clean_data(raw)
    assert clean["x"].iloc[0] == 0 and clean["y"].iloc[0] == 0
    assert list(rejected["record_id"]) == ["B"]


def test_invalid_date_group_and_empty_id_rejected():
    raw = raw_df(
        [
            ("A", "group-1", "1", "1", "2026-02-30"),
            ("B", "group-9", "1", "1"),
            ("", "group-1", "1", "1"),
        ]
    )
    clean, rejected, quality = clean_data(raw)
    assert clean.empty
    assert quality["rejected_count"] == 3


def test_duplicate_ids_keep_first():
    raw = raw_df(
        [
            ("A", "group-1", "1", "10"),
            ("A", "group-1", "2", "20"),
            ("B", "group-1", "3", "30"),
        ]
    )
    clean, _, quality = clean_data(raw)
    assert list(clean["record_id"]) == ["A", "B"]
    assert clean["x"].iloc[0] == 1
    assert quality["duplicate_count"] == 1
    assert quality["raw_count"] == 3


def test_control_example_section_6_2():
    raw = raw_df(
        [
            ("A", "group-1", "1", "10"),
            ("B", "group-1", "2", ""),
            ("C", "group-1", "3", "30"),
        ]
    )
    result = analyze(raw, variant=1, threshold=30)
    row = result["group_summary"].iloc[0]
    assert (row["rows"], row["known_y"], row["missing_y"]) == (3, 2, 1)
    assert row["mean_y"] == pytest.approx(20)
    assert row["median_y"] == pytest.approx(20)
    assert row["above_count"] == 1
    summary = result["summary"]
    assert summary["numpy_summary"]["mean_y"] == pytest.approx(20)
    assert summary["numpy_summary"]["std_y"] == pytest.approx(10)
    expected = {"pairs": 2, "r": None, "status": "insufficient_data"}
    assert summary["correlation"]["overall"] == expected
    assert summary["correlation"]["by_group"]["group-1"] == expected


def test_group_without_known_y():
    raw = raw_df([("A", "group-1", "1", ""), ("B", "group-2", "2", "5")])
    clean, _, _ = clean_data(raw)
    table = group_summary(clean, 5).set_index("group")
    assert pd.isna(table.loc["group-1", "mean_y"])
    assert table.loc["group-1", "above_count"] == 0
    assert table.loc["group-2", "above_count"] == 1  # межа: y >= T


def test_pearson_negative_one():
    result = correlation([1, 2, 3], [3, 2, 1])
    assert result["status"] == "ok"
    assert result["r"] == pytest.approx(-1)


def test_correlation_constant_and_pairs_mask():
    assert correlation([5, 5, 5], [1, 2, 3])["status"] == "constant_input"
    result = correlation([1, 2, 3, 4], [2, np.nan, 6, 8])
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(1)


def test_full_run_on_variant_15(tmp_path):
    out = tmp_path / "run_01"
    assert lab_main.main(["--input-dir", DATA_DIR, "--output-dir", str(out)]) == 0
    for name in lab_main.OUTPUT_FILES:
        assert (out / name).exists()
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["by_group"]["group-4"]["status"] == "constant_input"
    assert summary["correlation"]["overall"]["pairs"] == 32


def test_nonempty_output_dir_is_not_overwritten(tmp_path):
    (tmp_path / "keep.txt").write_text("x", encoding="utf-8")
    code = lab_main.main(["--input-dir", DATA_DIR, "--output-dir", str(tmp_path)])
    assert code != 0
    assert (tmp_path / "keep.txt").read_text(encoding="utf-8") == "x"
    assert not (tmp_path / "clean.csv").exists()


def test_missing_input_file_returns_error(tmp_path):
    code = lab_main.main(
        ["--input-dir", str(tmp_path / "nope"), "--output-dir", str(tmp_path / "o")]
    )
    assert code != 0