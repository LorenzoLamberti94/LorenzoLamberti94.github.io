"""Unattended import of complete papers. Never rewrite an existing Hugo page."""
import argparse
import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

import yaml
from lxml import etree

from update_publications import (PROFILE, PUBLICATIONS, add_publications, existing_pages,
                                 fetch_profile, publication, title_key)


def read_json(url):
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=25) as response:
        return json.load(response)


def doi_of(page):
    return (page.get("doi") or page.get("hugoblox", {}).get("ids", {}).get("doi") or "").lower()


def orcid_papers(orcid, existing):
    # Only follow DOIs listed on the owner's ORCID record. Use Crossref for authors.
    works = read_json(f"https://pub.orcid.org/v3.0/{orcid}/works")
    titles = {title_key(p["title"]) for p in existing}
    dois = {doi_of(p) for p in existing}
    for group in works["group"]:
        for work in group["work-summary"]:
            if work["type"] not in ("conference-paper", "journal-article", "preprint"):
                continue
            title = work["title"]["title"]["value"]
            if title_key(title) in titles or re.match(r"corrections? to |erratum|retraction", title, re.I):
                continue
            doi = next((x["external-id-value"].lower() for x in work["external-ids"]["external-id"]
                        if x["external-id-type"] == "doi" and x["external-id-relationship"] == "self"), "")
            if doi in dois or not re.fullmatch(r"10\.\d{4,9}/[a-z0-9./_();:-]+", doi):
                continue
            record = read_json("https://api.crossref.org/works/" + quote(doi, safe=""))["message"]
            if record["DOI"].lower() != doi or title_key(record["title"][0]) != title_key(title):
                continue
            authors = [" ".join(filter(None, [a.get("given"), a.get("family") or a.get("name")]))
                       for a in record.get("author", [])]
            if not all(authors):
                continue
            venue = next(iter(record.get("container-title", [])), "")
            year = str(record["published"]["date-parts"][0][0])
            page = publication(title, authors, venue, year)
            page["hugoblox"] = {"ids": {"doi": doi}}
            yield page
            dois.add(doi)
            break


def abbreviate_authors(page):
    # Scholar can replace the tail of a long list with a separate ellipsis.
    authors = page["authors"]
    if len(authors) > 1 and authors[-1] in ("...", "…") and page.get("scholar_id"):
        return publication(page["title"], authors[:-1] + ["et al."],
                           page.get("publication", {}).get("name", ""),
                           page.get("date", "")[:4], page["scholar_id"])
    return page


def eligible(page):
    if page.get("draft"):
        return False
    fields = [page["title"], *page["authors"], page["publication"]["name"]]
    return not any("{{" in value or "\n" in value or "\r" in value for value in fields)


def sync(dry_run=False):
    ids = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))["ids"]
    try:
        papers = [abbreviate_authors(p) for p in fetch_profile(ids["google_scholar"])]
        print(f"Google Scholar returned {len(papers)} papers.")
    except (ValueError, OSError, etree.ParserError) as error:
        print(f"::warning::Scholar unavailable ({error}). Checking ORCID instead.")
        papers = list(orcid_papers(ids["orcid"], list(existing_pages(PUBLICATIONS))))
    complete = [p for p in papers if eligible(p)]
    if len(complete) < len(papers):
        print(f"Deferred {len(papers) - len(complete)} incomplete or unsafe records for the next run.")
    return add_publications(complete, PUBLICATIONS, dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    sync(parser.parse_args().dry_run)
