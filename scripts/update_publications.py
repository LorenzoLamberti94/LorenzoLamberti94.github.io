#!/usr/bin/env python3
"""Add missing Google Scholar records to Hugo without rewriting existing pages.

    python3 scripts/update_publications.py --dry-run
    python3 scripts/update_publications.py
    python3 scripts/update_publications.py --csv citations.csv

The original Scholar sync was inspired by Alessio Tonioni's update_publications.py.
"""
import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.error import URLError
from urllib.request import urlopen

import yaml
from lxml import etree, html

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "data/authors/lorenzo-lamberti.yaml"
PUBLICATIONS = ROOT / "content/publications"
SCHOLAR = "https://scholar.google.com/citations"


def title_key(title):
    normalized = unicodedata.normalize("NFKD", title.casefold())
    return "".join(c for c in normalized if c.isalnum())


def publication(title, authors, venue, year, scholar_id=None):
    """Keep incomplete records editable but out of the published site."""
    if not title_key(title):
        raise ValueError("Missing publication title")
    if year and not re.fullmatch(r"[12]\d{3}", year):
        raise ValueError(f"Unexpected year {year!r} for {title}")

    page = {"title": title, "authors": authors}
    if year:
        page["date"] = f"{year}-01-01"
    if venue:
        page["publication"] = {"name": venue}
    if not (authors and year and venue) or re.search(r"…|\.{3}", " ".join([title, venue, *authors])):
        page["draft"] = True

    arxiv = re.search(r"arxiv(?:\s*:\s*|\.org/abs/)(\d{4}\.\d{4,5})", venue, re.I)
    if arxiv:
        page["publication_types"] = ["article"]
        page["hugoblox"] = {"ids": {"arxiv": arxiv[1]}}
    elif re.search(r"\b(conference|workshop|symposium|proceedings)\b", venue, re.I):
        page["publication_types"] = ["paper-conference"]
    elif re.search(r"\b(journal|transactions|letters)\b", venue, re.I):
        page["publication_types"] = ["article-journal"]

    if scholar_id:
        page["scholar_id"] = scholar_id
        query = urlencode({"view_op": "view_citation", "user": scholar_id.split(":")[0],
                           "citation_for_view": scholar_id})
        page["links"] = [{"label": "Scholar", "url": f"{SCHOLAR}?{query}"}]
    return page


def parse_profile(data, user):
    # Parse bytes so Scholar's declared character set (sometimes ISO-8859-1) is honored.
    doc = html.fromstring(data)
    rows = doc.find_class("gsc_a_tr")
    if not rows:
        raise ValueError("No papers found. If Scholar requests verification, use --csv or --html.")
    pages = []
    for row in rows:
        titles = row.find_class("gsc_a_at")
        fields = row.find_class("gs_gray")
        years = row.find_class("gsc_a_y")
        if not titles or len(fields) < 2 or not years:
            raise ValueError("Unrecognized Scholar publication row")
        link = titles[0]
        params = parse_qs(urlsplit(link.get("href", "")).query)
        record_id = params.get("citation_for_view", [""])[0]
        if not re.fullmatch(re.escape(user) + r":[\w-]+", record_id):
            raise ValueError(f"Expected a Scholar record for {user}, got {record_id!r}")
        authors = [a.strip() for a in fields[0].text_content().split(",") if a.strip()]
        year = years[0].text_content().strip()
        venue = " ".join(fields[1].text_content().split())
        if year:
            venue = re.sub(r",\s*" + year + "$", "", venue)
        pages.append(publication(link.text_content().strip(), authors, venue, year, record_id))
    more = doc.get_element_by_id("gsc_bpf_more", None)
    return pages, more is not None and "disabled" not in more.attrib


def fetch_profile(user):
    pages = []
    seen = set()
    while True:
        query = urlencode({"user": user, "hl": "en", "pagesize": 100, "cstart": len(pages)})
        try:
            with urlopen(f"{SCHOLAR}?{query}", timeout=25) as response:
                batch, more = parse_profile(response.read(), user)
        except URLError as exc:
            raise ValueError(f"Cannot load Scholar ({exc.reason}). Try --csv or --html.") from exc
        ids = {p["scholar_id"] for p in batch}
        if not ids - seen:
            raise ValueError("Scholar repeated a page. Use a complete export with --csv.")
        seen.update(ids)
        pages.extend(batch)
        if not more:
            return pages


