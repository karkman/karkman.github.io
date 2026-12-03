#!/usr/bin/env python3
import json
import os
import re
import time
import urllib.request

# ORCID ID for Antti Karkman
orcid_id = "0000-0003-0983-3319"
url = f"https://pub.orcid.org/v3.0/{orcid_id}/works"

print(f"Fetching works for ORCID: {orcid_id}")
req = urllib.request.Request(url, headers={"Accept": "application/json"})
with urllib.request.urlopen(req, timeout=30) as response:
    data = json.loads(response.read().decode())

# Collect unique DOI and work type information from the main ORCID data
doi_to_type = {}
doi_to_title = {}

for group in data.get("group", []):
    for work in group.get("work-summary", []):
        work_type = work.get("type")

        doi = None
        for ext_id in work.get("external-ids", {}).get("external-id", []):
            if ext_id.get("external-id-type", "").lower() == "doi":
                raw_doi = ext_id.get("external-id-value")
                if raw_doi:
                    doi = raw_doi.strip()
                    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.I)
                    doi = doi.lower()
                    break

        if doi and doi not in doi_to_type:
            doi_to_type[doi] = work_type
            title = work.get("title", {}).get("title", {}).get("value", "No title")
            doi_to_title[doi] = title

print(f"Found {len(doi_to_type)} unique works with DOIs")
preprints = [doi for doi, type_ in doi_to_type.items() if type_ == "preprint"]
book_chapters = [doi for doi, type_ in doi_to_type.items() if type_ == "book-chapter"]
print(f"Found {len(preprints)} preprints and {len(book_chapters)} book chapters")

bibtex_entries = []
failed_dois = []
used_keys = set()

for doi, work_type in doi_to_type.items():
    try:
        req = urllib.request.Request(
            f"https://api.crossref.org/works/{doi}/transform/application/x-bibtex",
            headers={"Accept": "application/x-bibtex"},
        )
        with urllib.request.urlopen(req, timeout=30) as response:
            bib = response.read().decode().strip()

        # Crossref derives many keys from author and year. Use the DOI suffix instead
        # so different publications with the same surname/year cannot collide.
        doi_suffix = re.sub(r"[^A-Za-z0-9]+", "_", doi).strip("_")
        unique_key = f"Karkman_{doi_suffix}"
        base_key = unique_key
        counter = 2
        while unique_key in used_keys:
            unique_key = f"{base_key}_{counter}"
            counter += 1
        used_keys.add(unique_key)

        key_match = re.match(r"^(@[A-Za-z]+\{)([^,]+)", bib)
        if key_match:
            bib = bib[: key_match.start(2)] + unique_key + bib[key_match.end(2):]

        if bib.endswith("}"):
            bib = bib[:-1].rstrip()

            if work_type == "preprint":
                bib += ",\n  note = {Preprint}"
            elif work_type == "book-chapter":
                bib += ",\n  note = {Book Chapter}"

            bib += ",\n  altmetric={true},\n  dimensions={true}\n}"

        bibtex_entries.append(bib)
        print(f"Fetched bib for DOI: {doi} (type: {work_type})")
    except Exception as e:
        failed_dois.append(doi)
        print(f"Failed to fetch {doi}: {e}")

    time.sleep(0.1)

if failed_dois:
    raise RuntimeError(
        f"Refusing to replace the bibliography; failed to fetch {len(failed_dois)} DOI(s): "
        + ", ".join(failed_dois)
    )

if bibtex_entries:
    os.makedirs("_bibliography", exist_ok=True)
    bibliography = "\n\n".join(bibtex_entries)

    if len(re.findall(r"^@[A-Za-z]+\{([^,]+)", bibliography, flags=re.M)) != len(set(re.findall(r"^@[A-Za-z]+\{([^,]+)", bibliography, flags=re.M))):
        raise RuntimeError("Generated bibliography contains duplicate citation keys")

    with open("_bibliography/papers.bib", "w", encoding="utf-8") as f:
        f.write(bibliography)

    print(f"Successfully updated _bibliography/papers.bib with {len(bibtex_entries)} publications.")
    if preprints:
        print(f"Note: {len(preprints)} preprints were marked in the bibliography")
    if book_chapters:
        print(f"Note: {len(book_chapters)} book chapters were marked in the bibliography")
else:
    raise RuntimeError("No publications found.")
