"""Name lists of a vertical page read across their printed columns (names.py):
the surname run that gives them away, the block handed to the rebuild, the
engine an order-conflict page takes, and the doubt a page keeps.

No model, no GPU, no corpus: made-up names on made-up pages, in the shapes of
real ones - names over posts, one person a printed column, right to left."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_tables as made  # noqa: E402  (its made-up page, run_page, and scripted client)
import proofread_pages as pp  # noqa: E402

# One person a printed column, right to left on the page: name, then post.
PEOPLE = [("陳大文", "主任"), ("林子明", "副主任"), ("黃國光", "秘書"), ("張玉堂", "股員"),
          ("李春生", "股員"), ("王守仁", "股員"), ("吳家駒", "股員"), ("劉振聲", "股員")]
DOWN = "".join(name + post for name, post in PEOPLE)
ACROSS = ("".join("".join(name[i] for name, _ in PEOPLE) for i in range(3))
          + "".join(post for _, post in PEOPLE))
PROSE = "本會自成立以來會務日見發達茲將本屆職員芳名列後以備查考並誌不忘云爾"
MORE = "至於歷年收支數目另有報吿書詳載此處不再贅述凡我會員均可隨時到會查閱"
# As the rebuild is asked to write it: the printed grid as it stands, the
# first person rightmost.
PRINTED = ("| " + " | ".join(name for name, _ in reversed(PEOPLE)) + " |\n| "
           + " | ".join("---" for _ in PEOPLE) + " |\n| "
           + " | ".join(post for _, post in reversed(PEOPLE)) + " |")
TITLE_BOX, LIST_BOX, PROSE_BOX = [0.85, 0.1, 0.05, 0.8], [0.3, 0.1, 0.5, 0.2], [0.1, 0.1, 0.1, 0.8]


def rows(text: str) -> list[list[str]]:
    return pp.first_table(text).grid()


def doubts(record: dict) -> list[str]:
    return [doubt["kind"] for doubt in record["doubts"]]


class SurnameRunTests(unittest.TestCase):
    def test_a_list_read_across_starts_with_its_surnames_and_one_read_down_does_not(self):
        self.assertEqual(pp.names_read_across(ACROSS), ["陳林黃張李王吳劉"])
        self.assertEqual(pp.names_read_across(DOWN), [])
        self.assertEqual(pp.names_read_across("".join(name for name, _ in PEOPLE)), [])

    def test_marks_spaces_markup_and_printed_variants_do_not_break_a_run(self):
        self.assertEqual(pp.names_read_across("陳　林、黄\n張 李<br>王"), ["陳林黄張李王"])
        self.assertEqual(pp.names_read_across("陈林黄张李王"), ["陈林黄张李王"])
        self.assertTrue(pp.names_read_across("| 陳 | 林 | 黃 | 張 | 李 | 王 |\n| --- | --- | --- | --- | --- | --- |"))

    def test_five_surnames_in_a_sentence_are_no_list_but_two_such_runs_are(self):
        self.assertEqual(pp.names_read_across("當時陳林黃張李五姓均居於此"), [])
        self.assertEqual(len(pp.names_read_across("陳林黃張李大子國玉春王吳劉周何守家振少啓")), 2)

    def test_a_repeated_character_is_no_run(self):
        self.assertEqual(pp.names_read_across("任何" * 6), [])
        self.assertEqual(pp.names_read_across("陳" * 40), [])

    def test_the_block_is_named_and_furniture_is_not(self):
        blocks = [{"text": PROSE, "label": "text"}, {"text": ACROSS, "label": "text"},
                  {"text": ACROSS, "label": "header"}, {"text": ACROSS, "label": "table"}]
        found = pp.nominate_name_lists(blocks)
        self.assertEqual([(n["block"], n["namesAcross"]) for n in found], [(1, True)])
        self.assertIn("陳林黃張李王吳劉", found[0]["signal"])

    def test_a_block_both_nominations_name_is_asked_once(self):
        by_order = [{"block": 1, "signal": "another order"}, {"block": 4, "signal": "another order"}]
        by_names = [{"block": 1, "signal": "names", "namesAcross": True}, {"block": 2, "signal": "names", "namesAcross": True}]
        merged = pp.merge_nominations(by_order, by_names)
        self.assertEqual([(n["block"], n["signal"], n.get("namesAcross")) for n in merged],
                         [(1, "another order", True), (2, "names", True), (4, "another order", None)])


class PageTests(unittest.TestCase):
    """Through proofread_page: what the page says and what its seal records."""

    def page(self, engine_a: str, engine_b: str, rebuild: str = PRINTED, prefer: str = "A",
             label: str = "text", prose_label: str = "vertical_text"):
        blocks = [(prose_label, PROSE, TITLE_BOX), (label, engine_a, LIST_BOX), (prose_label, MORE, PROSE_BOX)]
        client = made.page_client(format=[made.between], **{"table-rebuild": [rebuild]})
        text, record = made.run_page(blocks, engine_b, client, prefer=prefer)
        return text, record, [kind for kind, _ in client.calls]

    def assert_paired(self, text: str):
        """One person a row, in reading order: each name beside its own post."""
        self.assertEqual(rows(text), [list(person) for person in PEOPLE])

    def test_both_engines_read_across_the_list_is_rebuilt_one_person_a_row(self):
        text, record, calls = self.page(ACROSS, PROSE + ACROSS + MORE)
        self.assertEqual(record["mode"], "merge")
        self.assertIn("table-rebuild", calls)
        self.assertEqual(record["tableNominations"][0]["block"], 1)
        self.assertTrue(record["tableNominations"][0]["outcome"].startswith("accepted"), record["tableNominations"])
        self.assert_paired(text)
        self.assertIn(PROSE[:12], pp.CJK(text))
        self.assertNotIn("names-read-across", doubts(record))
        self.assertIn("table-rebuilt-unvouched", doubts(record))

    def test_an_order_conflict_page_that_keeps_engine_a_rebuilds_the_list(self):
        # The engines read the page in different orders and neither reads the
        # list down: engine A's text is taken whole, and its list block, which
        # was never asked about on such a page, goes to the rebuild.
        engine_b = MORE[::-1] + ACROSS[::-1] + PROSE[::-1]
        text, record, calls = self.page(ACROSS, engine_b)
        self.assertEqual(record["mode"], "merge-order-conflict")
        self.assertIn("table-rebuild", calls)
        self.assert_paired(text)

    def test_the_wide_list_block_alone_does_not_make_the_page_horizontal(self):
        # The list's box is wider than tall and nothing else on the page says
        # how it is printed: surnames in a row say its names stand upright.
        blocks = [("text", ACROSS, [0.1, 0.1, 0.8, 0.2])]
        client = made.page_client(format=[made.between], **{"table-rebuild": [PRINTED]})
        text, record = made.run_page(blocks, ACROSS, client)
        self.assert_paired(text)
        self.assertTrue(any("vertical print" in how for how in record["tableOrientation"]), record["tableOrientation"])

    def test_a_page_not_a_table_keeps_its_text_and_says_so(self):
        text, record, _ = self.page(ACROSS, PROSE + ACROSS + MORE, rebuild="唔係表格")
        self.assertIsNone(pp.first_table(text))
        self.assertIn(ACROSS, pp.CJK(text))
        self.assertIn("names-read-across", doubts(record))

    def test_the_engine_that_read_down_the_columns_is_taken_on_an_order_conflict(self):
        for prefer, engine_a, engine_b in (("A", ACROSS, MORE + DOWN + PROSE), ("B", DOWN, MORE + ACROSS + PROSE)):
            with self.subTest(prefer=prefer):
                text, record, calls = self.page(engine_a, engine_b, prefer=prefer)
                self.assertEqual(record["mode"], "merge-order-conflict-fell-back-read-across")
                self.assertIn(DOWN, pp.CJK(text))
                self.assertNotIn("table-rebuild", calls)
                self.assertNotIn("names-read-across", doubts(record))

    def test_a_list_read_down_by_both_engines_is_left_alone(self):
        text, record, calls = self.page(DOWN, PROSE + DOWN + MORE)
        self.assertNotIn("table-rebuild", calls)
        self.assertEqual(record["tableNominations"], [])
        self.assertIn(DOWN, pp.CJK(text))
        self.assertNotIn("names-read-across", doubts(record))

    def test_a_rebuild_may_not_add_or_change_a_name(self):
        text, record, _ = self.page(ACROSS, PROSE + ACROSS + MORE, rebuild=PRINTED.replace("陳大文", "陳大武"))
        self.assertNotIn("陳大武", text)
        self.assertTrue(record["tableNominations"][0]["outcome"].startswith("refused"), record["tableNominations"])
        self.assertIn("names-read-across", doubts(record))


if __name__ == "__main__":
    unittest.main()
