import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import sync_research as job


class ScheduledResearchTest(unittest.TestCase):
    def test_sync_is_additive_and_retries_incomplete_papers(self):
        paper = job.publication("New research", ["L Lamberti", "..."], "Journal", "2026", "user:abc")
        incomplete = job.publication("Needs date", ["L Lamberti"], "Journal", "", "user:def")
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), \
                patch.object(job, "PUBLICATIONS", Path(tmp)), \
                patch.object(job, "fetch_profile", return_value=[paper, incomplete]):
            self.assertEqual(job.sync(), 1)
            saved, = job.existing_pages(Path(tmp))
            self.assertEqual(saved["authors"], ["L Lamberti", "et al."])
            self.assertEqual(job.sync(), 0)
            incomplete["date"] = "2026-01-01"
            incomplete.pop("draft")
            self.assertEqual(job.sync(), 1)

    @patch.object(job, "read_json")
    def test_backup_checks_doi_and_title(self, get):
        work = {"type": "journal-article", "title": {"title": {"value": "A paper"}},
                "external-ids": {"external-id": [{"external-id-type": "doi",
                  "external-id-relationship": "self", "external-id-value": "10.1234/abc"}]}}
        orcid = {"group": [{"work-summary": [work]}]}
        crossref = {"message": {"title": ["A paper"], "DOI": "10.1234/ABC",
                     "author": [{"given": "Lorenzo", "family": "Lamberti"}],
                     "container-title": ["Some Journal"], "published": {"date-parts": [[2026]]}}}
        get.side_effect = [orcid, crossref, orcid, orcid, crossref]
        page, = job.orcid_papers("test", [])
        self.assertTrue(job.eligible(page))
        self.assertEqual(list(job.orcid_papers("test", [{"title": "Renamed", "doi": "10.1234/ABC"}])), [])
        crossref["message"]["title"] = ["Different paper"]
        self.assertEqual(list(job.orcid_papers("test", [])), [])

    def test_unsafe_or_missing_metadata(self):
        for title in ["Truncated…", "{{< example >}}"]:
            self.assertFalse(job.eligible(job.publication(title, ["A Name"], "Journal", "2026")))

    @patch.object(job, "urlopen")
    def test_arxiv_feed_checks_identity_and_extracts_id(self, request):
        data = b"""<feed xmlns="http://www.w3.org/2005/Atom">
          <link href="https://orcid.org/test"/>
          <entry><id>https://arxiv.org/abs/2601.12345v2</id>
          <published>2026-01-15T00:00:00Z</published><title>New article</title>
          <author><name>Lorenzo Lamberti</name></author></entry></feed>"""
        request.side_effect = [io.BytesIO(data), io.BytesIO(data)]
        page, = job.arxiv_papers("author", "test")
        self.assertEqual(page["hugoblox"]["ids"]["arxiv"], "2601.12345")
        self.assertEqual(page["date"], "2026-01-15")
        with self.assertRaises(ValueError):
            list(job.arxiv_papers("author", "other"))
