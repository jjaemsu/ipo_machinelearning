from __future__ import annotations

import io
import math
import re
import zipfile
from dataclasses import dataclass, field, replace
from html.parser import HTMLParser


_CELL_TAGS = {"td", "th", "te", "tu"}
# 셀 안 줄바꿈(<P>·<BR>·&cr;) 표시. 원문 소스의 개행과 구분하기 위해 별도 문자를 쓴다(\s에 포함되어 _clean에서 공백이 된다).
_LINE_BREAK = "\x1f"
# 셀 안 <P> 시작 표시. <P> 앞의 공백은 줄이 아니므로 &cr;·<BR> 줄바꿈과 구분한다.
_PARAGRAPH = "\x1e"
_CORRECTION = re.compile(r"<CORRECTION\b.*?</CORRECTION>", re.IGNORECASE | re.DOTALL)


def decode_dart_xml(content: bytes) -> str:
    # 2018년 이전 원문은 encoding="utf-8"로 선언돼 있어도 실제로는 cp949인 경우가 많다.
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("cp949")


def read_document_zip(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".xml")]
        if not names:
            raise ValueError("document zip has no XML file")
        # 본문은 {rcept_no}.xml, 첨부서류는 {rcept_no}_{번호}.xml이다.
        return decode_dart_xml(archive.read(min(names, key=len)))


def strip_corrections(document: str) -> str:
    # 정정신고서 앞부분의 정정 전·후 대조표를 지우고 최종 본문만 남긴다.
    return _CORRECTION.sub("", document)


@dataclass
class Table:
    rows: list[list[str]]
    # 셀별 줄 목록(<P>·<BR>·&cr; 기준). 한 셀에 여러 항목·값을 줄바꿈으로 넣은 표를 풀 때 쓴다.
    lines: list[list[list[str]]] = field(default_factory=list)


@dataclass
class Block:
    kind: str  # "title", "text", "table"
    text: str = ""
    table: Table | None = None


class _DocumentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        # 표마다 행 목록, 행마다 (원문 텍스트, rowspan, colspan) 셀 목록
        self._tables: list[list[list[tuple[str, int, int]]]] = []
        self._cell: tuple[list[str], int, int] | None = None
        self._text: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._flush_text()
            self._tables.append([])
        elif tag == "title":
            self._flush_text()
            self._in_title = True
        elif not self._tables:
            return
        elif tag == "tr":
            self._tables[-1].append([])
        elif tag in _CELL_TAGS:
            values = dict(attrs)
            self._cell = ([], _span(values.get("rowspan")), _span(values.get("colspan")))
        elif tag == "p" and self._cell is not None:
            self._cell[0].append(_PARAGRAPH)
        elif tag == "br" and self._cell is not None:
            self._cell[0].append(_LINE_BREAK)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self._in_title = False
            self.blocks.append(Block("title", _clean("".join(self._text))))
            self._text = []
        elif tag == "table" and self._tables:
            self._close_cell()
            table = self._tables.pop()
            if not self._tables:
                self.blocks.append(Block("table", table=_expand(table)))
        elif not self._tables:
            return
        elif tag in _CELL_TAGS or tag == "tr":
            self._close_cell()

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell[0].append(data)
        elif not self._tables:
            self._text.append(data)

    def close(self) -> None:
        super().close()
        self._flush_text()

    def _close_cell(self) -> None:
        if self._cell is None or not self._tables or not self._tables[-1]:
            self._cell = None
            return
        parts, rowspan, colspan = self._cell
        self._tables[-1][-1].append(("".join(parts), rowspan, colspan))
        self._cell = None

    def _flush_text(self) -> None:
        text = _clean("".join(self._text))
        if text:
            self.blocks.append(Block("text", text))
        self._text = []


def _span(value: str | None) -> int:
    try:
        return max(1, int(value or 1))
    except ValueError:
        return 1


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("&cr;", " ")).strip()


