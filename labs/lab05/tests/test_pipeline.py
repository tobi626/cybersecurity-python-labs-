import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import main
from labs.lab05.analysis import (
    NoValidRowsError,
    analyze,
    clean_data,
    pearson,
    summarize_groups,
)
from labs.lab05.parsing import PageStructureError, parse_page, read_pages

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "variant_06"


def card(
    record_id="T-1",
    date="2026-10-19",
    group="group-1",
    x="1",
    y="10",
    extra_class="",
):
    """Повертає HTML однієї картки; None прибирає відповідне поле."""
    parts = [f'<article class="measurement {extra_class}" data-id="{record_id}">']
    parts.append("<h2>Спостереження <span>1</span></h2>")
    if date is not None:
        parts.append(f'<time datetime="{date}">Дата: {date}</time>')
    for name, value in (("group", group), ("x", x), ("y", y)):
        if value is not None:
            parts.append(f'<span class="{name}"> {value} </span>')
    parts.append("</article>")
    return "\n".join(parts)


def page(*cards, outside=""):
    body = "\n".join(cards)
    return (
        "<html><body><h1>Тест</h1>"
        f'{outside}<main id="measurements">{body}</main></body></html>'
    )


def raw_table(*records):
    rows = []
    for index, record in enumerate(records, start=1):
        row = {
            "source_file": "page_1.html",
            "card_index": index,
            "record_id": f"T-{index}",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "1",
            "y": "10",
        }
        row.update(record)
        rows.append(row)
    return pd.DataFrame(rows)


def test_card_inside_container_is_parsed():
    records = parse_page(page(card(record_id="A-1", x="2", y="12,5")), "page_1.html")
    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "A-1",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "2",
            "y": "12,5",
        }
    ]


def test_element_outside_container_is_skipped():
    html = page(
        card(record_id="A-1"),
        outside='<aside><span class="y">999999</span>Не запис.</aside>'
        '<article class="measurement" data-id="OUT"></article>',
    )
    records = parse_page(html, "page_1.html")
    assert [record["record_id"] for record in records] == ["A-1"]
    assert all(record["y"] != "999999" for record in records)


def test_missing_fields_become_empty_strings():
    records = parse_page(page(card(date=None, y=None)), "page_2.html")
    assert records[0]["observed_at"] == ""
    assert records[0]["y"] == ""
    assert records[0]["source_file"] == "page_2.html"


def test_card_index_counts_from_one():
    html = page(card(record_id="A"), card(record_id="B"), card(record_id="C"))
    records = parse_page(html, "page_1.html")
    assert [record["card_index"] for record in records] == [1, 2, 3]


@pytest.mark.parametrize(
    "html",
    [
        "<html><body><p>немає контейнера</p></body></html>",
        '<html><body><main id="other">' + card() + "</main></body></html>",
        '<html><body><main id="measurements"><p>порожньо</p></main></body></html>',
    ],
)
def test_wrong_page_structure_raises(html):
    with pytest.raises(PageStructureError):
        parse_page(html, "page_1.html")


def test_decimal_comma_is_converted():
    clean, rejected, _ = clean_data(raw_table({"x": "2,5", "y": " 12,5 "}))
    assert rejected.empty
    assert clean.loc[0, "x"] == pytest.approx(2.5)
    assert clean.loc[0, "y"] == pytest.approx(12.5)


@pytest.mark.parametrize("missing", ["", "—", "  —  "])
def test_missing_y_is_kept(missing):
    clean, rejected, quality = clean_data(raw_table({"y": missing}))
    assert rejected.empty
    assert len(clean) == 1
    assert math.isnan(clean.loc[0, "y"])
    assert quality["missing_y_count"] == 1


def test_zero_is_known_value():
    clean, _, quality = clean_data(raw_table({"x": "0", "y": "0"}))
    assert clean.loc[0, "y"] == 0
    assert quality["missing_y_count"] == 0


