"""Name lists of a vertical page read across their printed columns."""

from __future__ import annotations

import itertools
import re
from typing import Any, Mapping, Sequence


from jyut_ocr.proofread.core import CJK, FURNITURE_LABELS  # noqa: E402
from jyut_ocr.proofread.variants import variant_fold  # noqa: E402

# The common surnames of Chinese name lists, traditional and simplified; the
# printed variants (黄 for 黃) are folded with the text (variant_fold).
SURNAMES = frozenset(
    "陳林黃張李王吳劉蔡楊許鄭謝郭洪邱曾廖賴徐周葉蘇莊呂江何蕭羅高潘簡朱鍾彭游詹胡施沈余盧梁趙顏柯翁魏孫戴"
    "范方宋鄧杜傅侯曹薛丁卓阮馬董溫唐藍石蔣古紀姚連馮歐程湯黎巫鄒崔袁邵龔韓任顧段雷尹錢湛霍區伍冼麥岑關譚"
    "俞臧賀龐夏秦嚴倪殷姜尤熊陸孔龍萬毛郝康賈"
    "陈黄张吴刘杨许郑谢叶苏庄吕萧罗简钟卢赵颜孙邓马温蓝蒋纪连冯欧汤邹龚韩顾钱区麦关谭贺庞严陆龙万贾")
# A name list prints each person down a column, so a reading that runs across
# the columns meets every person's surname first, one after another, then
# every person's next character.  A run of SURNAME_RUN surnames in a row, or
# two of SURNAME_RUN_PAIR in one text, says so; SURNAME_KINDS different ones
# each, so that a repeated character (a loop, 任何任何任何) is no run.
# Measured on 806,000 characters (the benchmark's answers, every submission
# to it, this skill's own documents and the working notes of one correction
# run): runs of five or more with four kinds came three ways - a scrambled
# name list (12 surnames in a row, and 5 beside it) and one sentence that
# lists five magistrates by surname.  A name list read down its columns has a
# surname every two or three characters and makes no run.
SURNAME_RUN = 6
SURNAME_RUN_PAIR = 5
SURNAME_KINDS = 4
_FOLDED: re.Pattern[str] | None = None


def surname_runs(text: str) -> list[str]:
    """The runs of SURNAME_RUN_PAIR or more surnames in a row in TEXT's
    characters (marks, spaces, line breaks and table markup left out), of
    SURNAME_KINDS different ones or more, as printed."""
    global _FOLDED
    if _FOLDED is None:
        _FOLDED = re.compile("[" + "".join(sorted(set(variant_fold("".join(sorted(SURNAMES)))))) + "]{%d,}"
                             % SURNAME_RUN_PAIR)
    chars = CJK(text)
    folded = variant_fold(chars)
    return [chars[m.start():m.end()] for m in _FOLDED.finditer(folded) if len(set(m.group())) >= SURNAME_KINDS]


def names_read_across(text: str) -> list[str]:
    """The surname runs that say TEXT holds a name list read across its
    printed columns, or none (SURNAME_RUN, SURNAME_RUN_PAIR)."""
    runs = surname_runs(text)
    return runs if len(runs) > 1 or any(len(run) >= SURNAME_RUN for run in runs) else []


def nominate_name_lists(blocks: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Blocks of text whose own reading runs across a name list's columns.

    nominate_tables finds a table the layout model called text by the two
    engines' orders, which says nothing when both read the list the same
    wrong way, and is not asked at all on an order-conflict page - which a
    name list filling a third of a page makes of it.  A surname run is in the
    one reading (names_read_across), so it stands on either.  A nomination is
    a question like nominate_tables' own: the rebuild asks the page, and the
    model may answer that the block is not a table."""
    nominated = []
    for index, block in enumerate(blocks):
        if block.get("label") in FURNITURE_LABELS or block.get("quarantined"):
            continue
        text = str(block.get("text") or "")
        runs = names_read_across(text)
        if runs:
            nominated.append({"block": index, "label": block.get("label"), "characters": len(CJK(text)),
                              "signal": "names read across their printed columns: surnames in a row "
                                        + "、".join(run[:12] for run in runs[:3]),
                              "namesAcross": True})
    return nominated


def merge_nominations(found: Sequence[dict[str, Any]], names: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The nominations of both kinds, one a block, in block order: a block
    both name keeps nominate_tables' record, marked namesAcross."""
    by_block = {n["block"]: dict(n) for n in found}
    for name in names:
        if name["block"] in by_block:
            by_block[name["block"]].update(namesAcross=True)
        else:
            by_block[name["block"]] = dict(name)
    return [by_block[k] for k in sorted(by_block)]


def upright_reading(preferred: str, other: str, preferred_engine: str) -> bool:
    """Whether an order-conflict page should take the OTHER engine's reading
    because the preferred one runs across a name list's columns: the other
    does not, or both do and the other is engine A's, whose layout blocks let
    the list be rebuilt from the image."""
    if not names_read_across(preferred):
        return False
    return not names_read_across(other) or preferred_engine == "B"


def names_across_doubt(text: str) -> dict[str, str] | None:
    """The doubt a page carries whose finished TEXT still reads across a name
    list's columns."""
    runs = names_read_across(text)
    if not runs:
        return None
    shown = "; ".join(f"「{run[:16]}{'…' if len(run) > 16 else ''}」" for run in itertools.islice(runs, 4))
    return {"kind": "names-read-across", "detail": (
        f"NAMES READ ACROSS THE COLUMNS: {len(runs)} run(s) of surnames in a row ({shown}): the page seems to "
        "print a name list down its columns, read here across them, so names, posts and places may be paired "
        "wrongly - check the list against the image, person by person")}