def _cell_lines(text: str) -> list[str]:
    """셀을 줄 목록으로 나눈다. 빈 줄도 위치를 지키기 위해 남긴다(값이 비어 있는 항목)."""
    segments = [text]
    if _PARAGRAPH in text:
        head, *paragraphs = text.split(_PARAGRAPH)
        segments = ([head] if head.strip() else []) + paragraphs
    lines: list[str] = []
    for segment in segments:
        lines.extend(segment.replace("&cr;", _LINE_BREAK).split(_LINE_BREAK))
    return [" ".join(line.split()) for line in lines]


def _expand(raw_rows: list[list[tuple[str, int, int]]]) -> Table:
    grid: list[list[str]] = []
    line_grid: list[list[list[str]]] = []
    pending: dict[tuple[int, int], str] = {}
    for row_index, raw_row in enumerate(raw_rows):
        row: list[str] = []
        column = 0
        cells = iter(raw_row)
        while True:
            if (row_index, column) in pending:
                row.append(pending.pop((row_index, column)))
                column += 1
                continue
            cell = next(cells, None)
            if cell is None:
                break
            text, rowspan, colspan = cell
            for offset in range(colspan):
                row.append(text)
                for extra_row in range(1, rowspan):
                    pending[(row_index + extra_row, column + offset)] = text
            column += colspan
        while (row_index, column) in pending:
            row.append(pending.pop((row_index, column)))
            column += 1
        if row:
            grid.append([_clean(text) for text in row])
            line_grid.append([_cell_lines(text) for text in row])
    return Table(grid, line_grid)


def parse_blocks(document: str) -> list[Block]:
    parser = _DocumentParser()
    parser.feed(strip_corrections(document))
    parser.close()
    return parser.blocks


# 쉼표가 있으면 세 자리 묶음만 인정한다: '1,306,067,33'·'771,73'·'1,915,4492' 같은 원문 오타는 값 없음
_NUMBER = re.compile(r"^\(?-?(?:\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\)?$")
# 한 셀에 숫자가 여러 개('109건 91건 18건', '1,234 5,678')면 이어 붙이지 않고 값 없음으로 둔다
_SEPARATE_NUMBERS = re.compile(r"\d[\s건주원개]+[△▲\d]")
# "단위 : 백만원", "단 위 : 천원", "백만 원", "백 만원", "금액단위: 원"
_UNIT = re.compile(r"단\s*위\s*[:：]?\s*(백\s*만\s*원|천\s*원|억\s*원|원)")
_UNIT_SCALE = {"원": 1, "천원": 1_000, "백만원": 1_000_000, "억원": 100_000_000}
_PERIOD = re.compile(r"\d{4}\s*[년.]|제\s*\d+\s*(\([^)]*\)\s*)?(기|반기|분기)|설립일")
_FINANCIAL_ITEMS = ("자산총계", "부채총계", "자본총계", "매출액", "영업수익", "당기순이익", "당기순손실")


# 한국 재무제표의 음수 표기 기호(△·▲·Δ·∆·▽)
_NEGATIVE_SIGNS = frozenset("△▲Δ∆▽")


def parse_number(text: str) -> float:
    # 재무표 표기: "1,234", "(1,234)"·"△1,234"·"▲1,234"·"(-)1,234"는 음수, "-"와 빈칸은 값 없음.
    # 각주 표시 "(주1)"·"주1)"는 지운다.
    value = re.sub(r"\(?주\s*\d+\)", "", text.split(":")[0]).strip()
    if _SEPARATE_NUMBERS.search(value):
        return math.nan
    value = re.sub(r"[\s￦원주건개%]", "", value)
    value = value.removeprefix("총")
    triangle = value[:1] in _NEGATIVE_SIGNS or value.startswith("(-)")
    if triangle:
        value = value[3:] if value.startswith("(-)") else value[1:]
    if not _NUMBER.match(value):
        return math.nan
    negative = triangle or (value.startswith("(") and value.endswith(")"))
    number = float(value.strip("()").replace(",", ""))
    return -number if negative else number


