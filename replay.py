"""Rebuild the curated H5 worksheet and replay selected primary-data checks."""

import argparse
from contextlib import closing
from hashlib import sha256
from io import BytesIO
from itertools import pairwise
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import mean
import sys
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import Request, urlopen

from openpyxl import load_workbook
from openpyxl.comments import Comment

PACKAGE = Path(__file__).resolve().parent
FIGURE_4 = "zenodo-21177115-4.xlsx"
FIGURE_5 = "zenodo-21177115-5.xlsx"
FIGURE_S4 = "zenodo-21177115-S4.xlsx"
FIGURE_S5 = "zenodo-21177115-S5.xlsx"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_atomic(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        staging = Path(handle.name)
    try:
        staging.write_bytes(data)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


def load_sources(manifest, cache, offline):
    cache.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, source in manifest.items():
        path = cache / name
        cached = path.is_file()
        size = source["bytes"]
        if cached:
            with path.open("rb") as handle:
                data = handle.read(size + 1)
        else:
            require(not offline, f"Offline source missing: {path}")
            print(f"Fetching {name}", flush=True)
            request = Request(source["url"], headers={"User-Agent": "Aptifold-H5-Replay/1.0"})
            try:
                with urlopen(request, timeout=45) as response:
                    data = response.read(size + 1)
            except (URLError, OSError) as error:
                raise ValueError(f"Could not fetch {name}. See sources.json for the pinned URL.") from error
        require(
            len(data) == size and sha256(data).hexdigest() == source["sha256"],
            f"Pinned size or SHA-256 mismatch: {name}",
        )
        if not cached:
            write_atomic(path, data)
        result[name] = data
    return result


def read_numeric(values, count, label):
    require(len(values) == count, f"Unexpected sample count: {label}")
    require(
        all(type(value) in (int, float) and isfinite(value) and value >= 0 for value in values),
        f"Expected finite nonnegative observations: {label}",
    )
    return values


def check_washout(sheet):
    panel = list(sheet.iter_rows(min_row=66, max_row=81, min_col=7, max_col=12, values_only=True))
    require((panel[0][0], panel[8][0]) == ("24 hrs", "48 hrs"), "Fig. 4c time labels changed")
    require(sheet["L1"].value == "Normalized to APOE3 0hrs", "Fig. 4c normalization header changed")
    checks = []
    for group, first, finding, expected in (
        ("APOE3", 0, "P1.F6", 31.875360542956277),
        ("APOE4", 4, "P1.F7", 8.052505135478027),
    ):
        require(panel[first][1] == panel[first + 8][1] == group, f"Fig. 4c genotype changed: {group}")
        start = read_numeric([row[5] for row in panel[first:first + 4]], 4, f"{group} 24 h")
        end = read_numeric([row[5] for row in panel[first + 8:first + 12]], 4, f"{group} 48 h")
        start_mean, end_mean = mean(start), mean(end)
        require(start_mean > 0, f"Zero washout mean for {group}")
        retained = end_mean / start_mean
        loss = 100 * (1 - retained)
        require(isclose(loss, expected, rel_tol=0, abs_tol=1e-10), f"Fig. 4c loss changed: {group}")
        checks.append({
            "finding": finding,
            "genotype": f"{group}/{group.removeprefix('APOE')}",
            "at_washout_cells": f"L{66 + first}:L{69 + first}",
            "at_washout_normalized_values": start,
            "after_24h_cells": f"L{74 + first}:L{77 + first}",
            "after_24h_normalized_values": end,
            "n_per_timepoint": 4,
            "mean_at_washout": start_mean,
            "mean_24h_later": end_mean,
            "fraction_retained": retained,
            "percent_lost": loss,
        })
    return checks


def check_donor_reporter(sheet):
    columns = list(zip(*sheet.iter_rows(max_row=5, max_col=4, values_only=True)))
    checks = []
    for pair, n, finding, expected in ((1, 3, "P1.F1", 26.7), (2, 4, "P1.F2", 45.3)):
        control, variant = columns[2 * (pair - 1):2 * pair]
        expected_labels = (f"Donor #{pair} APOE3", f"Donor #{pair} APOE4")
        require((control[0], variant[0]) == expected_labels, "Fig. 4d donor label changed")
        apoe3 = read_numeric([v for v in control[1:] if v is not None], n, expected_labels[0])
        apoe4 = read_numeric([v for v in variant[1:] if v is not None], n, expected_labels[1])
        e3_mean, e4_mean = mean(apoe3), mean(apoe4)
        require(e3_mean > 0, f"Zero APOE3 mean in Fig. 4d pair {pair}")
        reduction = 100 * (1 - e4_mean / e3_mean)
        require(round(reduction, 1) == expected, f"Fig. 4d descriptive reduction changed in pair {pair}")
        first_col = "AC"[pair - 1]
        last_col = "BD"[pair - 1]
        checks.append({
            "finding": finding,
            "workbook_cells": f"{first_col}2:{last_col}{n + 1}",
            "workbook_column_labels": list(expected_labels),
            "apoe3_reporter_values": apoe3,
            "apoe4_reporter_values": apoe4,
            "observations_per_genotype": n,
            "apoe3_mean": e3_mean,
            "apoe4_mean": e4_mean,
            "percent_lower_in_apoe4": reduction,
        })
    return checks


def check_reporter_series(data, sheet_name, schedule, groups, auc_findings=()):
    with closing(load_workbook(BytesIO(data), read_only=True, data_only=True)) as book:
        cells = list(book[sheet_name].values)
    require([row[0] for row in cells] == ["Time", *schedule], f"Unexpected time values: {sheet_name}")
    aucs = {}
    for group in groups:
        indices = [cells[0].index(f"{group} {number}") for number in range(1, 5)]
        for row in cells[1:]:
            read_numeric([row[i] for i in indices], 4, f"{sheet_name}, {group}, time {row[0]}")
        if auc_findings:
            aucs[group] = [
                sum((right[0] - left[0]) * (right[i] + left[i]) / 2
                    for left, right in pairwise(cells[1:]))
                for i in indices
            ]
    check = {
        "workbook_time_values": schedule,
        "time_cells": f"A2:A{len(cells)}",
        "traces_per_group": {group: 4 for group in groups},
    }
    if auc_findings:
        vehicle_mean = mean(aucs[groups[0]])
        require(vehicle_mean > 0, f"Zero vehicle AUC in {sheet_name}")
        check["replicate_aucs"] = aucs
        check["vehicle_group"] = groups[0]
        check["mean_auc_by_group"] = {group: mean(values) for group, values in aucs.items()}
        check["treatment_percent_change"] = {
            finding: {"group": group, "percent": 100 * (mean(aucs[group]) / vehicle_mean - 1)}
            for group, finding in zip(groups[1:], auc_findings, strict=True)
        }
    return check


def check_uptake(sheet):
    rows = list(sheet.iter_rows(max_row=121, max_col=11, values_only=True))
    require(rows[0][4] == "Syn488 Intensity/ Nuclear Area", "Fig. 5e intensity header changed")
    require(rows[0][10] == "Normalized", "Fig. 5e normalization header changed")
    means = {}
    normalized = {}
    for group, start, summary in (("APOE3", 2, 2), ("APOE4", 32, 8), ("MBCD", 92, 20)):
        replicates = []
        for n in range(6):
            first = start + 5 * n - 1
            require(rows[first][0] == f"{group} {n + 1}", f"Fig. 5e replicate label changed: {group}")
            images = [row[4] for row in rows[first:first + 5]]
            replicates.append(mean(read_numeric(images, 5, f"Fig. 5e {group} {n + 1}")))
        require(rows[summary - 1][6] == group, f"Fig. 5e summary label changed: {group}")
        means[group] = replicates
        normalized[group] = read_numeric([row[10] for row in rows[summary - 1:summary + 5]], 6, group)
    apoe3_mean = mean(means["APOE3"])
    require(apoe3_mean > 0, "Zero APOE3 mean in Fig. 5e")
    for group, numbers in means.items():
        require(all(isclose(value / apoe3_mean, marked, rel_tol=0, abs_tol=1e-12)
                    for value, marked in zip(numbers, normalized[group], strict=True)),
                f"Fig. 5e normalization mismatch for {group}")
    vehicle_mean, treatment_mean = mean(normalized["APOE4"]), mean(normalized["MBCD"])
    require(vehicle_mean > 0, "Zero APOE4 vehicle mean in Fig. 5e")
    return {
        "finding": "P1.F8",
        "vehicle_normalized_cells": "K8:K13",
        "treatment_normalized_cells": "K20:K25",
        "raw_syn488_per_nuclear_area_cells": {"APOE3": "E2:E31", "APOE4": "E32:E61", "MBCD": "E92:E121"},
        "vehicle_mean_normalized": vehicle_mean,
        "treatment_mean_normalized": treatment_mean,
        "percent_change": 100 * (treatment_mean / vehicle_mean - 1),
    }


def build_worksheet(template, evidence):
    with closing(load_workbook(BytesIO(template))) as book:
        sheet = book["Submission"]
        headers = list(next(sheet.values))
        require(evidence["columns"] == headers, "Official template columns differ from the evidence file")
        require(len(evidence["records"]) == 23, "Expected five paper and eighteen finding rows")
        sheet["A2"] = evidence["hypothesis"]
        for row, record in enumerate(evidence["records"], start=3):
            for column, name in enumerate(headers, start=1):
                if name in record["cells"]:
                    sheet.cell(row, column, record["cells"][name])
            for name, url in record["links"].items():
                sheet.cell(row, headers.index(name) + 1).hyperlink = url
            for note in record["notes"]:
                for name in note["columns"]:
                    sheet.cell(row, headers.index(name) + 1).comment = Comment(note["text"], "Aptifold")
        for label, value, _ in book["Method"].iter_rows(max_col=3):
            if label.value in ("Who did the work", "Model and version"):
                value.value = evidence.get("method", {}).get(label.value)
        data = BytesIO()
        book.save(data)
        return data.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use the existing verified source cache.")
    parser.add_argument("--output", type=Path, default=Path("replay-output"),
                        help="Directory for source downloads and generated files.")
    args = parser.parse_args()

    manifest = json.loads((PACKAGE / "sources.json").read_text(encoding="utf-8"))
    evidence = json.loads((PACKAGE / "evidence.json").read_text(encoding="utf-8"))
    sources = load_sources(manifest, args.output / "sources", args.offline)
    with closing(load_workbook(BytesIO(sources[FIGURE_4]), data_only=True)) as book:
        washout = check_washout(book["Fig. 4c"])
        donors = check_donor_reporter(book["Fig. 4d"])
    with closing(load_workbook(BytesIO(sources[FIGURE_5]), read_only=True, data_only=True)) as book:
        uptake = check_uptake(book["Fig. 5e"])
    verification = {
        "source_sha256": {name: source["sha256"] for name, source in manifest.items()},
        "figure_4c_post_washout": {"source": FIGURE_4, "sheet": "Fig. 4c", "groups": washout},
        "figure_4d_dq_bsa": {"source": FIGURE_4, "sheet": "Fig. 4d", "groups": donors},
        "figure_5b_reporter_auc": {
            "source": FIGURE_5,
            "sheet": "Fig. 5b Overtime",
            **check_reporter_series(sources[FIGURE_5], "Fig. 5b Overtime", list(range(24)),
                                    ("E4", "E4 2HBCD", "E4 MBCD"), ("P1.F4", "P1.F5")),
        },
        "figure_5e_uptake": {"source": FIGURE_5, "sheet": "Fig. 5e", **uptake},
        "figure_s4e_time_values": {
            "source": FIGURE_S4,
            "sheet": "Fig. S4e (Incucyte)",
            "finding": "P1.F3",
            **check_reporter_series(
                sources[FIGURE_S4], "Fig. S4e (Incucyte)", list(range(13)), ("E3", "E4"),
            ),
        },
        "figure_s5c_time_values": {
            "source": FIGURE_S5,
            "sheet": "Fig. S5c",
            "finding": "P1.F9",
            **check_reporter_series(sources[FIGURE_S5], "Fig. S5c", list(range(0, 25, 2)),
                                    ("APOE4", "APOE4 + MBCD"), ("P1.F9",)),
        },
    }
    workbook = build_worksheet(sources["submission_template.xlsx"], evidence)
    write_atomic(args.output / "H5-submission-draft.xlsx", workbook)
    write_atomic(args.output / "verification.json",
                 (json.dumps(verification, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    for check in washout:
        print(f"{check['genotype']} lost {check['percent_lost']:.1f}% of normalized signal after washout")
    print(f"Wrote the H5 draft worksheet and verification.json in {args.output}")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as error:
        sys.exit(f"Replay stopped: {error}")
