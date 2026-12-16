"""ハンズオン用の素材（候補物件・PDF・PowerPoint テンプレート）を作る。

- data/candidate_sites.csv      出店候補物件（20件）
- data/docs/*.pdf               出店ガイドライン・審査委員会議事録・現地調査報告（tools/doc_sources/*.md から作る）
- data/templates/snowmart_template.pptx   CoWork にアップロードする SnowMart の PowerPoint テンプレート

店舗・競合・エリア・日次売上・レビューの CSV は generate_base_data.py が作る。
実行: python3 tools/generate_handson_assets.py
"""
import copy
import csv
import os
import re
import urllib.request

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SOURCES = os.path.join(ROOT, "tools", "doc_sources")
FONT_DIR = os.path.join(ROOT, "tools", ".fonts")
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/bizudgothic/{}"

BRAND_GREEN = "0E7C66"
BRAND_DARK = "1B3A33"
BRAND_YELLOW = "F2B33D"
BRAND_LIGHT = "EEF5F2"

# ============================================================
# 1. 出店候補物件
# ============================================================
# 評価点は出店ガイドライン 6章の5項目（各20点）。数値だけで並べると C02 熊本が1位だが、
# 現地調査報告に浸水想定区域と書かれているため見送り。正解は C01 新潟、次点 C04 京都。
SITES = [
    # id, name, pref, city, address, station, walk, access, lat, lon, floor, rent, pop, daytime, comp,
    # own_id, own_m, closures, parking, exp_daily, scores(5), survey_date, surveyor
    ("C01", "新潟駅南口", "新潟県", "新潟市中央区", "新潟市中央区 笹口1丁目付近", "新潟", 2, "駅近", 37.910, 139.062, 95, 620000, 12400, 16800, 1, "S004", 1850, 0, 0, 560000, (18, 19, 20, 16, 18), "2026-11-05", "佐藤"),
    ("C02", "熊本 通町筋", "熊本県", "熊本市中央区", "熊本市中央区 上通町付近", "通町筋（市電）", 3, "駅近", 32.804, 130.711, 110, 700000, 15200, 24000, 1, "", None, 0, 0, 590000, (20, 19, 20, 16, 19), "2026-11-10", "中村"),
    ("C03", "天神 西通り", "福岡県", "福岡市中央区", "福岡市中央区 大名2丁目付近", "天神", 2, "駅近", 33.589, 130.396, 85, 880000, 18500, 41000, 3, "S398", 250, 0, 0, 600000, (20, 16, 4, 18, 20), "2026-10-28", "中村"),
    ("C04", "京都 烏丸御池", "京都府", "京都市中京区", "京都市中京区 烏丸通御池付近", "烏丸御池", 1, "駅近", 35.011, 135.760, 75, 900000, 9200, 21000, 2, "S488", 1200, 0, 0, 530000, (16, 17, 18, 17, 17), "2026-11-12", "山本"),
    ("C05", "三軒茶屋 茶沢通り", "東京都", "世田谷区", "世田谷区 三軒茶屋2丁目付近", "三軒茶屋", 4, "駅近", 35.645, 139.670, 90, 1050000, 22000, 14000, 3, "S089", 420, 0, 0, 320000, (20, 16, 14, 19, 19), "2026-10-20", "鈴木"),
    ("C06", "新宿 西口", "東京都", "新宿区", "新宿区 西新宿1丁目付近", "新宿", 2, "駅近", 35.691, 139.698, 70, 1300000, 25000, 60000, 7, "S160", 700, 1, 0, 520000, (20, 6, 16, 18, 20), "2026-10-21", "鈴木"),
    ("C07", "金沢 香林坊", "石川県", "金沢市", "金沢市 香林坊1丁目付近", "香林坊（バス停）", 1, "幹線道路沿い", 36.561, 136.655, 100, 550000, 8500, 15000, 2, "S064", 900, 2, 4, 470000, (15, 17, 17, 14, 15), "2026-11-06", "佐藤"),
    ("C08", "仙台 一番町", "宮城県", "仙台市青葉区", "仙台市青葉区 一番町3丁目付近", "広瀬通", 5, "駅近", 38.261, 140.871, 95, 600000, 11000, 26000, 2, "S021", 1500, 0, 0, 470000, (17, 17, 19, 15, 15), "2026-11-07", "佐藤"),
    ("C09", "広島 八丁堀", "広島県", "広島市中区", "広島市中区 八丁堀付近", "八丁堀（市電）", 3, "駅近", 34.395, 132.461, 80, 650000, 10000, 22000, 3, "S245", 700, 0, 0, 470000, (16, 15, 16, 15, 17), "2026-11-13", "山本"),
    ("C10", "札幌 大通", "北海道", "札幌市中央区", "札幌市中央区 大通西3丁目付近", "大通", 2, "駅近", 43.060, 141.354, 90, 680000, 13000, 30000, 3, "S396", 800, 0, 0, 420000, (17, 15, 16, 13, 18), "2026-11-04", "佐藤"),
    ("C11", "静岡 呉服町", "静岡県", "静岡市葵区", "静岡市葵区 呉服町2丁目付近", "新静岡", 4, "駅近", 34.975, 138.384, 85, 520000, 9500, 18000, 2, "S316", 1100, 0, 0, 480000, (16, 17, 18, 14, 16), "2026-11-14", "伊藤"),
    ("C12", "岡山 駅前", "岡山県", "岡山市北区", "岡山市北区 駅前町付近", "岡山", 1, "駅近", 34.666, 133.918, 65, 600000, 8000, 20000, 5, "S043", 2400, 0, 0, 500000, (15, 8, 18, 14, 20), "2026-11-13", "山本"),
    ("C13", "那覇 おもろまち", "沖縄県", "那覇市", "那覇市 おもろまち3丁目付近", "おもろまち", 6, "幹線道路沿い", 26.226, 127.698, 120, 450000, 9000, 12000, 3, "S182", 1300, 0, 10, 380000, (15, 15, 18, 11, 17), "2026-11-11", "中村"),
    ("C14", "柏の葉キャンパス", "千葉県", "柏市", "柏市 若柴付近", "柏の葉キャンパス", 5, "駅近", 35.893, 139.952, 100, 380000, 7000, 8500, 1, "S324", 1600, 0, 6, 300000, (13, 19, 19, 14, 13), "2026-10-22", "鈴木"),
    ("C15", "津田沼 南口", "千葉県", "船橋市", "船橋市 前原西2丁目付近", "津田沼", 3, "駅近", 35.690, 140.020, 80, 600000, 14000, 15000, 3, "S310", 900, 0, 0, 290000, (18, 15, 16, 13, 15), "2026-10-23", "鈴木"),
    ("C16", "新豊田 国道沿い", "愛知県", "豊田市", "豊田市 喜多町付近（国道153号沿い）", "新豊田", 12, "幹線道路沿い", 35.085, 137.160, 130, 350000, 6000, 7000, 2, "S105", 1800, 0, 12, 250000, (12, 17, 19, 15, 9), "2026-11-14", "伊藤"),
    ("C17", "長野駅 東口", "長野県", "長野市", "長野市 栗田付近", "長野", 4, "駅近", 36.643, 138.191, 90, 300000, 6500, 9000, 1, "S318", 1600, 0, 3, 260000, (13, 19, 19, 12, 11), "2026-11-06", "佐藤"),
    ("C18", "みなとみらい 新高島", "神奈川県", "横浜市西区", "横浜市西区 みなとみらい5丁目付近", "新高島", 3, "駅近", 35.461, 139.628, 70, 1200000, 9000, 38000, 4, "S305", 400, 0, 0, 510000, (17, 14, 10, 17, 18), "2026-10-24", "鈴木"),
    ("C19", "梅田 中津", "大阪府", "大阪市北区", "大阪市北区 中津1丁目付近", "中津", 4, "駅近", 34.709, 135.496, 75, 950000, 16000, 34000, 3, "S298", 350, 0, 0, 490000, (18, 15, 11, 17, 16), "2026-11-12", "山本"),
    ("C20", "神戸 三宮", "兵庫県", "神戸市中央区", "神戸市中央区 三宮町1丁目付近", "三ノ宮", 2, "駅近", 34.692, 135.195, 80, 700000, 12000, 28000, 2, "S217", 1000, 0, 0, 400000, (16, 17, 18, 15, 16), "2026-11-12", "山本"),
]

