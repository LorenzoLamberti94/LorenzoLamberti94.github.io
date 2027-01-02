"""Offline importer tests. Run with python3 -m unittest discover -s scripts."""
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import update_publications as sync


def profile(record="abc", more=False):
    disabled = "" if more else "disabled"
    return f"""<html><head><meta charset="ISO-8859-1"></head><body>
        <table><tr class="gsc_a_tr">
        <td><a class="gsc_a_at" href="/citations?citation_for_view=user%3A{record}">Tiny: café</a>
        <div class="gs_gray">L Lamberti, A Other</div>
        <div class="gs_gray">arXiv preprint arXiv:2202.12345<span>, 2022</span></div></td>
        <td class="gsc_a_y"><span>2022</span></td></tr></table>
        <button id="gsc_bpf_more" {disabled}>More</button></body></html>""".encode("latin1")


class ScholarTest(unittest.TestCase):
    def test_profile_encoding_and_hugo_metadata(self):
        pages, more = sync.parse_profile(profile(), "user")
        self.assertFalse(more)
        page, = pages
        self.assertEqual(page["title"], "Tiny: café")
        self.assertEqual(page["authors"], ["L Lamberti", "A Other"])
        self.assertEqual(page["date"], "2022-01-01")
        self.assertEqual(page["publication"]["name"], "arXiv preprint arXiv:2202.12345")
        self.assertEqual(page["hugoblox"]["ids"]["arxiv"], "2202.12345")
        self.assertIn("user%3Aabc", page["links"][0]["url"])
        self.assertNotIn("draft", page)

    def test_verification_page_and_wrong_user_fail(self):
        with self.assertRaisesRegex(ValueError, "No papers"):
            sync.parse_profile(b"<title>Verifying...</title>", "user")
        with self.assertRaisesRegex(ValueError, "Expected"):
            sync.parse_profile(profile(), "someone-else")

    @patch.object(sync, "urlopen")
    def test_pagination(self, request):
        request.side_effect = [io.BytesIO(profile(more=True)), io.BytesIO(profile("def"))]
        self.assertEqual(len(sync.fetch_profile("user")), 2)
        self.assertIn("cstart=1", request.call_args[0][0])

    @patch.object(sync, "urlopen")
    def test_stuck_pagination_fails(self, request):
        request.side_effect = [io.BytesIO(profile(more=True)) for _ in range(2)]
        with self.assertRaisesRegex(ValueError, "repeated"):
            sync.fetch_profile("user")

    def test_csv_preserves_names_and_venue(self):
        source = io.StringIO('Authors,Title,Publication,Volume,Number,Pages,Year,Publisher\n'
                             '"Di Mauro, Alfio; Lamberti, Lorenzo;",A title,IEEE Journal,3,1,2-9,2020,IEEE\n')
        page, = sync.parse_csv(source)
        self.assertEqual(page["authors"], ["Alfio Di Mauro", "Lorenzo Lamberti"])
        self.assertEqual(page["publication"]["issue"], "1")
        self.assertEqual(page["publication_types"], ["article-journal"])
        with self.assertRaisesRegex(ValueError, "Expected"):
            sync.parse_csv(io.StringIO("Title,Authors\n"))

    def test_incomplete_entries_are_drafts(self):
        partial = sync.publication("A", ["A Name", "..."], "Proceedings", "2023")
        self.assertTrue(partial["draft"])
        undated = sync.publication("B", ["B Name"], "", "")
        self.assertTrue(undated["draft"])
        self.assertNotIn("date", undated)

    def test_dry_run_duplicates_and_manual_edits(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            folder = Path(tmp) / "publications"
            pages, _ = sync.parse_profile(profile(), "user")
            self.assertEqual(sync.add_publications(pages, folder, dry_run=True), 1)
            self.assertFalse(folder.exists())
            self.assertEqual(sync.add_publications(pages * 2, folder), 1)
            path, = folder.glob("*/index.md")
            edit = path.read_text().replace("Tiny: café", "My custom title") + "\nMy abstract\n"
            path.write_text(edit)
            self.assertEqual(sync.add_publications(pages, folder), 0)
            self.assertEqual(path.read_text(), edit)
            same_title = sync.publication("MY custom-title!", ["A"], "A journal", "2021")
            self.assertEqual(sync.add_publications([same_title], folder), 0)

    def test_slug_collision_never_replaces_an_existing_folder(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            folder = Path(tmp)
            articles = [sync.publication("First four words match " + n, ["A Name"], "Conference", "2024")
                        for n in ["one", "two"]]
            self.assertEqual(sync.add_publications(articles, folder), 2)
            self.assertEqual(len(list(sync.existing_pages(folder))), 2)
            self.assertEqual(sync.add_publications(articles, folder), 0)


if __name__ == "__main__":
    unittest.main()
