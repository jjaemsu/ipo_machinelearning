from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser


_CHARSET = re.compile(rb"charset\s*=\s*['\"]?\s*([a-zA-Z0-9._-]+)", re.IGNORECASE)
_LABEL_CELLS = {
    "공모가",
    "공모가격",
    "공모금액",
    "대표주관사",
    "상장일",
    "상장주선인",
    "예정공모가",
    "주간사",
    "주관사",
    "청약경쟁률",
    "확정공모가",
    "희망공모가액",
}


def decode_html(content: bytes) -> str:
    match = _CHARSET.search(content[:8192])
    encoding = match.group(1).decode("ascii").lower() if match else "utf-8-sig"
    if encoding in {"euc-kr", "ks_c_5601-1987", "ks_c_5601-1989"}:
        encoding = "cp949"
    return content.decode(encoding)


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[tuple[str, str]]] = []
        self._row_stack: list[list[tuple[str, str]]] = []
        self._cell_stack: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row_stack.append([])
        elif tag in {"th", "td"} and self._row_stack:
            self._cell_stack.append((tag, []))

    def handle_data(self, data: str) -> None:
        if self._cell_stack:
            self._cell_stack[-1][1].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"th", "td"} and self._cell_stack and self._row_stack:
            cell_tag, parts = self._cell_stack.pop()
            text = re.sub(r"\s+", " ", unescape("".join(parts))).strip()
            self._row_stack[-1].append((cell_tag, text))
        elif tag == "tr" and self._row_stack:
            row = self._row_stack.pop()
            if row:
                self.rows.append(row)


def extract_labeled_pairs(document: str) -> list[tuple[str, str]]:
    parser = _TableParser()
    parser.feed(document)
    parser.close()

    pairs = []
    for row in parser.rows:
        for index, (tag, label) in enumerate(row[:-1]):
            if label and (tag == "th" or label in _LABEL_CELLS):
                value = row[index + 1][1]
                if value:
                    pairs.append((label, value))
    return pairs