"""Tests for src/report.py: the Markdown table helper and the guard against overwriting hand edits."""

import os

from src import report


def test_markdown_table_layout():
    table = report.markdown_table(["Site", "Value"], [["A", "1.0"], ["B", "2.0"]])
    assert table.splitlines() == ["| Site | Value |", "| --- | ---: |", "| A | 1.0 |", "| B | 2.0 |"]


def test_edited_by_hand_only_when_the_output_is_newer_and_different(tmp_path):
    template = tmp_path / "template.md"
    output = tmp_path / "output.md"
    template.write_text("template", encoding="utf-8")
    assert not report.edited_by_hand(output, [template], "new text")      # no output file yet

    output.write_text("old text", encoding="utf-8")
    os.utime(template, (1000, 1000))                                      # template saved first
    os.utime(output, (2000, 2000))                                        # output saved later
    assert report.edited_by_hand(output, [template], "new text")          # changed after rendering
    assert not report.edited_by_hand(output, [template], "old text")      # same text: nothing to lose

    os.utime(template, (3000, 3000))                                      # template edited after the output
    assert not report.edited_by_hand(output, [template], "new text")      # an ordinary re-render