@dataclass(frozen=True)
class DemandGroup:
    name: str
    count: float
    shares: float
    ratio: float


_DEMAND_ANCHOR = re.compile(r"수요예측\s*참여\s*내\s*역")


def extract_demand_forecast(document: str) -> list[DemandGroup]:
    """최종 투자설명서의 '수요예측 참여내역' 표를 투자자 그룹별 건수·수량·경쟁률로 반환한다.

    합계 그룹의 이름은 '합계'다. 표에 경쟁률 열이 없으면 ratio는 NaN이다.
    """
    blocks = parse_blocks(document)
    for index, block in enumerate(blocks):
        if block.kind == "table" or not _DEMAND_ANCHOR.search(block.text):
            continue
        for table in _tables_after(blocks, index, limit=3):
            groups = _demand_groups(table)
            if groups:
                return groups
    return []


def _tables_after(blocks: list[Block], index: int, limit: int) -> list[Table]:
    tables = []
    for block in blocks[index + 1:]:
        if block.kind == "title":
            break
        if block.kind == "table" and block.table is not None and len(block.table.rows) > 1:
            tables.append(block.table)
            if len(tables) == limit:
                break
    return tables


_PRICE_BUCKET = re.compile(r"\d[\d,]*원|가격미제시|밴드|확약")


def _demand_label(cell: str) -> str:
    """행·열 이름 정규화: '경쟁율'(오타)·'단순경쟁률'·'참여건수'·'참여기관수'·'수량(주)' 등을 건수·수량·경쟁률로 맞춘다."""
    label = re.sub(r"\(.*?\)|\s", "", cell)
    if "경쟁률" in label or "경쟁율" in label:
        return "경쟁률"
    if label.endswith("건수") or label.endswith("기관수"):
        return "건수"
    # '신청주량'은 원문 오타
    if label.endswith("수량") or label.endswith("주식수") or label.endswith("주량"):
        return "수량"
    return label


def _demand_groups(table: Table) -> list[DemandGroup]:
    labels = [_demand_label(row[0]) for row in table.rows]
    # 참여내역 다음에 오는 '신청가격 분포' 표(행이 가격 구간)는 투자자 그룹 표가 아니다
    if any(_PRICE_BUCKET.search(label) for label in labels):
        return []
    # 일부 wide 표는 행 이름이 '참여기관'(건수)·'전체'(수량)다
    if "경쟁률" in labels and "건수" not in labels and "참여기관" in labels:
        labels = [{"참여기관": "건수", "전체": "수량"}.get(label, label) for label in labels]
    if "건수" in labels and "수량" in labels:
        return _wide_demand_groups(table, labels)
    return _long_demand_groups(table)


def _wide_demand_groups(table: Table, labels: list[str]) -> list[DemandGroup]:
    # 2018년 이후 형식: 행이 건수·수량·경쟁률, 열이 투자자 유형(다단 헤더)
    first_data = labels.index("건수")
    values = {label: table.rows[i] for i, label in enumerate(labels) if label in {"건수", "수량", "경쟁률"}}
    groups = []
    for column in range(1, len(table.rows[first_data])):
        path: list[str] = []
        for row in table.rows[:first_data]:
            cell = row[column] if column < len(row) else ""
            if cell and cell.replace(" ", "") != "구분" and cell not in path:
                path.append(cell)
        name = "합계" if path and path[-1].replace(" ", "") == "합계" else "/".join(path)
        groups.append(DemandGroup(
            name=name,
            count=_cell_number(values["건수"], column),
            shares=_cell_number(values["수량"], column),
            ratio=_cell_ratio(values.get("경쟁률", []), column),
        ))
    return groups