def parse_csv(stream):
    """Google Scholar exports 'Family, Given; Family, Given' in the Authors column."""
    reader = csv.DictReader(stream)
    required = {"Title", "Authors", "Publication", "Year"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Expected a Google Scholar CSV with Title, Authors, Publication and Year")
    pages = []
    for row in reader:
        if any(row[key] is None for key in required):
            raise ValueError(f"Incomplete CSV row {reader.line_num}")
        authors = []
        for name in row["Authors"].split(";"):
            family, _, given = name.partition(",")
            if name.strip():
                authors.append(f"{given.strip()} {family.strip()}".strip())
        page = publication(row["Title"].strip(), authors, row["Publication"].strip(),
                           row["Year"].strip())
        for column, key in (("Volume", "volume"), ("Number", "issue"), ("Pages", "pages"),
                            ("Publisher", "publisher")):
            if row.get(column) and row[column].strip():
                page.setdefault("publication", {})[key] = row[column].strip()
        pages.append(page)
    if not pages:
        raise ValueError("The Scholar export is empty")
    return pages


def existing_pages(folder):
    for path in folder.rglob("*.md"):
        if path.name == "_index.md":
            continue
        text = path.read_text(encoding="utf-8-sig")
        header = re.match(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
        if not header:
            raise ValueError(f"Missing YAML front matter in {path}")
        page = yaml.safe_load(header[1])
        if not isinstance(page, dict) or not isinstance(page.get("title"), str):
            raise ValueError(f"Missing title in {path}")
        yield page


def add_publications(pages, folder, dry_run=False):
    existing = list(existing_pages(folder))
    keys = {title_key(page["title"]) for page in existing}
    ids = {page["scholar_id"] for page in existing if page.get("scholar_id")}

    added = drafts = 0
    planned = set()
    for page in pages:
        key = title_key(page["title"])
        if key in keys or page.get("scholar_id") in ids:
            continue
        keys.add(key)
        if page.get("scholar_id"):
            ids.add(page["scholar_id"])

        surname = page["authors"][0].split()[-1] if page["authors"] else "paper"
        label = surname + " " + " ".join(page["title"].split()[:4])
        ascii_label = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
        slug = re.sub("[^a-z0-9]+", "-", ascii_label.lower())[:76].strip("-") or "paper"
        year = page["date"][:4] if "date" in page else "undated"
        stem = f"{slug}-{year}"
        dest = folder / stem
        suffix = 2
        while dest in planned or dest.exists() or dest.is_symlink():
            dest = folder / f"{stem}-{suffix}"
            suffix += 1
        planned.add(dest)
        if not dry_run:
            data = yaml.safe_dump(page, allow_unicode=True, default_flow_style=False, sort_keys=False)
            dest.mkdir(parents=True)
            with (dest / "index.md").open("x", encoding="utf-8") as f:
                f.write(f"---\n{data}---\n")
        added += 1
        drafts += bool(page.get("draft"))
        print(f"{'Draft' if page.get('draft') else 'Paper'}: {dest.name}/index.md")

    action = "would add" if dry_run else "added"
    print(f"{len(pages)} records, {len(pages) - added} already present, {action} {added} ({drafts} drafts).")
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--csv", type=Path, help="Use a Google Scholar CSV export")
    source.add_argument("--html", type=Path, help="Use a saved Google Scholar profile")
    parser.add_argument("--dry-run", action="store_true", help="Report additions without writing")
    args = parser.parse_args()
    try:
        if args.csv:
            with args.csv.open(encoding="utf-8-sig", newline="") as f:
                pages = parse_csv(f)
        else:
            profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
            user = profile["ids"]["google_scholar"]
            if args.html:
                pages, more = parse_profile(args.html.read_bytes(), user)
                if more:
                    print("Warning: saved profile has more rows. Importing only visible papers.", file=sys.stderr)
            else:
                pages = fetch_profile(user)
        add_publications(pages, PUBLICATIONS, args.dry_run)
    except (OSError, ValueError, KeyError, csv.Error, yaml.YAMLError, etree.ParserError) as exc:
        parser.exit(1, f"Scholar import failed: {exc}\n")


if __name__ == "__main__":
    main()