SITE_FIELDS = ["SITE_ID", "SITE_NAME", "PREFECTURE", "CITY", "ADDRESS_HINT", "NEAREST_STATION", "WALK_MINUTES",
               "ACCESS_TYPE", "LATITUDE", "LONGITUDE", "FLOOR_AREA_SQM", "MONTHLY_RENT_JPY",
               "TRADE_AREA_POPULATION", "DAYTIME_POPULATION", "COMPETITORS_500M", "NEAREST_OWN_STORE_ID",
               "NEAREST_OWN_STORE_M", "CLOSURES_3Y", "PARKING_SPACES", "CAN_OPERATE_24H",
               "EXPECTED_DAILY_SALES_JPY", "SCORE_POPULATION", "SCORE_COMPETITION", "SCORE_DISTANCE",
               "SCORE_INCOME", "SCORE_ACCESS", "TOTAL_SCORE", "SURVEY_DATE", "SURVEYOR", "STATUS"]


def write_candidate_sites():
    path = os.path.join(DATA, "candidate_sites.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(SITE_FIELDS)
        for s in SITES:
            (sid, name, pref, city, addr, station, walk, access, lat, lon, floor, rent, pop, daytime, comp,
             own_id, own_m, closures, parking, exp_daily, scores, survey_date, surveyor) = s
            w.writerow([sid, name, pref, city, addr, station, walk, access, lat, lon, floor, rent, pop, daytime,
                        comp, own_id, "" if own_m is None else own_m, closures, parking, "TRUE", exp_daily,
                        *scores, sum(scores), survey_date, surveyor, "審査待ち"])
    print(f"  candidate_sites.csv: {len(SITES)} rows")


# ============================================================
# 2. PDF 文書（Markdown のサブセットを reportlab で描く）
# ============================================================
DOCS = [
    ("guideline_2026.md", "guideline_2026.pdf"),
    ("committee_minutes_2026_11.md", "committee_minutes_2026_11.pdf"),
    ("site_survey_east.md", "site_survey_east.pdf"),
    ("site_survey_kanto.md", "site_survey_kanto.pdf"),
    ("site_survey_west.md", "site_survey_west.pdf"),
    ("site_survey_kyushu.md", "site_survey_kyushu.pdf"),
]


def ensure_fonts():
    os.makedirs(FONT_DIR, exist_ok=True)
    for name in ("BIZUDGothic-Regular.ttf", "BIZUDGothic-Bold.ttf"):
        path = os.path.join(FONT_DIR, name)
        if not os.path.exists(path):
            print(f"  downloading {name} (SIL Open Font License)")
            urllib.request.urlretrieve(FONT_URL.format(name), path)
    pdfmetrics.registerFont(TTFont("JP", os.path.join(FONT_DIR, "BIZUDGothic-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("JP-Bold", os.path.join(FONT_DIR, "BIZUDGothic-Bold.ttf")))
    pdfmetrics.registerFontFamily("JP", normal="JP", bold="JP-Bold", italic="JP", boldItalic="JP-Bold")


def styles():
    green = colors.HexColor("#" + BRAND_GREEN)
    dark = colors.HexColor("#" + BRAND_DARK)
    base = dict(fontName="JP", wordWrap="CJK", textColor=colors.HexColor("#222222"))
    return {
        "h1": ParagraphStyle("h1", fontSize=17, leading=24, spaceAfter=4, textColor=dark, fontName="JP-Bold",
                             wordWrap="CJK"),
        "meta": ParagraphStyle("meta", fontSize=8.5, leading=12, spaceAfter=10, **{**base, "textColor": colors.grey}),
        # 白抜き文字は AI_PARSE_DOCUMENT が読み違えやすい（「那覇」→「部類」など）ので、淡い地に濃い文字にする
        "h2": ParagraphStyle("h2", fontSize=12.5, leading=18, spaceBefore=10, spaceAfter=5, textColor=dark,
                             backColor=colors.HexColor("#" + BRAND_LIGHT), borderColor=green, borderWidth=0,
                             borderPadding=(3, 4, 3, 4), fontName="JP-Bold", wordWrap="CJK"),
        "h3": ParagraphStyle("h3", fontSize=10.5, leading=15, spaceBefore=6, spaceAfter=3, textColor=green,
                             fontName="JP-Bold", wordWrap="CJK"),
        "body": ParagraphStyle("body", fontSize=9.5, leading=15, spaceAfter=3, **base),
        "cell": ParagraphStyle("cell", fontSize=9, leading=13, **base),
        "cell_h": ParagraphStyle("cell_h", fontSize=9, leading=13, fontName="JP-Bold", wordWrap="CJK",
                                 textColor=colors.white),
    }


def inline(text):
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def md_to_flowables(md, st):
    flow, bullets, table = [], [], []
    lines = md.splitlines()

    def flush_bullets():
        if bullets:
            items = [ListItem(Paragraph(inline(b), st["body"]), leftIndent=12 + 12 * lvl, value="•")
                     for lvl, b in bullets]
            flow.append(ListFlowable(items, bulletType="bullet", start="•", bulletFontName="JP",
                                     bulletFontSize=8, leftIndent=12))
            bullets.clear()

    def flush_table():
        if table:
            rows = [r for r in table if not re.match(r"^\|\s*-", r)]
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            data = [[Paragraph(inline(c), st["cell_h"] if i == 0 else st["cell"]) for c in row]
                    for i, row in enumerate(cells)]
            ncol = len(cells[0])
            width = 170 * mm
            col_w = [width * 0.28] + [width * 0.72 / (ncol - 1)] * (ncol - 1) if ncol > 1 else [width]
            t = Table(data, colWidths=col_w, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + BRAND_DARK)),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#" + BRAND_LIGHT)]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B7C9C2")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            flow.extend([t, Spacer(1, 6)])
            table.clear()

    for i, line in enumerate(lines):
        if line.startswith("|"):
            flush_bullets()
            table.append(line)
            continue
        flush_table()
        m_bullet = re.match(r"^(\s*)- (.*)", line)
        m_num = re.match(r"^(\d+)\. (.*)", line)
        if m_bullet:
            bullets.append((len(m_bullet.group(1)) // 2, m_bullet.group(2)))
            continue
        flush_bullets()
        if line.startswith("# "):
            flow.append(Paragraph(inline(line[2:]), st["h1"]))
        elif line.startswith("## "):
            flow.append(Paragraph(inline(line[3:]), st["h2"]))
        elif line.startswith("### "):
            flow.append(Paragraph(inline(line[4:]), st["h3"]))
        elif m_num:
            flow.append(Paragraph(f"{m_num.group(1)}. {inline(m_num.group(2))}", st["body"]))
        elif line.strip() == "":
            continue
        elif i >= 2 and lines[i - 2].startswith("# "):  # タイトル直後の文書番号の行
            flow.append(Paragraph(inline(line), st["meta"]))
        else:
            flow.append(Paragraph(inline(line), st["body"]))
    flush_bullets()
    flush_table()
    return flow


def build_pdfs():
    ensure_fonts()
    st = styles()
    out_dir = os.path.join(DATA, "docs")
    os.makedirs(out_dir, exist_ok=True)
    for src, dst in DOCS:
        md = open(os.path.join(SOURCES, src), encoding="utf-8").read()
        title = md.splitlines()[0].lstrip("# ").strip()

        def on_page(canvas, doc, title=title):
            canvas.saveState()
            canvas.setFillColor(colors.HexColor("#" + BRAND_GREEN))
            canvas.rect(0, A4[1] - 7 * mm, A4[0], 7 * mm, stroke=0, fill=1)
            canvas.setFillColor(colors.white)
            canvas.setFont("JP-Bold", 9)
            canvas.drawString(15 * mm, A4[1] - 5 * mm, "SnowMart")
            canvas.setFont("JP", 8)
            canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 5 * mm, "スノーマート株式会社　社外秘（ハンズオン用の架空データ）")
            canvas.setFillColor(colors.grey)
            canvas.drawString(15 * mm, 10 * mm, title)
            canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"{doc.page}")
            canvas.restoreState()

        doc = SimpleDocTemplate(os.path.join(out_dir, dst), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                                topMargin=16 * mm, bottomMargin=18 * mm, title=title, author="SnowMart")
        doc.build(md_to_flowables(md, st), onFirstPage=on_page, onLaterPages=on_page)
        print(f"  docs/{dst}")


# ============================================================
# 3. PowerPoint テンプレート（16:9、SnowMart のブランド）
# ============================================================
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
THEME_COLORS = {"dk2": BRAND_DARK, "lt2": BRAND_LIGHT, "accent1": BRAND_GREEN, "accent2": BRAND_YELLOW,
                "accent3": "2F6FA3", "accent4": "8DBF3F", "accent5": "D9653B", "accent6": "6B7C78"}
JP_FONT = "游ゴシック"


def set_theme(prs):
    theme_part = None
    for rel in prs.slide_master.part.rels.values():
        if rel.reltype.endswith("/theme"):
            theme_part = rel.target_part
    root = etree.fromstring(theme_part.blob)
    scheme = root.find(".//a:clrScheme", NS)
    scheme.set("name", "SnowMart")
    for key, hexval in THEME_COLORS.items():
        node = scheme.find(f"a:{key}", NS)
        for child in list(node):
            node.remove(child)
        etree.SubElement(node, f"{{{NS['a']}}}srgbClr", val=hexval)
    for tag in ("majorFont", "minorFont"):
        font = root.find(f".//a:fontScheme/a:{tag}", NS)
        font.find("a:latin", NS).set("typeface", "Arial")
        font.find("a:ea", NS).set("typeface", JP_FONT)
    root.find(".//a:fontScheme", NS).set("name", "SnowMart")
    theme_part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def widen_to_16x9(prs):
    ratio = Inches(13.333) / prs.slide_width
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for holder in [prs.slide_master, *prs.slide_layouts]:
        for shp in holder.shapes:
            # 位置を自分で持つ図形だけ広げる（継承している placeholder はマスターに従う）
            if shp._element.find("./{*}spPr/{*}xfrm") is not None:
                shp.left, shp.width = int(shp.left * ratio), int(shp.width * ratio)


class Canvas:
    """python-pptx はマスター・レイアウトに図形を足せないので、作業用スライドで作って XML を移す。"""

    def __init__(self, prs):
        self.prs = prs
        self.scratch = prs.slides.add_slide(prs.slide_layouts[6])

    def place(self, holder, shape, back=False):
        el = shape._element
        el.getparent().remove(el)
        tree = holder.shapes._spTree
        ids = [int(n.get("id")) for n in tree.iter() if n.tag.endswith("}cNvPr") and n.get("id", "").isdigit()]
        el.find(".//{*}cNvPr").set("id", str(max(ids, default=1) + 1))
        tree.insert(2, el) if back else tree.append(el)

    def box(self, holder, x, y, w, h, fill, back=False, **kw):
        shape = add_box(self.scratch.shapes, x, y, w, h, fill, **kw)
        self.place(holder, shape, back)

    def textbox(self, holder, x, y, w, h):
        tb = self.scratch.shapes.add_textbox(x, y, w, h)
        return tb

    def drop_scratch(self):
        sld_ids = self.prs.slides._sldIdLst
        for sld in list(sld_ids):
            if self.prs.part.related_part(sld.rId) is self.scratch.part:
                self.prs.part.drop_rel(sld.rId)
                sld_ids.remove(sld)


def add_box(shapes, x, y, w, h, fill, text=None, size=12, color="FFFFFF", bold=False, align=PP_ALIGN.LEFT):
    box = shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor.from_string(fill)
    box.line.fill.background()
    box.shadow.inherit = False
    if text:
        tf = box.text_frame
        tf.margin_left = tf.margin_right = Inches(0.2)
        p = tf.paragraphs[0]
        p.alignment = align
        run = p.add_run()
        run.text = text
        run.font.size, run.font.bold = Pt(size), bold
        run.font.color.rgb = RGBColor.from_string(color)
    return box


def style_title(ph, size, color, align=None, bold=True, bullet=True):
    for p in ph.text_frame.paragraphs:
        for r in p.runs:
            r.font.size = Pt(size)
    lst = ph._element.find(".//a:lstStyle", NS)
    if lst is None:
        return
    old = lst.find("a:lvl1pPr", NS)
    if old is not None:
        lst.remove(old)
    lvl = etree.Element(f"{{{NS['a']}}}lvl1pPr")
    lst.insert(0, lvl)
    if align:
        lvl.set("algn", align)
    if not bullet:
        lvl.set("marL", "0")
        lvl.set("indent", "0")
        etree.SubElement(lvl, f"{{{NS['a']}}}buNone")
    rpr = etree.SubElement(lvl, f"{{{NS['a']}}}defRPr", sz=str(size * 100), b="1" if bold else "0")
    fill = etree.SubElement(rpr, f"{{{NS['a']}}}solidFill")
    etree.SubElement(fill, f"{{{NS['a']}}}srgbClr", val=color)


def build_template():
    prs = Presentation()
    widen_to_16x9(prs)
    set_theme(prs)
    W, H = prs.slide_width, prs.slide_height
    master = prs.slide_master
    cv = Canvas(prs)

    # すべてのレイアウトに出る帯・ロゴ・フッター
    cv.box(master, 0, 0, W, Inches(0.12), BRAND_GREEN, back=True)
    cv.box(master, W - Inches(2.2), Inches(0.25), Inches(1.9), Inches(0.4), "FFFFFF", text="SnowMart",
           size=16, color=BRAND_GREEN, bold=True, align=PP_ALIGN.RIGHT)
    foot = cv.textbox(master, Inches(0.5), H - Inches(0.45), Inches(8), Inches(0.3))
    run = foot.text_frame.paragraphs[0].add_run()
    run.text = "スノーマート株式会社 店舗開発本部｜社外秘"
    run.font.size, run.font.color.rgb = Pt(9), RGBColor.from_string("6B7C78")
    cv.place(master, foot)
    for ph in master.placeholders:
        if ph.placeholder_format.type == 1:  # TITLE
            ph.top, ph.height = Inches(0.35), Inches(0.9)
            ph.left, ph.width = Inches(0.5), W - Inches(3.0)
            style_title(ph, 26, BRAND_DARK, align="l")
        elif ph.placeholder_format.idx == 1:  # BODY
            ph.top, ph.height = Inches(1.45), H - Inches(2.1)
            ph.left, ph.width = Inches(0.5), W - Inches(1.0)
            body_lst = master._element.find(".//{*}txStyles/{*}bodyStyle")
            for lvl, size in (("lvl1pPr", 2000), ("lvl2pPr", 1800), ("lvl3pPr", 1600)):
                rpr = body_lst.find(f"a:{lvl}/a:defRPr", NS)
                if rpr is not None:
                    rpr.set("sz", str(size))

    # 表紙レイアウト（0）：左に濃い緑のパネル
    cover = prs.slide_layouts[0]
    cv.box(cover, Inches(5.2), 0, Inches(0.18), H, BRAND_YELLOW, back=True)
    cv.box(cover, 0, 0, Inches(5.2), H, BRAND_DARK, back=True)
    for ph in cover.placeholders:
        if ph.placeholder_format.type in (3, 1):  # CENTER_TITLE / TITLE
            ph.left, ph.top, ph.width, ph.height = Inches(5.8), Inches(2.3), Inches(7.0), Inches(1.6)
            style_title(ph, 34, BRAND_DARK, align="l")
        else:
            ph.left, ph.top, ph.width, ph.height = Inches(5.8), Inches(4.1), Inches(7.0), Inches(1.4)
            style_title(ph, 16, "6B7C78", align="l", bold=False, bullet=False)
    brand = cv.textbox(cover, Inches(0.6), Inches(3.0), Inches(4.2), Inches(1.2))
    tf = brand.text_frame
    r = tf.paragraphs[0].add_run()
    r.text, r.font.size, r.font.bold = "SnowMart", Pt(40), True
    r.font.color.rgb = RGBColor.from_string("FFFFFF")
    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text, r2.font.size = "地域に根差した便利さを", Pt(14)
    r2.font.color.rgb = RGBColor.from_string(BRAND_YELLOW)
    cv.place(cover, brand)

    # 章扉レイアウト（2）：全面グリーン
    section = prs.slide_layouts[2]
    cv.box(section, 0, 0, W, H, BRAND_GREEN, back=True)
    for ph in section.placeholders:
        ph.left, ph.width = Inches(0.8), W - Inches(1.6)
        if ph.placeholder_format.type == 1:
            style_title(ph, 32, "FFFFFF", align="l")
        else:
            style_title(ph, 16, BRAND_LIGHT, align="l", bold=False)

    cv.drop_scratch()

    # 見本スライド（使い方の説明。生成時は削除してよい）
    s1 = prs.slides.add_slide(prs.slide_layouts[0])
    s1.shapes.title.text = "（見本）次の出店先のご提案"
    s1.placeholders[1].text = "2026年12月　店舗開発部\nこのテンプレートの見本スライドです。資料を作るときは削除してください"
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "（見本）本文スライド：1枚に言いたいことは1つ"
    body = s2.placeholders[1].text_frame
    body.text = "タイトルに結論を書く（例：新潟駅南口を第1候補として推奨）"
    for line in ["本文は箇条書き3〜5行まで", "数字には単位と期間を添える（例：想定日販 56万円）",
                 "ブランドカラー：グリーン #0E7C66 ／ イエロー #F2B33D ／ ダーク #1B3A33"]:
        body.add_paragraph().text = line
    s3 = prs.slides.add_slide(prs.slide_layouts[2])
    s3.shapes.title.text = "（見本）章扉"

    out = os.path.join(DATA, "templates", "snowmart_template.pptx")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    prs.save(out)
    print("  templates/snowmart_template.pptx")


if __name__ == "__main__":
    print("Generating hands-on assets...")
    write_candidate_sites()
    build_pdfs()
    build_template()
    print("Done.")
