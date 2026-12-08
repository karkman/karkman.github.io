#!/usr/bin/env python3
"""
Fetch citation metrics from OpenAlex and update _data/cv.yml.

Updates the "Scholar Metrics" entry under "Impact Metrics": the h-index,
the i10-index, the total citation count, and the year. The rest of the
entry (wording, OpenAlex profile link) is preserved verbatim.

If the expected entry is not found, or the API returns empty metrics, the
script exits non-zero so the workflow fails loudly instead of silently
leaving stale numbers on the site.

Source: OpenAlex API (free, no auth); the author is looked up by ORCID iD.
"""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

ORCID_ID = "0000-0003-0983-3319"
CV_FILE = os.path.join(os.path.dirname(__file__), "..", "_data", "cv.yml")


def fetch_openalex_metrics():
    """Fetch live citation metrics from OpenAlex by ORCID iD."""
    url = f"https://api.openalex.org/authors?filter=orcid:{ORCID_ID}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode())

    results = data.get("results") or []
    if not results:
        raise RuntimeError(f"No OpenAlex author found for ORCID {ORCID_ID}")

    author = results[0]
    stats = author.get("summary_stats") or {}
    metrics = {
        "h_index": stats.get("h_index", 0),
        "i10_index": stats.get("i10_index", 0),
        "cited_by_count": author.get("cited_by_count", 0),
    }

    # Writing empty metrics into the CV would be worse than stale numbers.
    if not metrics["h_index"] or not metrics["cited_by_count"]:
        raise RuntimeError(
            f"OpenAlex returned empty metrics for {ORCID_ID}: {metrics}"
        )

    return metrics


def update_cv_yml(metrics):
    """Update the Scholar Metrics entry in _data/cv.yml in place."""
    with open(CV_FILE, "r") as f:
        content = f.read()

    year = datetime.now(timezone.utc).strftime("%Y")

    # Remember the old values so the log can show what actually changed.
    old_h = re.search(r"h-index: (\d+)", content)
    old_i = re.search(r"i10-index: (\d+)", content)
    old_c = re.search(r"Total citations: ([\d,]+)\+?", content)

    # Four surgical replacements. The year pattern is anchored on the
    # "Scholar Metrics" title so it cannot touch the year fields of other
    # entries (e.g. the docent title); the number patterns rely on being
    # unique in the file, which the count checks below enforce.
    substitutions = [
        (r'(- title: Scholar Metrics\n\s+year: ")\d{4}(")', rf"\g<1>{year}\g<2>"),
        (r"(h-index: )\d+", rf"\g<1>{metrics['h_index']}"),
        (r"(i10-index: )\d+", rf"\g<1>{metrics['i10_index']}"),
        (r"(Total citations: )[\d,]+\+?", rf"\g<1>{metrics['cited_by_count']}+"),
    ]

    for pattern, replacement in substitutions:
        content, count = re.subn(pattern, replacement, content)
        if count != 1:
            raise RuntimeError(
                f"Expected exactly 1 match for {pattern!r} in _data/cv.yml, "
                f"found {count} - the CV structure may have changed. "
                f"Nothing was written."
            )

    with open(CV_FILE, "w") as f:
        f.write(content)

    print(f"  h-index: {old_h.group(1) if old_h else '?'} -> {metrics['h_index']}")
    print(f"  i10-index: {old_i.group(1) if old_i else '?'} -> {metrics['i10_index']}")
    print(f"  Total citations: {old_c.group(1) if old_c else '?'} -> {metrics['cited_by_count']}")
    print(f"  Year: {year}")


def main():
    print(f"Fetching OpenAlex metrics for ORCID {ORCID_ID}...")
    metrics = fetch_openalex_metrics()
    print(
        f"OpenAlex: h-index={metrics['h_index']}, "
        f"i10-index={metrics['i10_index']}, "
        f"cited_by_count={metrics['cited_by_count']}"
    )
    print("Updating _data/cv.yml:")
    update_cv_yml(metrics)


if __name__ == "__main__":
    try:
        main()
        print("Successfully updated CV metrics")
    except Exception as e:
        print(f"Error updating metrics: {e}", file=sys.stderr)
        sys.exit(1)