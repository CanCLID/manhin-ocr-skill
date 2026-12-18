#!/usr/bin/env python3
"""Offline tests of a book bound tail to tail (scripts/jyut_ocr/finish/folio.py,
descending): the printed numbers of its second part go down by one a page."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import offline  # noqa: E402,F401  (private stores, closed endpoint)
from jyut_ocr.finish import folio  # noqa: E402


def table(read: dict[int, int]) -> dict:
    return {"pages": {str(scan): {"folio": None, "read": [number]} for scan, number in read.items()}}


class DescendingTests(unittest.TestCase):
    def test_the_part_read_from_the_back(self):
        # The Chinese part up from scan 3, the English one down to the back cover; one folio unread.
        read = {scan: scan - 2 for scan in range(3, 12)} | {scan: 30 - scan for scan in range(14, 30) if scan != 20}
        self.assertEqual(folio.descending(table(read)), [{"scans": [14, 29], "folios": [16, 1]}])

    def test_what_is_no_such_part(self):
        up = {scan: scan for scan in range(1, 40)}
        short = {1: 9, 2: 8, 3: 7}                                   # three pages: misreadings can do that
        by_two = {scan: 60 - 2 * scan for scan in range(1, 20)}      # not one a page
        same = {scan: 5 for scan in range(1, 20)}
        apart = {1: 40, 10: 31, 20: 21, 30: 11}                      # too far apart to be one stretch
        for read in (up, short, by_two, same, apart, {}):
            self.assertEqual(folio.descending(table(read)), [])
        self.assertEqual(folio.descending(None), [])


class FinishTests(unittest.TestCase):
    def test_no_sentence_runs_on_and_the_person_is_told(self):
        import check_finish_book as cfb
        import finish_book
        with tempfile.TemporaryDirectory() as tmp:
            book = cfb.phase3_book(Path(tmp) / "book")
            self.assertEqual(cfb.finish(book)[0], 0)
            # The repair took two breaks for a sentence running on: one in the part, one before it.
            from jyut_ocr.core import ocr_markdown
            real, first, last = ocr_markdown.load_boundary_manifest, 6, 12
            labels = real(book / "repaired" / "boundaries.json") | {3: "join", 8: "join"}

            def load(path):
                return dict(labels) if Path(path).parent.name == "repaired" else real(path)
            turned = table({scan: 50 - scan for scan in range(first, last + 1)}) | {"runs": []}
            with mock.patch.object(finish_book, "folio_table", return_value=turned), \
                    mock.patch.object(ocr_markdown, "load_boundary_manifest", load):
                code, lines = cfb.finish(book)
            self.assertEqual(code, 0, lines)
            used = real(book / "finish" / "boundaries.json")
            self.assertEqual(used, labels | {8: "paragraph"})
            doubts = (book / "doubts.md").read_text(encoding="utf-8")
            self.assertIn(f"PDF 第 {first}–{last} 頁印刷頁碼由 {50 - first} 倒數到 {50 - last}", doubts)
            log = (book / "finish" / "finish-book.log").read_text(encoding="utf-8")
            self.assertIn(f"pages {first}-{last} of the PDF are printed backwards", log)


if __name__ == "__main__":
    unittest.main()
