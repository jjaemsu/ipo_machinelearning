"""졸업논문 양식(졸업논문_양식.docx)에 본문을 채워 넣어 docx를 만든다.

양식의 머리말·꼬리말·로고, 첫 쪽(제목), 왼쪽 여백의 제출 문구·서명란 표(떠 있는 표), CC 라이선스 그림, 줄 번호, 구역 설정은
그대로 두고, 본문(1. 서론부터 참고 문헌까지)만 내용 모듈(blocks)로 다시 만든다. 문단·표 서식은 양식의 해당 문단에서 가져온다.

실행: python docs/paper/build_thesis.py <양식.docx> <내용 모듈.py> <출력.docx>
내용 모듈은 TITLE_KO, TITLE_EN, ABSTRACT_KO, KEYWORDS_KO, KEYWORDS_EN, ABSTRACT_EN, BLOCKS를 정의한다.
BLOCKS의 원소(튜플):
  ("h1", "1. 서론") ("h2", "1.1. …") ("h3", "1.3.1. …") ("p", 본문) ("li", 번호 목록 한 줄) ("eq", 수식 한 줄)
  ("cap", "표 1.", 제목) ("table", 머리행, 행들, 열 너비 비율, 옵션 dict) ("note", 표 주석)
  ("fig", 그림 경로, 너비 cm) ("figcap", "그림 1.", 제목) ("ack", 문구[, 머리말 — 기본 "Acknowledgments: "]) ("refhead", "참고 문헌") ("ref", 문헌)
  ("pagebreak",)
본문 문자열의 **굵게** 표시는 굵은 글씨가 된다.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import struct
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
EMU_PER_CM = 360000
TABLE_WIDTH = 10465  # 양식 표 너비(dxa)

# ---------- 양식에서 가져온 서식(문단 속성 pPr, 글자 속성 rPr) ----------
PPR = {
    "h1": '<w:pPr><w:pBdr><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
          '<w:between w:val="nil"/></w:pBdr><w:keepNext/><w:spacing w:before="240" w:after="60" w:line="228" w:lineRule="auto"/>'
          '<w:ind w:right="400"/><w:jc w:val="left"/></w:pPr>',
    "h2": '<w:pPr><w:keepNext/><w:spacing w:before="200" w:line="348" w:lineRule="auto"/><w:ind w:left="566"/></w:pPr>',
    "p": '<w:pPr><w:spacing w:after="200" w:line="228" w:lineRule="auto"/><w:ind w:left="566" w:firstLine="425"/><w:jc w:val="both"/></w:pPr>',
    "li": '<w:pPr><w:spacing w:after="120" w:line="228" w:lineRule="auto"/><w:ind w:left="991" w:hanging="425"/><w:jc w:val="both"/></w:pPr>',
    "eq": '<w:pPr><w:spacing w:after="100" w:line="348" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>',
    "cap": '<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="120" w:line="228" w:lineRule="auto"/>'
           '<w:ind w:left="1276" w:right="400"/><w:jc w:val="center"/></w:pPr>',
    "figcap": '<w:pPr><w:spacing w:before="60" w:after="240" w:line="228" w:lineRule="auto"/>'
              '<w:ind w:left="1276" w:right="400"/><w:jc w:val="center"/></w:pPr>',
    "note": '<w:pPr><w:spacing w:before="60" w:after="200" w:line="228" w:lineRule="auto"/><w:ind w:left="566"/></w:pPr>',
    "fig": '<w:pPr><w:keepNext/><w:spacing w:before="200" w:after="60"/><w:jc w:val="center"/></w:pPr>',
    "ack": '<w:pPr><w:spacing w:before="240" w:after="120" w:line="228" w:lineRule="auto"/></w:pPr>',
    "refhead": '<w:pPr><w:pBdr><w:top w:val="nil"/><w:left w:val="nil"/><w:bottom w:val="nil"/><w:right w:val="nil"/>'
               '<w:between w:val="nil"/></w:pBdr><w:spacing w:before="120" w:after="240" w:line="228" w:lineRule="auto"/>'
               '<w:ind w:right="400"/><w:jc w:val="left"/></w:pPr>',
    "ref": '<w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/><w:ind w:left="425" w:hanging="425"/><w:jc w:val="left"/></w:pPr>',
}
RPR = {
    "h1": '<w:rPr><w:b/><w:bCs/><w:color w:val="000000"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>',
    "h2": '<w:rPr><w:b/><w:bCs/></w:rPr>',
    "p": "", "li": "", "eq": "",
    "cap_label": '<w:rPr><w:b/><w:bCs/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>',
    "cap": '<w:rPr><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>',
    "note": '<w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr>',
    "ack_label": '<w:rPr><w:b/><w:bCs/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>',
    "ack": '<w:rPr><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>',
    "refhead": '<w:rPr><w:b/><w:bCs/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>',
    "ref": '<w:rPr><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>',
}
BOLD = "<w:b/><w:bCs/>"


def _with_bold(rpr: str) -> str:
    if "<w:b/>" in rpr:
        return rpr
    return rpr.replace("<w:rPr>", "<w:rPr>" + BOLD) if rpr else f"<w:rPr>{BOLD}</w:rPr>"


def runs(text: str, rpr: str = "") -> str:
    """'**굵게**' 표시를 처리한 w:r 목록. 별표 문자 자체(유의 수준 표시)는 '\\*'로 쓴다."""
    out = []
    for k, piece in enumerate(re.split(r"\*\*", text.replace("\\*", "\x00"))):
        if piece:
            style = _with_bold(rpr) if k % 2 else rpr
            out.append(f'<w:r>{style}<w:t xml:space="preserve">{escape(piece.replace(chr(0), "*"))}</w:t></w:r>')
    return "".join(out)


def para(kind: str, text: str) -> str:
    return f"<w:p>{PPR[kind]}{runs(text, RPR.get(kind, ''))}</w:p>"


def caption(kind: str, label: str, text: str) -> str:
    return f"<w:p>{PPR[kind]}{runs(label, RPR['cap_label'])}{runs(' ' + text, RPR['cap'])}</w:p>"


def table(header: list[str], rows: list[list[str]], widths: list[float], options: dict | None = None) -> str:
    """양식 표 서식: 위·아래 굵은 선(8), 머리행 아래 가는 선(4), 가운데 정렬. options: size(반 포인트, 기본 18=9pt),
    left(왼쪽 정렬 열 번호 목록), bold_rows(굵게 할 행 번호)."""
    options = options or {}
    size = options.get("size", 18)
    left = set(options.get("left", [0]))
    bold_rows = set(options.get("bold_rows", []))
    total = sum(widths)
    grid = [int(TABLE_WIDTH * w / total) for w in widths]
    grid[-1] += TABLE_WIDTH - sum(grid)
    size_rpr = f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'

    def cell(text: str, column: int, head: bool, bold: bool, last: bool) -> str:
        borders = '<w:tcBorders><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:tcBorders>' if head else ""
        jc = "left" if column in left else "center"
        rpr = f"<w:rPr>{BOLD if (head or bold) else ''}{size_rpr}</w:rPr>"
        keep = "" if last else "<w:keepNext/>"
        return (f'<w:tc><w:tcPr><w:tcW w:w="{grid[column]}" w:type="dxa"/>{borders}<w:vAlign w:val="center"/></w:tcPr>'
                f'<w:p><w:pPr>{keep}<w:spacing w:before="20" w:after="20" w:line="240" w:lineRule="auto"/><w:jc w:val="{jc}"/></w:pPr>'
                f"{runs(str(text), rpr)}</w:p></w:tc>")

    def row(values: list[str], head: bool, bold: bool, last: bool) -> str:
        cells = "".join(cell(value, k, head, bold, last) for k, value in enumerate(values))
        repeat = "<w:tblHeader/>" if head else ""
        return f'<w:tr><w:trPr><w:cantSplit/>{repeat}<w:jc w:val="center"/></w:trPr>{cells}</w:tr>'

    # 15행 이하 표는 한 쪽에 묶고(행마다 다음 행과 함께), 긴 표는 머리행을 반복하며 쪽을 넘겨 나뉘게 둔다
    split = len(rows) > 15
    body = row(header, True, False, False) + "".join(
        row(values, False, k in bold_rows, (k == len(rows) - 1) or (split and k >= 1)) for k, values in enumerate(rows))
    grid_xml = "".join(f'<w:gridCol w:w="{w}"/>' for w in grid)
    return ('<w:tbl><w:tblPr><w:tblW w:w="10465" w:type="dxa"/><w:jc w:val="center"/><w:tblInd w:w="0" w:type="dxa"/>'
            '<w:tblBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="000000"/>'
            '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="000000"/></w:tblBorders>'
            '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
            f'<w:tblLook w:val="0400" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
            f"</w:tblPr><w:tblGrid>{grid_xml}</w:tblGrid>{body}</w:tbl>")


def _png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        head = file.read(24)
    return struct.unpack(">II", head[16:24])


def figure(rid: str, picture_id: int, path: Path, width_cm: float) -> str:
    pixel_w, pixel_h = _png_size(path)
    cx = int(width_cm * EMU_PER_CM)
    cy = int(cx * pixel_h / pixel_w)
    return (f'<w:p>{PPR["fig"]}<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{picture_id}" name="그림 {picture_id}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{picture_id}" name="{escape(path.name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            "</wp:inline></w:drawing></w:r></w:p>")


# ---------- 양식 본문 나누기 ----------

def top_level(body: str) -> list[str]:
    """<w:body> 안의 최상위 요소를 원문 문자열 그대로 나눈다."""
    out, i, n = [], 0, len(body)
    while i < n:
        if body[i].isspace():
            i += 1
            continue
        tag = re.match(r"<(w:[A-Za-z]+)\b", body[i:]).group(1)
        end_open = body.index(">", i)
        if body[end_open - 1] == "/":
            out.append(body[i:end_open + 1])
            i = end_open + 1
            continue
        depth, j = 0, i
        for match in re.finditer(r"<(/?)" + tag + r"(?=[\s>/])[^>]*?(/?)>", body[i:]):
            if match.group(1) == "/":
                depth -= 1
            elif match.group(2) != "/":
                depth += 1
            if depth == 0:
                j = i + match.end()
                break
        out.append(body[i:j])
        i = j
    return out


def _text(element: str) -> str:
    return re.sub(r"<[^>]+>", "", element)


def replace_labeled(paragraph: str, label: str, text: str) -> str:
    """'한글 요약: …'처럼 굵은 머리말 + 본문인 문단의 글을 바꾼다(문단 속성과 첫·마지막 글자 속성 유지)."""
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", paragraph, re.S)
    rprs = re.findall(r"<w:r>(<w:rPr>.*?</w:rPr>)", paragraph, re.S)
    label_rpr = rprs[0] if rprs else ""
    body_rpr = rprs[-1] if rprs else ""
    return f"<w:p>{ppr.group(0) if ppr else ''}{runs(label, label_rpr)}{runs(text, body_rpr)}</w:p>"


def replace_plain(paragraph: str, text: str) -> str:
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", paragraph, re.S)
    rprs = re.findall(r"<w:r>(<w:rPr>.*?</w:rPr>)", paragraph, re.S)
    return f"<w:p>{ppr.group(0) if ppr else ''}{runs(text, rprs[0] if rprs else '')}</w:p>"


def load_content(path: Path):
    spec = importlib.util.spec_from_file_location("thesis_content", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build(template: Path, content_path: Path, output: Path) -> None:
    content = load_content(content_path)
    base = content_path.parent
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        with zipfile.ZipFile(template) as archive:
            archive.extractall(root)
        document = (root / "word/document.xml").read_text(encoding="utf-8")
        start = document.index("<w:body>") + len("<w:body>")
        end = document.rindex("</w:body>")
        elements = top_level(document[start:end])
        texts = [_text(element) for element in elements]

        # 앞부분: 첫 문단부터 '1. 서론' 직전까지(제목, 영문 제목, 왼쪽 여백 표, 저자, 소속, 요약, 핵심어)
        intro = next(k for k, text in enumerate(texts) if text.strip().startswith("1.") and "서론" in text)
        front = elements[:intro]
        for k, text in enumerate(texts[:intro]):
            stripped = text.strip()
            if k == 1:
                front[k] = replace_plain(front[k], content.TITLE_KO)
            elif k == 2:
                front[k] = replace_plain(front[k], content.TITLE_EN)
            elif stripped.startswith("한글 요약"):
                front[k] = replace_labeled(front[k], "한글 요약: ", content.ABSTRACT_KO)
            elif stripped.startswith("영문 요약"):
                front[k] = replace_labeled(front[k], "영문 요약: ", content.ABSTRACT_EN)
            elif stripped.startswith("핵심어"):
                english = bool(re.search(r"[A-Za-z]{4,}", stripped.split(":", 1)[-1][:20]))
                front[k] = replace_labeled(front[k], "핵심어: ", content.KEYWORDS_EN if english else content.KEYWORDS_KO)
        # 양식 앞부분의 고정 문구 중 바꿀 것(예: 소속 이메일). 문구가 한 런 안에 있어야 바뀐다.
        for old, new in getattr(content, "FRONT_REPLACE", {}).items():
            front = [element.replace(old, new) for element in front]
        # 마지막 구역 설정(w:sectPr). 양식은 둘째 구역에서 쪽 번호를 1부터 다시 시작해 2·3쪽이 모두 '2'로 찍히고
        # 마지막 쪽이 'N-1 of N'이 된다. 쪽 번호가 이어지도록 다시 시작 설정을 뺀다.
        section = re.sub(r'<w:pgNumType w:start="1"/>', "", elements[-1])

        # 그림 관계(rId)
        rels_path = root / "word/_rels/document.xml.rels"
        rels = rels_path.read_text(encoding="utf-8")
        used = {int(n) for n in re.findall(r'Id="rId(\d+)"', rels)}
        next_rid = max(used | {0}) + 1
        media = root / "word/media"
        media.mkdir(exist_ok=True)
        picture_id = 1000

        body = []
        for block in content.BLOCKS:
            kind = block[0]
            if kind in ("h1", "h2", "h3"):
                body.append(para("h1" if kind == "h1" else "h2", block[1]))
            elif kind in ("p", "li", "eq", "note", "ref", "refhead"):
                body.append(para(kind, block[1]))
            elif kind in ("cap", "figcap"):
                body.append(caption(kind, block[1], block[2]))
            elif kind == "table":
                body.append(table(block[1], block[2], block[3], block[4] if len(block) > 4 else None))
            elif kind == "fig":
                source = (base / block[1]).resolve() if not Path(block[1]).is_absolute() else Path(block[1])
                name = f"thesis_fig{picture_id}.png"
                shutil.copy(source, media / name)
                rid = f"rId{next_rid}"
                next_rid += 1
                rels = rels.replace("</Relationships>",
                                    f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                                    f'Target="media/{name}"/></Relationships>')
                body.append(figure(rid, picture_id, source, block[2]))
                picture_id += 1
            elif kind == "ack":
                label = block[2] if len(block) > 2 else "Acknowledgments: "
                body.append(f'<w:p>{PPR["ack"]}{runs(label, RPR["ack_label"])}{runs(block[1], RPR["ack"])}</w:p>')
            elif kind == "pagebreak":
                body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
            else:
                raise ValueError(f"알 수 없는 블록: {kind}")
        rels_path.write_text(rels, encoding="utf-8")

        types_path = root / "[Content_Types].xml"
        types = types_path.read_text(encoding="utf-8")
        if 'Extension="png"' not in types:
            types = types.replace("<Types ", "<Types ", 1).replace(
                "<Default ", '<Default Extension="png" ContentType="image/png"/><Default ', 1)
            types_path.write_text(types, encoding="utf-8")

        new_document = document[:start] + "".join(front) + "".join(body) + section + document[end:]
        (root / "word/document.xml").write_text(new_document, encoding="utf-8")

        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists():
            output.unlink()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(root).as_posix())
    print(f"written {output}")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
