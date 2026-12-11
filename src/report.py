"""Render the README and the written report from their templates and results/summary.json.

    docs/README_template.md    ->  README.md
    report/report_template.md  ->  report/report.md

A template is ordinary Markdown with placeholders such as
{s[q1][best_multiplier]:.1f}. `s` is the dictionary loaded from
results/summary.json and `t` is a dictionary of Markdown tables built from that
same dictionary. So every number in the README and in the report is filled in
by code and can be looked up in summary.json under the key written in the template.

The written report is submitted on Brightspace, so the report/ folder is not kept
in the public repository. A template that is not there is skipped.

Run `python -m src.report` after `python -m src.build`.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "summary.json"
# template -> output
OUTPUTS = {
    ROOT / "docs" / "README_template.md": ROOT / "README.md",
    ROOT / "report" / "report_template.md": ROOT / "report" / "report.md",
}

CATEGORY_NAMES = {"desert": "desert", "data_center": "data center"}


def markdown_table(headers, rows):
    """Return a Markdown table as one string.

    `rows` is a list of lists of text that is already formatted. The first
    column is left-aligned (names), all other columns are right-aligned (numbers).
    """
    alignment = ["---"] + ["---:" for header in headers[1:]]
    lines = ["| " + " | ".join(headers) + " |",
             "| " + " | ".join(alignment) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def no_wrap(text):
    """Replace spaces by non-breaking spaces so a short name stays on one line in a table cell."""
    return text.replace(" ", "\u00a0")


def q1_table(s):
    """Q1 result: one row per site, ranked by space multiplier, with its two factors."""
    parts = s["q1"]["decomposition"]["by_site"]
    rows = [
        [no_wrap(site), no_wrap(CATEGORY_NAMES[row["category"]]), f"{row['mean_kwh']:.2f}",
         f"{row['space_multiplier']:.1f}×",
         no_wrap(f"{parts[site]['geometry_factor']:.1f} × {parts[site]['weather_factor']:.2f}"),
         f"{row['leo_multiplier']:.1f}×", f"{row['capacity_factor']:.1%}"]
        for site, row in s["q1"]["by_site"].items()
    ]
    headers = ["Site", "Category", "Ground energy (kWh/m²/day)", "Space multiplier",
               "= geometry × weather", "65%-sunlit orbit", "Capacity factor"]
    return markdown_table(headers, rows)


def q2_table(s):
    """Q2 result: seasonal and day-to-day variability per site, in the Q1 site order."""
    rows = []
    for site in s["q1"]["by_site"]:
        row = s["q2"]["by_site"][site]
        rows.append([no_wrap(site), f"{row['best_worst_ratio']:.1f}", f"{row['cv']:.2f}",
                     f"{row['p10_share_of_mean']:.0%}", f"{row['longest_low_run_days']}",
                     f"{row['worst_week_share_of_mean']:.0%}"])
    headers = ["Site", "Best ÷ worst month", "CV of daily energy", "10th-percentile day",
               "Longest low-sun streak (days)", "Worst 7-day window"]
    return markdown_table(headers, rows)


def crosscheck_table(s):
    """Agreement between Open-Meteo and NASA POWER for the cross-checked sites."""
    rows = [
        [no_wrap(site), f"{row['days']:,}", f"{row['open_meteo_mean']:.2f}", f"{row['nasa_mean']:.2f}",
         no_wrap(f"{row['bias']:+.2f} ({row['bias_percent']:+.1f}%)"), f"{row['mae']:.2f}",
         f"{row['correlation']:.3f}",
         no_wrap(f"{row['multiplier_open_meteo']:.2f}× → {row['multiplier_nasa']:.2f}×")]
        for site, row in s["crosscheck"]["by_site"].items()
    ]
    headers = ["Site", "Days", "Open-Meteo mean", "NASA POWER mean", "Bias", "Mean abs. error",
               "Pearson r", "Space multiplier (Open-Meteo → NASA)"]
    return markdown_table(headers, rows)


def q3_sensitivity_table(s):
    """How the projected year for the 10,000-launch target depends on the model and the data used."""
    q3 = s["q3"]
    models = q3["models"]
    rows = []
    for label, window in q3["windows"].items():
        r2 = f"{models['exponential']['r2_counts']:.2f}" if label == "all complete years" else ""
        rows.append([f"Exponential, {label} ({window['first_year']}–{q3['fit_last_year']})",
                     f"{window['points']}", f"×{window['growth_factor']:.2f} per year", r2,
                     f"{window['year_reached']:.1f}"])
    rows.append(["Exponential, without the suborbital prototype flights", f"{q3['fit_points']}",
                 f"×{q3['orbital_only_growth_factor']:.2f} per year", "",
                 f"{q3['orbital_only_year_reached_host']:.1f}"])
    rows.append([f"Exponential, {q3['partial_year']} added at its pace so far", f"{q3['fit_points'] + 1}",
                 f"×{q3['with_partial_growth_factor']:.2f} per year", "",
                 f"{q3['with_partial_year_reached_host']:.1f}"])
    rows.append(["Linear, all complete years", f"{q3['fit_points']}",
                 f"+{models['linear']['slope']:.1f} launches per year", f"{models['linear']['r2_counts']:.2f}",
                 f"{models['linear']['year_reached']:.0f}"])
    headers = ["Model and data", "Points", "Growth", "R² on counts",
               f"Year {q3['target_host']:,.0f} launches/yr is reached"]
    return markdown_table(headers, rows)


def torch_table(s):
    """Test-set errors of the three daily-energy models."""
    rows = [[row["label"], f"{row['rmse']:.2f}", f"{row['mae']:.2f}"]
            for row in s["torch"]["scores"].values()]
    headers = ["Model", "Test RMSE (kWh/m²/day)", "Test MAE (kWh/m²/day)"]
    return markdown_table(headers, rows)


def build_tables(s):
    """Return the dict of Markdown tables that the template refers to as {t[name]}.

    The cross-check and PyTorch tables exist only if those optional steps ran.
    """
    tables = {
        "q1": q1_table(s),
        "q2": q2_table(s),
        "q3_sensitivity": q3_sensitivity_table(s),
    }
    if s["crosscheck"]["available"]:
        tables["crosscheck"] = crosscheck_table(s)
    if s["torch"]["available"]:
        tables["torch"] = torch_table(s)
    return tables


def edited_by_hand(output_path, input_paths, new_text):
    """Return True if the output file holds changes that a new rendering would throw away.

    That is the case when the file differs from the text about to be written
    although it was saved after all of its inputs (the template and
    summary.json): a person must have changed it after the last rendering.
    Editing the rendered file instead of its template is an easy mistake, so
    render() stops in that case instead of silently overwriting the edit.
    """
    if not output_path.exists():
        return False
    if output_path.read_text(encoding="utf-8") == new_text:
        return False
    newest_input = max(path.stat().st_mtime for path in input_paths)
    return output_path.stat().st_mtime > newest_input


def render(template_path, output_path, summary):
    """Fill one template with the numbers from the summary and write the result.

    str.format does the work: a placeholder such as {s[q3][growth_factor]:.2f}
    looks up summary["q3"]["growth_factor"] and formats it with two decimals. If
    the template asks for a key that the last build did not produce (for example
    because PyTorch was not installed), the script stops with a message instead
    of writing a broken file. It also stops if the output file was edited by
    hand after the last rendering (see edited_by_hand).
    """
    template = template_path.read_text(encoding="utf-8")
    try:
        text = template.format(s=summary, t=build_tables(summary))
    except (KeyError, IndexError) as error:
        raise SystemExit(f"{output_path.name} not rendered: {error!r} is missing from "
                         "results/summary.json. Run `python -m src.build` first (the full "
                         "report needs PyTorch and the NASA POWER cache).")
    if edited_by_hand(output_path, [template_path, SUMMARY_PATH], text):
        raise SystemExit(f"{output_path.relative_to(ROOT)} was changed by hand after it was rendered, "
                         "so it is NOT overwritten. Move the change into "
                         f"{template_path.relative_to(ROOT)} (or delete the changed file) and run this again.")
    output_path.write_text(text, encoding="utf-8")
    print(f"wrote {output_path.relative_to(ROOT)} ({len(text.split())} words)")


def main():
    """Load results/summary.json once and render every template in OUTPUTS that exists.

    The report template lives in report/, which is not part of the public
    repository, so a missing template is skipped with a message instead of
    being an error.
    """
    with open(SUMMARY_PATH, encoding="utf-8") as f:
        summary = json.load(f)
    for template_path, output_path in OUTPUTS.items():
        if template_path.exists():
            render(template_path, output_path, summary)
        else:
            print(f"skipped {output_path.relative_to(ROOT)}: "
                  f"{template_path.relative_to(ROOT)} is not in this copy")


if __name__ == "__main__":
    main()