@pytest.mark.parametrize(
    "record, reason_part",
    [
        ({"y": "abc"}, "y"),
        ({"y": "-5"}, "y"),
        ({"y": "nan"}, "y"),
        ({"y": "inf"}, "y"),
        ({"x": ""}, "x"),
        ({"x": "-1"}, "x"),
        ({"x": "1,2,3"}, "x"),
        ({"record_id": "  "}, "record_id"),
        ({"observed_at": "2026-02-30"}, "observed_at"),
        ({"observed_at": "19.10.2026"}, "observed_at"),
        ({"observed_at": "2026-10-19T10:00"}, "observed_at"),
        ({"group": "group-5"}, "group"),
        ({"group": ""}, "group"),
    ],
)
def test_invalid_row_is_rejected_with_reason(record, reason_part):
    clean, rejected, quality = clean_data(raw_table(record))
    assert clean.empty
    assert len(rejected) == 1
    assert reason_part in rejected.loc[0, "reason"]
    assert quality["rejected_count"] == 1


def test_rejected_keeps_raw_fields():
    _, rejected, _ = clean_data(raw_table({"y": "помилка"}))
    assert rejected.loc[0, "y"] == "помилка"
    assert rejected.loc[0, "source_file"] == "page_1.html"
    assert rejected.loc[0, "card_index"] == 1


def test_first_duplicate_is_kept():
    raw = raw_table(
        {"record_id": "D-1", "y": "100"},
        {"record_id": "D-2", "y": "200"},
        {"record_id": "D-1", "y": "999", "source_file": "page_2.html"},
    )
    clean, _, quality = clean_data(raw)
    assert list(clean["record_id"]) == ["D-1", "D-2"]
    assert clean.loc[0, "y"] == 100
    assert clean.loc[0, "source_file"] == "page_1.html"
    assert quality == {
        "raw_count": 3,
        "rejected_count": 0,
        "duplicate_count": 1,
        "clean_count": 2,
        "missing_y_count": 0,
    }


def test_invalid_first_appearance_is_not_a_duplicate():
    raw = raw_table(
        {"record_id": "D-1", "y": "abc"},
        {"record_id": "D-1", "y": "50"},
    )
    clean, rejected, quality = clean_data(raw)
    assert len(rejected) == 1
    assert clean.loc[0, "y"] == 50
    assert quality["duplicate_count"] == 0


def test_control_example_from_section_6_2():
    raw = raw_table(
        {"x": "1", "y": "10"},
        {"x": "2", "y": ""},
        {"x": "3", "y": "30"},
    )
    result = analyze(raw, 30, 1)
    assert result.summary == {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {"mean_y": 20.0, "std_y": 10.0},
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {"pairs": 2, "r": None, "status": "insufficient_data"}
            },
        },
    }
    row = result.group_summary.iloc[0]
    assert row["group"] == "group-1"
    assert row["rows"] == 3
    assert row["known_y"] == 2
    assert row["missing_y"] == 1
    assert row["mean_y"] == pytest.approx(20)
    assert row["median_y"] == pytest.approx(20)
    assert row["above_count"] == 1


def test_threshold_is_inclusive():
    clean, _, _ = clean_data(raw_table({"y": "29,99"}, {"y": "30"}, {"y": "31"}))
    summary = summarize_groups(clean, 30)
    assert summary.loc[0, "above_count"] == 2


def test_group_without_known_y_has_empty_mean():
    raw = raw_table({"group": "group-2", "y": ""}, {"group": "group-1", "y": "5"})
    clean, _, _ = clean_data(raw)
    summary = summarize_groups(clean, 1)
    assert list(summary["group"]) == ["group-1", "group-2"]
    second = summary.iloc[1]
    assert second["known_y"] == 0
    assert math.isnan(second["mean_y"])
    assert math.isnan(second["median_y"])
    assert second["above_count"] == 0


def test_negative_correlation():
    result = pearson(pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0]))
    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)
    assert np.isclose(result["r"], -1.0)


def test_pairs_use_same_rows():
    x = pd.Series([1.0, 2.0, 3.0, 4.0])
    y = pd.Series([2.0, None, 6.0, 8.0])
    result = pearson(x, y)
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    "x, y",
    [
        ([7.0, 7.0, 7.0], [1.0, 2.0, 3.0]),
        ([1.0, 2.0, 3.0], [5.0, 5.0, 5.0]),
    ],
)
def test_constant_input(x, y):
    result = pearson(pd.Series(x), pd.Series(y))
    assert result == {"pairs": 3, "r": None, "status": "constant_input"}


def test_two_constant_pairs_are_insufficient_first():
    result = pearson(pd.Series([7.0, 7.0]), pd.Series([1.0, 1.0]))
    assert result["status"] == "insufficient_data"