def _long_demand_groups(table: Table) -> list[DemandGroup]:
    # 2010~2013년 형식: 행이 투자자 유형, 열이 참여건수·참여수량·(단순)경쟁률
    header = [_demand_label(cell) for cell in table.rows[0]]
    count_col = next((i for i, cell in enumerate(header) if cell == "건수"), None)
    shares_col = next((i for i, cell in enumerate(header) if cell == "수량"), None)
    if count_col is None or shares_col is None:
        return []
    ratio_col = next((i for i, cell in enumerate(header) if cell == "경쟁률"), None)
    has_label = count_col > 0
    data_rows = table.rows[1:]
    groups = []
    for row in data_rows:
        name = row[0] if has_label else "합계"
        if name.replace(" ", "") in {"합계", "계", "총계"} or len(data_rows) == 1:
            name = "합계"
        groups.append(DemandGroup(
            name=name,
            count=_cell_number(row, count_col),
            shares=_cell_number(row, shares_col),
            ratio=_cell_ratio(row, ratio_col) if ratio_col is not None else math.nan,
        ))
    return groups


def parse_ratio(text: str) -> float:
    """경쟁률: '346.45 : 1'·'30.92:1'·'60.08' -> 앞 숫자, '1 : 127.30'처럼 앞이 1이면 뒤 숫자."""
    left, separator, right = text.partition(":")
    if separator and parse_number(left) == 1:
        return parse_number(right)
    return parse_number(text)


def _cell_ratio(row: list[str], column: int) -> float:
    return parse_ratio(row[column]) if column < len(row) else math.nan


def _cell_number(row: list[str], column: int) -> float:
    return parse_number(row[column]) if column < len(row) else math.nan


@dataclass(frozen=True)
class FinancialValue:
    basis: str  # "separate" 또는 "consolidated"
    item: str
    period: str
    value: float  # 원 단위 (주당 금액·회사수는 환산하지 않음)
    raw: str
    unit: str
    table_index: int = 0  # 요약재무 구간 안에서 몇 번째 재무 표인지(0부터). 같은 항목이 여러 표에 있으면 앞 표가 본 표다.


def extract_summary_financials(document: str) -> list[FinancialValue]:
    """'제2부 Ⅲ. 재무에 관한 사항'의 요약재무정보 표를 긴 형식으로 반환한다."""
    blocks = parse_blocks(document)
    start = next(
        (i for i, block in enumerate(blocks) if block.kind == "title" and "재무에 관한 사항" in block.text),
        None,
    )
    if start is None:
        return []

    records: list[FinancialValue] = []
    unit: str | None = None
    context = ""
    basis = "separate"
    seen_summary = False
    table_index = 0
    for block in blocks[start + 1:]:
        if block.kind == "title":
            if seen_summary and "요약" not in block.text:
                break
            context = block.text
            continue
        if block.kind == "text":
            if seen_summary and "이용상의 유의점" in block.text:
                break
            context += "\n" + block.text
            unit = _find_unit(block.text) or unit
            continue
        if block.table is None:
            continue
        table = _split_multiline_rows(block.table)
        table_unit = _find_unit(" ".join(" ".join(row) for row in table.rows[:2]))
        if not _is_financial_table(table):
            # 제목 표('연결재무상태표 / 제11기 ... 현재 / 회사명 (단위:원)')는 단위가 3행 이후에 있기도 하다
            if len(table.rows) <= 6:
                table_unit = _find_unit(" ".join(" ".join(row) for row in table.rows)) or table_unit
            unit = table_unit or unit
            # '[요약 별도 재무정보]', '(연결기준)'처럼 제목을 작은 표에 넣은 경우
            # '요 약 연 결 재 무 상 태 표'처럼 제목 행 아래 기간 행이 붙은 표는 첫 행만 쓴다
            caption = " ".join(cell for row in table.rows for cell in dict.fromkeys(row) if cell)
            first_row = " ".join(cell for cell in dict.fromkeys(table.rows[0]) if cell) if table.rows else ""
            if len(table.rows) <= 2 and len(caption) <= 120:
                context += "\n" + caption
            elif len(first_row) <= 60:
                context += "\n" + first_row
            continue
        if "요약" not in context and not seen_summary:
            continue
        seen_summary = True
        # 손익 표처럼 제목 없이 이어지는 표는 직전 표의 연결·별도 구분을 따른다.
        basis = _basis(context) or basis
        records.extend(
            replace(record, table_index=table_index)
            for record in _financial_records(table, basis, table_unit or unit)
        )
        table_index += 1
        context = ""
    return records