def test_all_y_missing_gives_null_statistics():
    result = analyze(raw_table({"y": ""}, {"y": "—"}, {"y": ""}), 10, 6)
    assert result.summary["numpy_summary"] == {"mean_y": None, "std_y": None}
    assert result.summary["correlation"]["overall"]["status"] == "insufficient_data"


def test_no_valid_rows_raises():
    with pytest.raises(NoValidRowsError):
        analyze(raw_table({"x": "abc"}, {"group": "x"}), 10, 6)


def test_variant_6_data_matches_control_counts():
    result = analyze(read_pages(DATA_DIR), 20000, 6)
    assert result.summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    summary = result.group_summary
    assert list(summary["rows"]) == [9, 9, 8, 8]
    assert list(summary["known_y"]) == [8, 8, 8, 8]
    correlation = result.summary["correlation"]
    assert correlation["overall"]["pairs"] == 32
    assert correlation["by_group"]["group-4"]["status"] == "constant_input"
    assert "999999" not in set(result.clean["y"].astype(str))


def run_main(input_dir, output_dir):
    return main.main(["--input-dir", str(input_dir), "--output-dir", str(output_dir)])


def test_main_writes_four_files(tmp_path, capsys):
    output = tmp_path / "run_01"
    assert run_main(DATA_DIR, output) == 0
    assert sorted(path.name for path in output.iterdir()) == sorted(main.OUTPUT_FILES)
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 6
    assert summary["threshold"] == 20000
    clean = (output / "clean.csv").read_text(encoding="utf-8").splitlines()
    assert clean[0] == "source_file,card_index,record_id,observed_at,group,x,y"
    assert "page_2.html,13,V06-033,2026-10-21,group-1,12.0," in clean
    assert "Готово" in capsys.readouterr().out


def test_empty_rejected_file_has_header(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    for name in ("page_1.html", "page_2.html"):
        record_id = name.split(".")[0]
        html = page(card(record_id=record_id))
        (input_dir / name).write_text(html, encoding="utf-8")
    assert run_main(input_dir, tmp_path / "out") == 0
    rejected = (tmp_path / "out" / "rejected.csv").read_text(encoding="utf-8")
    assert rejected.strip() == (
        "source_file,card_index,record_id,observed_at,group,x,y,reason"
    )


def test_non_empty_output_dir_is_not_overwritten(tmp_path, capsys):
    output = tmp_path / "busy"
    output.mkdir()
    marker = output / "old.txt"
    marker.write_text("старий результат", encoding="utf-8")
    assert run_main(DATA_DIR, output) == 1
    assert marker.read_text(encoding="utf-8") == "старий результат"
    assert sorted(path.name for path in output.iterdir()) == ["old.txt"]
    assert "не порожній" in capsys.readouterr().err


def test_missing_input_file(tmp_path, capsys):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "page_1.html").write_text(page(card()), encoding="utf-8")
    assert run_main(input_dir, tmp_path / "out") == 1
    err = capsys.readouterr().err
    assert "page_2.html" in err
    assert "Traceback" not in err
    assert not (tmp_path / "out").exists()


def test_invalid_utf8(tmp_path, capsys):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "page_1.html").write_bytes(page(card()).encode("cp1251"))
    (input_dir / "page_2.html").write_text(page(card()), encoding="utf-8")
    assert run_main(input_dir, tmp_path / "out") == 1
    assert "UTF-8" in capsys.readouterr().err


def test_wrong_structure_in_file(tmp_path, capsys):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    for name in ("page_1.html", "page_2.html"):
        (input_dir / name).write_text("<html><body></body></html>", encoding="utf-8")
    assert run_main(input_dir, tmp_path / "out") == 1
    assert "структура" in capsys.readouterr().err


def test_no_valid_rows_writes_nothing(tmp_path, capsys):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    for name in ("page_1.html", "page_2.html"):
        html = page(card(x="abc"))
        (input_dir / name).write_text(html, encoding="utf-8")
    assert run_main(input_dir, tmp_path / "out") == 1
    assert "придатних" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_unknown_variant(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 1)
    assert run_main(DATA_DIR, tmp_path / "out") == 2
    assert "варіанта" in capsys.readouterr().err