def _split_multiline_rows(table: Table) -> Table:
    """항목 셀에 '자산총계/유동자산/비유동자산'처럼 여러 줄이 든 행을 줄마다 한 행으로 나눈다.

    값 셀의 줄 수가 항목 줄 수와 정확히 같을 때만 줄을 맞춘다. 줄 수가 다르면 어느 값이 어느 항목인지
    확정할 수 없으므로('412,520195,523216,997'처럼 붙은 값 포함) 그 열은 빈칸(NaN)으로 둔다.
    """
    if not table.lines:
        return table
    rows: list[list[str]] = []
    for row, row_lines in zip(table.rows, table.lines):
        labels = row_lines[0] if row_lines else []
        multiline_values = any(
            len(cell_lines) >= 2 and any(not math.isnan(parse_number(line)) for line in cell_lines)
            for cell_lines in row_lines[1:]
        )
        if sum(1 for label in labels if label) < 2 or not multiline_values:
            rows.append(row)
            continue
        for index, label in enumerate(labels):
            if not label:
                continue
            split_row = [label]
            for cell_lines in row_lines[1:]:
                split_row.append(cell_lines[index] if len(cell_lines) == len(labels) else "")
            rows.append(split_row)
    return Table(rows)


def _find_unit(text: str) -> str | None:
    match = _UNIT.search(text)
    return match.group(1).replace(" ", "") if match else None


def _is_financial_table(table: Table) -> bool:
    labels = {_normalize_item(row[0]) for row in table.rows if row}
    return any(item in labels for item in _FINANCIAL_ITEMS)


# 연결·별도 구분 제목. 목차 표시(가. / 1. / 1) / (1) / ① / [ / 【) 바로 뒤의 재무 제목만 인정해
# 각주 문장("상기 재무제표는 ...")이 구분을 바꾸지 않게 한다. 글자 사이 공백을 허용한다.
# - 연결·별도·개별이 붙은 제목: 그 구분 ('2. 요약 연결 재무 정 보', '가. 연결요약재무정보', '가. 요약재무정보(연결)')
# - 구분 없는 상위 제목(재무정보·재무제표·재무현황): 별도 ('1. 요약재무정보', '나. 재무제표')
# - 구분 없는 개별 재무제표 이름(재무상태표·손익계산서 등): 판단 보류, 앞 제목을 따른다 ('[손익계산서]')
# - 'K-IFRS'가 끼거나('1. K-IFRS 요약 연결재무정보') '(개별)'이 붙은('요약별도(개별)재무제표') 제목도 인정한다
_BASIS_WORD = r"(연\s*결|별\s*도|개\s*별)"
# 블록(제목·문단·작은 표)의 시작도 목차 위치로 본다: 문맥은 블록마다 줄바꿈으로 이어 붙이고 ^는 MULTILINE으로 맞춘다
_BASIS_HEADING = re.compile(
    r"(?:^|(?<=\s)(?:[가나다라마바사아자차카타파하]|\d{1,2}(?:\s*-\s*\d{1,2})?)\s*[.)]"
    r"|^(?:[가나다라마바사아자차카타파하]|\d{1,2}(?:\s*-\s*\d{1,2})?)\s*[.)]"
    r"|\(\s*\d{1,2}\s*\)|[①-⑩]|\[|【)\s*"
    + _BASIS_WORD + r"?\s*(?:K\s*-?\s*(?:IFRS|GAAP)\s*(?:적\s*용\s*)?)?(?:요\s*약\s*)?" + _BASIS_WORD
    + r"?\s*(?:\(\s*(?:개\s*별|별\s*도)\s*\)\s*)?"
    + r"(?:(재\s*무\s*(?:정\s*보|제\s*표|현\s*황))"
    + r"|(재\s*무\s*상\s*태\s*표|(?:포\s*괄\s*)?손\s*익\s*계\s*산\s*서|대\s*차\s*대\s*조\s*표))"
    # 뒤에 붙는 구분: '요약재무정보(연결)', '요약재무현황-연결'
    + r"(?:\s*[(\-–]\s*" + _BASIS_WORD + r")?",
    re.MULTILINE,
)


# 표 위의 '(연결기준)', '[별도 기준]' 표기
_BASIS_STANDARD = re.compile(r"[(\[]\s*(연\s*결|별\s*도|개\s*별)\s*기\s*준\s*[)\]]")


def _basis(context: str) -> str | None:
    decisions: list[tuple[int, str | None]] = []
    for match in _BASIS_HEADING.finditer(context):
        before, after, overall, _statement, suffix = match.groups()
        words = "".join(word or "" for word in (before, after, suffix)).replace(" ", "")
        if "연결" in words:
            decisions.append((match.start(), "consolidated"))
        elif words or overall:
            decisions.append((match.start(), "separate"))
    for match in _BASIS_STANDARD.finditer(context):
        decisions.append((match.start(), "consolidated" if "연결" in match.group(1).replace(" ", "") else "separate"))
    return max(decisions)[1] if decisions else None


# 항목명 앞 번호: 'Ⅰ. 매출액', 'II.비유동자산', '1. 유동자산', '(1) 당좌자산', '가. 재고자산'
_ITEM_NUMBER = re.compile(r"^(?:[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+|[IVX]{1,4}|\d{1,2}|[가나다라마바사])\s*[.)]\s*|^\(\s*\d{1,2}\s*\)\s*")
_ITEM_EDGE = re.compile(r"^[\[\]ㆍ·\-\s]+|[\[\]\s]+$")


def _normalize_item(label: str) -> str:
    label = _ITEM_NUMBER.sub("", _ITEM_EDGE.sub("", label))
    return _ITEM_EDGE.sub("", label).replace(" ", "")


def _disambiguate_periods(periods: list[str], header_rows: list[list[str]]) -> list[str]:
    """기간 이름이 겹치는 열(예: 전환일 조정표의 'K-GAAP / 조정 / K-IFRS')에 그 열만의 헤더 문구를 붙인다."""
    result = list(periods)
    for label in {period for period in periods if period}:
        columns = [column for column, period in enumerate(periods) if period == label]
        if len(columns) < 2:
            continue
        # 겹치는 열끼리 값이 서로 다른 헤더 행만 구분 문구로 쓴다
        distinguishing = [row for row in header_rows if len({row[c] for c in columns if c < len(row)}) > 1]
        for column in columns:
            extra = [
                row[column] for row in distinguishing
                if column < len(row) and row[column] and not _PERIOD.search(row[column])
            ]
            if extra:
                result[column] = f"{label} [{' '.join(dict.fromkeys(extra))}]"
    return result


def _financial_records(table: Table, basis: str, unit: str | None) -> list[FinancialValue]:
    width = max(len(row) for row in table.rows)
    periods = [""] * width
    records = []
    in_header = True
    header_rows: list[list[str]] = []
    for row in table.rows:
        is_data = any(not math.isnan(parse_number(cell)) for cell in row[1:])
        if in_header and not is_data:
            header_rows.append(row)
            for column, cell in enumerate(row[1:], start=1):
                if _PERIOD.search(cell) and cell not in periods[column]:
                    periods[column] = f"{periods[column]} {cell}".strip()
            continue
        if in_header:
            periods = _disambiguate_periods(periods, header_rows)
        in_header = False
        item = _normalize_item(row[0])
        if not item or not is_data:
            continue
        scale = 1 if ("주당" in item or "(원)" in item or "회사수" in item) else _UNIT_SCALE.get(unit or "", math.nan)
        for column, cell in enumerate(row[1:], start=1):
            if not periods[column]:
                continue
            number = parse_number(cell)
            records.append(FinancialValue(basis, item, periods[column], number * scale, cell, unit or ""))
    return records
