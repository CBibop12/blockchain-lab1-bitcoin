"""Генерація звіту з лабораторної роботи №1 у форматі DOCX.

Оформлення відповідає типовим вимогам ДСТУ 3008:2015 до звітів:
А4; поля: ліве 30 мм, праве 15 мм, верхнє та нижнє 20 мм;
Times New Roman 14 пт; міжрядковий інтервал 1,5; абзацний відступ 1,25 см;
нумерація сторінок у правому верхньому куті (титульна сторінка не нумерується);
підписи рисунків — під рисунком, назви таблиць — над таблицею.

Усі числові дані беруться з data/*.json та data/*.csv, отриманих скриптами
block_structure.py та difficulty_analysis.py.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

ROOT = Path(__file__).resolve().parent.parent
DATA, FIG = ROOT / "data", ROOT / "figures"
OUT = ROOT / "report" / "Звіт_ЛР1_Bitcoin.docx"
REPO_URL = "https://github.com/CBibop12/blockchain-lab1-bitcoin"

FONT = "Times New Roman"
MONO = "Courier New"


# --------------------------------------------------------------------------
# Допоміжні функції форматування
# --------------------------------------------------------------------------

class Report:
    def __init__(self):
        self.doc = Document()
        self.fig_n = 0
        self.tab_n = 0
        self._setup()

    def _setup(self):
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Mm(297), Mm(210)
        sec.left_margin, sec.right_margin = Mm(30), Mm(15)
        sec.top_margin, sec.bottom_margin = Mm(20), Mm(20)
        sec.header_distance = Mm(10)
        sec.different_first_page_header_footer = True

        normal = self.doc.styles["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(14)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.space_before = pf.space_after = Pt(0)

        # номер сторінки у верхньому правому куті
        p = sec.header.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        self._field(p, "PAGE")

    @staticmethod
    def _field(paragraph, code):
        run = paragraph.add_run()
        for tag, text in (("begin", None), (None, code), ("separate", None), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            run._r.append(el)
            if tag == "separate":
                t = OxmlElement("w:t")
                t.text = "1"
                run._r.append(t)

    def p(self, text="", *, align="justify", indent=True, bold=False, italic=False,
          size=None, space_after=0, keep_next=False, highlight=False):
        """Абзац. Фрагменти між ** ** — напівжирні, між [[ ]] — підсвічені поля для заповнення."""
        par = self.doc.add_paragraph()
        par.alignment = {
            "justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
            "left": WD_ALIGN_PARAGRAPH.LEFT, "right": WD_ALIGN_PARAGRAPH.RIGHT,
        }[align]
        pf = par.paragraph_format
        pf.first_line_indent = Cm(1.25) if indent else Cm(0)
        pf.space_after = Pt(space_after)
        pf.keep_with_next = keep_next
        self._runs(par, text, bold=bold, italic=italic, size=size, highlight=highlight)
        return par

    @staticmethod
    def _runs(par, text, *, bold=False, italic=False, size=None, highlight=False, font=None):
        import re
        for part in re.split(r"(\*\*.+?\*\*|\[\[.+?\]\])", text):
            if not part:
                continue
            b, hl = bold, highlight
            if part.startswith("**"):
                part, b = part[2:-2], True
            elif part.startswith("[["):
                part, hl = "[" + part[2:-2] + "]", True
            r = par.add_run(part)
            r.bold, r.italic = b, italic
            if size:
                r.font.size = Pt(size)
            if font:
                r.font.name = font
                r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
            if hl:
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW

    def bullet(self, text):
        par = self.p("– " + text, indent=True)
        return par

    def h1(self, text, new_page=True):
        if new_page:
            self.page_break()
        par = self.p(text.upper(), align="center", indent=False, bold=True,
                     space_after=12, keep_next=True)
        return par

    def h2(self, text):
        par = self.p(text, align="justify", indent=True, bold=True, keep_next=True)
        par.paragraph_format.space_before = Pt(12)
        par.paragraph_format.space_after = Pt(6)
        return par

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def figure(self, name, caption, width_cm=16.0):
        self.fig_n += 1
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Cm(0)
        par.paragraph_format.space_before = Pt(6)
        par.paragraph_format.keep_with_next = True
        par.add_run().add_picture(str(FIG / name), width=Cm(width_cm))
        self.p(f"Рисунок {self.fig_n} – {caption}", align="center", indent=False,
               space_after=6)
        return self.fig_n

    def table(self, header, rows, widths_cm, caption, font_size=11, mono_cols=()):
        self.tab_n += 1
        cap = self.p(f"Таблиця {self.tab_n} – {caption}", align="left", indent=False,
                     keep_next=True)
        cap.paragraph_format.space_before = Pt(6)
        t = self.doc.add_table(rows=1, cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(header):
            self._cell(t.rows[0].cells[i], h, font_size, bold=True, center=True)
        for row in rows:
            cells = t.add_row().cells
            for i, v in enumerate(row):
                self._cell(cells[i], str(v), font_size,
                           font=MONO if i in mono_cols else None)
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
        # повтор шапки таблиці на новій сторінці
        trPr = t.rows[0]._tr.get_or_add_trPr()
        el = OxmlElement("w:tblHeader")
        el.set(qn("w:val"), "true")
        trPr.append(el)
        self.doc.add_paragraph().paragraph_format.line_spacing = 1.0
        return self.tab_n

    def _cell(self, cell, text, size, bold=False, center=False, font=None):
        cell.paragraphs[0].text = ""
        par = cell.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        par.paragraph_format.first_line_indent = Cm(0)
        par.paragraph_format.line_spacing = 1.0
        self._runs(par, text, bold=bold, size=size, font=font)

    def code(self, text, size=10):
        for line in text.strip("\n").split("\n"):
            par = self.doc.add_paragraph()
            par.paragraph_format.first_line_indent = Cm(0)
            par.paragraph_format.line_spacing = 1.0
            r = par.add_run(line if line else " ")
            r.font.name = MONO
            r._element.rPr.rFonts.set(qn("w:eastAsia"), MONO)
            r.font.size = Pt(size)

    def save(self):
        OUT.parent.mkdir(exist_ok=True)
        self.doc.save(OUT)


# --------------------------------------------------------------------------
# Дані
# --------------------------------------------------------------------------

def load():
    block = json.loads((DATA / "block_structure.json").read_text())
    monthly = list(csv.DictReader((DATA / "difficulty_2025.csv").open()))
    yearly = list(csv.DictReader((DATA / "difficulty_years.csv").open()))
    return block, monthly, yearly


def fmt_int(n) -> str:
    return f"{int(n):,}".replace(",", " ")


def fmt_d(d, digits=2) -> str:
    return f"{float(d):,.{digits}f}".replace(",", " ").replace(".", ",")


def fmt_pct(p) -> str:
    return "—" if p in ("", None) else f"{float(p):+.2f}".replace(".", ",") + " %"


SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def sci(x: float, digits=2) -> str:
    m, e = f"{x:.{digits}e}".split("e")
    return f"{m.replace('.', ',')}·10{str(int(e)).translate(SUP)}"


def growth(k: float) -> str:
    return "×" + (sci(k) if k >= 1000 else f"{k:.2f}".replace(".", ","))


def wrap_hex(h: str, n=32) -> str:
    return "\n".join(h[i:i + n] for i in range(0, len(h), n))


# --------------------------------------------------------------------------
# Зміст звіту
# --------------------------------------------------------------------------

UNIVERSITY = "Харківський національний університет імені В.Н. Каразіна"
DEPARTMENT = "Кафедра математичного моделювання та аналізу даних"
STUDENT = ("Виконав:", "студент групи ЗКС-31", "Рекачинський Олександр Станіславович")
TEACHER = ("Перевірила:", "Доцент", "Родінко Марія Юріївна")
CITY = "Харків"


def title_page(r: Report):
    r.p("МІНІСТЕРСТВО ОСВІТИ І НАУКИ УКРАЇНИ", align="center", indent=False, bold=True)
    r.p(UNIVERSITY, align="center", indent=False, bold=True)
    r.p(DEPARTMENT, align="center", indent=False, bold=True)
    for _ in range(4):
        r.p(indent=False)
    r.p("ЗВІТ", align="center", indent=False, bold=True, size=16)
    r.p("з лабораторної роботи №1", align="center", indent=False)
    r.p("з дисципліни «Технології блокчейн та криптовалютні операційні платформи»",
        align="center", indent=False)
    r.p("на тему: «Аналіз блокчейну криптовалютної платформи Bitcoin»",
        align="center", indent=False)
    for _ in range(3):
        r.p(indent=False)
    for line in (*STUDENT, "", *TEACHER):
        par = r.p(line, align="left", indent=False)
        par.paragraph_format.left_indent = Cm(9)
    for _ in range(6):
        r.p(indent=False)
    r.p(f"{CITY} – 2026", align="center", indent=False)


def section_goal(r: Report):
    r.h1("Мета роботи")
    r.p("Ознайомитись на практиці з мережею Bitcoin за допомогою ресурсів, що "
        "дозволяють оглядати блокчейни криптовалютних платформ (blockchain explorers): "
        "дослідити структуру блоку Bitcoin, перевірити механізми, що забезпечують "
        "цілісність ланцюга блоків (хеш-зв'язок, дерево Меркла, Proof-of-Work), "
        "та проаналізувати динаміку складності видобутку блоку (difficulty) у часі.")
    r.p("Для виконання роботи використано веб-інтерфейси та REST API блок-експлорерів "
        "btcscan.org, mempool.space і BlockCypher, а також мову Python 3 "
        "(бібліотеки requests, matplotlib, python-docx). Програмний код, отримані дані "
        f"та графіки розміщено в репозиторії {REPO_URL}.")


def task1(r: Report):
    r.h1("Хід роботи", new_page=False)
    r.h2("Завдання 1. Архітектура блокчейну та алгоритм консенсусу Proof-of-Work")
    r.p("Блокчейн Bitcoin — це розподілений реєстр транзакцій, який зберігається "
        "одночасно на тисячах вузлів однорангової (P2P) мережі. Дані групуються у "
        "блоки, кожен з яких складається із заголовка (80 байт) та списку транзакцій. "
        "Блоки утворюють ланцюг: заголовок кожного блоку містить хеш заголовка "
        "попереднього блоку (hashPrevBlock), тому зміна будь-якого байта в історичному "
        "блоці змінює його хеш і розриває всі наступні зв'язки.")
    r.p("Транзакції блоку об'єднуються у двійкове дерево хешів (дерево Меркла), корінь "
        "якого (Merkle root) записується у заголовок. Завдяки цьому заголовок "
        "«фіксує» весь набір транзакцій, а доказ належності транзакції до блоку має "
        "розмір лише O(log₂ n) хешів.")
    r.p("Узгодження стану реєстру між недовіреними вузлами забезпечує алгоритм "
        "консенсусу Proof-of-Work (PoW). Майнер перебирає значення полів заголовка "
        "(nonce, extraNonce у coinbase-транзакції, timestamp, біти версії) доти, "
        "доки подвійний хеш SHA-256 заголовка, інтерпретований як 256-бітове число, не "
        "стане меншим або рівним цільовому значенню target. Знайти таке значення можна "
        "лише перебором, а перевірити — одним обчисленням хешу. Вузли вважають дійсним "
        "ланцюг із найбільшою сумарною виконаною роботою, тому переписати історію можна "
        "лише маючи більшу обчислювальну потужність, ніж решта мережі. Параметр target "
        "автоматично коригується кожні 2016 блоків так, щоб середній інтервал між "
        "блоками залишався близьким до 10 хвилин.")


def task2(r: Report):
    r.h2("Завдання 2. Огляд ресурсів для перегляду блокчейнів (blockchain explorers)")
    r.p("Blockchain explorer — це сервіс, який індексує дані повного вузла мережі та "
        "надає зручний доступ до блоків, транзакцій, адрес і статистики мережі через "
        "веб-інтерфейс і, як правило, програмний інтерфейс (API). Під час роботи "
        "розглянуто ресурси, наведені в методичних вказівках, а також два додаткові "
        "ресурси. Їх порівняння подано в таблиці 1.")
    rows = [
        ("explorer.bitquery.io", "Bitcoin та понад 40 інших блокчейнів",
         "Аналітика потоків коштів, графи зв'язків адрес, статистика; дані через "
         "GraphQL API (потребує ключа)."),
        ("live.blockcypher.com/btc", "Bitcoin, Litecoin, Dogecoin, Dash, тестові мережі",
         "Простий інтерфейс; REST API без ключа з лімітами; додатково показує вузол, "
         "від якого отримано блок (relayed_by), та час його отримання."),
        ("btcscan.org", "Bitcoin (а також Ethereum, Monero, Liquid)",
         "Побудований на відкритому ПЗ Esplora; показує висоту, хеш, розмір, вагу, "
         "транзакції блоку; публічний REST API у форматі Esplora."),
        ("mempool.space (додатково)", "Bitcoin, тестові мережі, Liquid",
         "Відкритий код; візуалізація мемпулу і комісій, ідентифікація майнінг-пулів, "
         "історія коригувань складності та хешрейту; REST/WebSocket API."),
        ("blockstream.info (додатково)", "Bitcoin, Liquid",
         "Еталонна реалізація Esplora; мінімалістичний інтерфейс, сирі дані блоків "
         "і транзакцій через API."),
    ]
    r.table(["Ресурс", "Підтримувані мережі", "Основні можливості"], rows,
            [4.2, 4.3, 8.0], "Порівняння блок-експлорерів")
    r.p("Веб-сторінки explorer.bitquery.io та live.blockcypher.com захищені "
        "антибот-перевіркою Cloudflare, тому для автоматизованого збору даних "
        "використано REST API BlockCypher, а також API mempool.space і btcscan.org, "
        "які не потребують ключа. Для перехресної перевірки атрибути одного й того "
        "самого блоку отримувались з трьох незалежних джерел (див. завдання 3). "
        "Сторінки блоку №900 000 у двох експлорерах показано на рисунках 1 і 2.")
    r.figure("explorer_btcscan.png", "Сторінка блоку №900 000 в експлорері btcscan.org",
             width_cm=15.5)
    r.figure("explorer_mempool.png", "Сторінка блоку №900 000 в експлорері mempool.space",
             width_cm=14.0)


def task3(r: Report, b: dict):
    f = b["header_fields"]
    r.h2("Завдання 3. Аналіз структури блоку Bitcoin")
    r.p(f"Для аналізу обрано блок висотою {fmt_int(b['height'])}, видобутий "
        f"{b['time_utc'][:10]} о {b['time_utc'][11:19]} UTC майнінг-пулом ViaBTC. "
        "Скрипт src/block_structure.py завантажує атрибути блоку з mempool.space, "
        "btcscan.org і BlockCypher, а також «сирий» 80-байтний заголовок, після чого "
        "самостійно розбирає його на поля та перевіряє Proof-of-Work і корінь дерева "
        "Меркла. Значення всіх атрибутів у трьох експлорерах збіглися. Опис атрибутів "
        "блоку наведено в таблицях 2 і 3.")

    header_rows = [
        ("Version", f"{f['version']} ({b['version_hex']})",
         "Версія правил валідації. Старші біти 001 вказують на механізм сигналізації "
         "BIP 9; решта бітів використовується майнерами для перебору (version rolling, BIP 320)."),
        ("Previous block hash", f["prev_block_hash"],
         "Хеш заголовка попереднього блоку (№899 999). Створює ланцюговий зв'язок блоків."),
        ("Merkle root", f["merkle_root"],
         "Корінь дерева Меркла, побудованого з ідентифікаторів (txid) усіх транзакцій блоку."),
        ("Timestamp", f"{f['timestamp']} ({b['time_utc'][:19].replace('T', ' ')} UTC)",
         "Час створення блоку в UNIX-форматі, вказаний майнером. Має бути більшим за "
         "медіану 11 попередніх блоків."),
        ("Bits (nBits)", f"{f['bits']} ({b['bits_hex']})",
         "Цільове значення target у компактному форматі: 1 байт експоненти та 3 байти мантиси."),
        ("Nonce", fmt_int(f["nonce"]),
         "32-бітове число, яке майнер перебирає для пошуку хешу, меншого за target."),
    ]
    meta_rows = [
        ("Block hash", b["hash"],
         "Ідентифікатор блоку: SHA-256(SHA-256(заголовок)), записаний у зворотному порядку байтів. "
         "У самому блоці не зберігається, а обчислюється."),
        ("Height", fmt_int(b["height"]),
         "Висота — порядковий номер блоку від генезис-блоку (№0). Також записується в "
         "coinbase-транзакцію (BIP 34)."),
        ("Difficulty", fmt_d(b["difficulty_api"], 1),
         "Складність: у скільки разів поточний target менший за максимальний (target при difficulty = 1)."),
        ("Number of transactions", fmt_int(b["tx_count"]),
         "Кількість транзакцій у блоці, включно з coinbase-транзакцією."),
        ("Size", f"{fmt_int(b['size'])} байт",
         "Повний розмір серіалізованого блоку з даними witness (SegWit)."),
        ("Weight", f"{fmt_int(b['weight'])} WU",
         "Вага блоку (BIP 141): 4 × розмір без witness + розмір witness. Обмеження — 4 000 000 WU."),
        ("Virtual size", f"{fmt_int(b['vsize'])} vB", "Віртуальний розмір = вага / 4."),
        ("Median time", b["median_time_utc"][:19].replace("T", " ") + " UTC",
         "Медіана часових міток 11 попередніх блоків (BIP 113), використовується для таймлоків."),
        ("Block reward", f"{b['coinbase_outputs_sat'] / 1e8:.8f} BTC".replace(".", ","),
         f"Винагорода майнера: субсидія {b['subsidy_sat'] / 1e8:g} BTC + комісії "
         f"{b['fees_sat'] / 1e8:.8f} BTC.".replace(".", ",", 2)),
        ("Confirmations", "79 484 (на момент аналізу)",
         "Кількість блоків, доданих після цього блоку, включно з ним."),
    ]
    r.table(["Поле", "Значення для блоку №900 000", "Опис"], header_rows,
            [3.6, 5.6, 7.3], "Поля заголовка блоку Bitcoin №900 000", font_size=10,
            mono_cols=(1,))
    r.p("Крім полів заголовка, експлорери відображають атрибути, які не записані в "
        "заголовку безпосередньо, а обчислюються вузлом з даних блоку або його "
        "положення в ланцюгу (таблиця 3).", keep_next=True)
    r.table(["Атрибут", "Значення для блоку №900 000", "Опис"], meta_rows,
            [3.6, 5.6, 7.3], "Обчислювані атрибути блоку Bitcoin №900 000", font_size=10,
            mono_cols=(1,))

    # --- Розбір заголовка
    r.p("Заголовок блоку має фіксований розмір 80 байт; числові поля записано у "
        "порядку little-endian, а хеші — у зворотному порядку байтів відносно "
        "звичного відображення в експлорерах. Розбір «сирого» заголовка блоку "
        "№900 000 наведено в таблиці 4.", keep_next=True)
    h = b["header_hex"]
    parts = [("0–3", 4, "Version"), ("4–35", 32, "Previous block hash"),
             ("36–67", 32, "Merkle root"), ("68–71", 4, "Timestamp"),
             ("72–75", 4, "Bits"), ("76–79", 4, "Nonce")]
    rows, pos = [], 0
    for off, size, name in parts:
        rows.append((off, str(size), name, wrap_hex(h[pos:pos + size * 2], 32)))
        pos += size * 2
    r.table(["Байти", "Розмір", "Поле", "Шістнадцяткове значення (little-endian)"], rows,
            [1.8, 1.7, 3.8, 9.2], "Структура 80-байтного заголовка блоку №900 000",
            font_size=10, mono_cols=(3,))

    # --- Перевірки
    r.p("**Перевірка Proof-of-Work.** Поле bits = 0x17023774 кодує target так: перший "
        "байт 0x17 = 23 — довжина числа в байтах, решта 0x023774 — мантиса, отже "
        "target = 0x023774 · 256²⁰. У шістнадцятковому вигляді:")
    r.code(b["target_hex"], size=10)
    r.p("Подвійний SHA-256 від 80 байт заголовка, обчислений скриптом, дав значення")
    r.code(b["hash_computed"], size=10)
    r.p(f"яке збігається з хешем блоку з експлорерів. Хеш починається з "
        f"{b['hash_leading_zero_bits']} нульових бітів, тоді як target — з "
        f"{b['target_leading_zero_bits']}, тобто hash ≤ target і умова PoW виконується. "
        f"Обчислена за bits складність D = target_max / target = "
        f"{fmt_d(b['difficulty_computed'], 1)} збігається зі значенням, яке повертають "
        f"експлорери. Математичне сподівання кількості хешів для знаходження такого блоку "
        f"становить 2²⁵⁶ / (target + 1) ≈ {sci(b['expected_hashes'])}.")
    r.p(f"**Перевірка кореня дерева Меркла.** Скрипт завантажив txid усіх "
        f"{fmt_int(b['tx_count'])} транзакцій блоку і побудував дерево Меркла: на кожному "
        f"рівні сусідні хеші попарно конкатенуються і хешуються SHA-256 двічі, а за "
        f"непарної кількості вузлів останній дублюється. Дерево має "
        f"{b['merkle_tree_depth']} рівнів (2{str(b['merkle_tree_depth']).translate(SUP)} = "
        f"{2 ** b['merkle_tree_depth']} ≥ {b['tx_count']}), а отриманий корінь збігся з полем "
        f"Merkle root заголовка. Отже, для доведення належності будь-якої транзакції до "
        f"цього блоку достатньо {b['merkle_tree_depth']} хешів.")
    r.p("**Перевірка зв'язку з попереднім блоком.** Поле Previous block hash заголовка "
        "збігається з хешем блоку №899 999, отриманим окремим запитом, що підтверджує "
        "ланцюгову структуру.")
    r.p(f"**Coinbase-транзакція.** Перша транзакція блоку не має входів і створює нові "
        f"монети. Її скрипт починається з байтів 03 a0bb0d — це висота блоку "
        f"0x0dbba0 = 900 000 (вимога BIP 34), далі міститься мітка майнера "
        f"«/ViaBTC/Mined by …». Після чотирьох халвінгів (900 000 div 210 000 = 4) субсидія "
        f"становить 50 / 2⁴ = 3,125 BTC; разом із комісіями "
        f"{b['fees_sat'] / 1e8:.8f} BTC майнер отримав {b['coinbase_outputs_sat'] / 1e8:.8f} BTC, "
        f"що збігається з даними BlockCypher.".replace("0.", "0,").replace("3.14", "3,14"))


def task4(r: Report, monthly, yearly):
    r.h2("Завдання 4. Аналіз зміни складності видобутку блоку")
    r.p("**Методика.** Для кожного місяця 2025 року (12 блоків) та для кожного з "
        "п'яти років 2010, 2014, 2018, 2022 і 2026 (5 блоків) скрипт "
        "src/difficulty_analysis.py генерує випадковий момент часу в межах відповідного "
        "періоду (генератор псевдовипадкових чисел із фіксованим seed = 2026 для "
        "відтворюваності), визначає через API mempool.space блок, видобутий у цей момент, "
        "та отримує його атрибути. Для контексту на графіки нанесено також повну історію "
        "коригувань складності (сірою лінією). Хешрейт мережі оцінено за формулою "
        "H ≈ D · 2³² / 600 с.")

    # --- 2025
    rows = [(m["label"], fmt_int(m["height"]), m["time_utc"][:16], fmt_d(m["difficulty"]),
             fmt_pct(m["change_pct"]), f"{float(m['hashrate_ehs']):.0f}")
            for m in monthly]
    r.table(["Місяць", "Висота", "Дата і час (UTC)", "Difficulty", "Зміна", "Хешрейт, EH/s"],
            rows, [1.8, 2.2, 3.6, 4.6, 2.2, 2.1],
            "Складність видобутку випадково обраних блоків 2025 року", font_size=11)
    r.figure("difficulty_2025.png", "Динаміка складності видобутку блоку протягом 2025 року")
    r.figure("difficulty_2025_change.png",
             "Відносна зміна складності між обраними блоками сусідніх місяців 2025 року")
    first, last = float(monthly[0]["difficulty"]), float(monthly[-1]["difficulty"])
    r.p(f"Протягом 2025 року складність зросла з {fmt_d(first / 1e12)} трлн "
        f"(блок №{fmt_int(monthly[0]['height'])}, січень) до {fmt_d(last / 1e12)} трлн "
        f"(блок №{fmt_int(monthly[-1]['height'])}, грудень), тобто на "
        f"{(last / first - 1) * 100:.1f} %.".replace(".", ",", 1).replace("%.", "%.") +
        " Між сусідніми обраними блоками пройшло від 1 до 4 періодів по 2016 блоків, "
        "тому зміни відображають сумарний ефект кількох коригувань. Зростання "
        "нерівномірне: найбільші прирости припадають на квітень (+8,3 %), червень "
        "(+6,6 %) та вересень (+9,7 %), а в березні, травні та грудні складність "
        "дещо знизилась.")
    r.p("Загалом у 2025 році відбулося 26 коригувань складності; кожне змінювало "
        "складність не більше ніж на 8 % (від −7,48 % 29.06.2025 до +7,96 % 12.07.2025). "
        "Мінімальне значення року — 108,11 трлн (27.01.2025), максимальне — 155,97 трлн "
        "(29.10.2025). Різке зниження наприкінці червня та відновлення в липні вибірка "
        "з одним блоком на місяць не зафіксувала, що показує обмеженість вибіркового "
        "підходу. Оцінений хешрейт мережі зріс приблизно з 790 до 1060 EH/s і "
        "у вересні 2025 року перевищив 1 ZH/s (10²¹ H/s).")

    # --- роки
    rows = [(y["label"], fmt_int(y["height"]), y["time_utc"][:16], fmt_d(y["difficulty"]),
             "—" if not y["change_pct"] else growth(float(y["change_pct"]) / 100 + 1),
             sci(float(y["hashrate_ehs"]) * 1e18))
            for y in yearly]
    r.table(["Рік", "Висота", "Дата і час (UTC)", "Difficulty", "Зростання",
             "Хешрейт, H/s"], rows, [1.4, 2.0, 3.4, 4.8, 2.4, 2.5],
            "Складність видобутку випадково обраних блоків у різні роки", font_size=11)
    r.figure("difficulty_years.png",
             "Складність видобутку блоку в 2010–2026 роках (логарифмічна шкала)")
    ratio = float(yearly[-1]["difficulty"]) / float(yearly[0]["difficulty"])
    r.p(f"За досліджений період складність зросла з {fmt_d(yearly[0]['difficulty'])} "
        f"(2010 рік) до {fmt_d(float(yearly[-1]['difficulty']) / 1e12)} трлн (2026 рік), "
        f"тобто приблизно в {sci(ratio)} разів, тому графік побудовано в логарифмічному "
        "масштабі. Темп зростання поступово сповільнюється: за 2010–2014 роки складність "
        "зросла приблизно в 5,1 млн разів (перехід від CPU до GPU, FPGA і перших "
        "ASIC-майнерів), за 2014–2018 — у 205 разів (масове поширення ASIC), "
        "за 2018–2022 — у 5,1 раза, за 2022–2026 — у 3,6 раза. Сучасне зростання "
        "визначається вже не стрибками технологій, а поступовим нарощуванням "
        "потужностей майнінгових ферм і підвищенням енергоефективності обладнання.")
    r.p("У 2026 році складність коливалась у межах 124,93–148,36 трлн і не "
        "перевищила максимуму жовтня 2025 року (155,97 трлн); найбільше зниження "
        "за одне коригування становило −11,2 %. Це підтверджує, що складність "
        "не лише зростає, а й автоматично знижується, коли частина майнерів "
        "відключає обладнання (наприклад, через зниження прибутковості майнінгу).")


def conclusions(r: Report, b, monthly, yearly):
    r.h1("Висновки")
    r.p("У ході лабораторної роботи практично досліджено блокчейн Bitcoin за допомогою "
        "блок-експлорерів btcscan.org, mempool.space і BlockCypher та їхніх REST API.")
    r.p("1. Розглянуто будову блоку на прикладі блоку №900 000: 80-байтний заголовок "
        "із шести полів (version, hashPrevBlock, Merkle root, timestamp, bits, nonce) "
        "та список із 1 562 транзакцій. Самостійно реалізовано розбір заголовка, "
        "обчислення хешу блоку, перевірку умови Proof-of-Work і побудову дерева Меркла. "
        "Усі обчислені значення збіглися з даними трьох незалежних експлорерів, що "
        "демонструє ключову властивість блокчейну: будь-який учасник може незалежно "
        "перевірити коректність даних, не довіряючи джерелу.")
    r.p("2. Встановлено, що хеш блоку містить 79 провідних нульових бітів при "
        "target з 78 нульовими бітами; для знаходження такого хешу мережа в середньому "
        "виконує близько 5,5·10²³ обчислень SHA-256d, тоді як перевірка потребує "
        "одного обчислення. Саме ця асиметрія лежить в основі захисту від підробки історії.")
    r.p("3. Аналіз 12 блоків 2025 року показав зростання складності на 35 % за рік "
        "із тимчасовими зниженнями (березень, травень, грудень). Аналіз 5 блоків "
        "2010–2026 років показав зростання складності приблизно в 2·10¹⁰ разів зі "
        "сповільненням відносного темпу зростання з кожним періодом.")
    r.p("4. Механізм коригування складності кожні 2016 блоків працює як зворотний "
        "зв'язок: складність відстежує загальний хешрейт мережі (а не ціну чи кількість "
        "транзакцій) і утримує середній час генерації блоку близько 10 хвилин, що "
        "забезпечує передбачуваний графік емісії Bitcoin.")


def answers(r: Report):
    r.h1("Відповіді на контрольні запитання")
    r.h2("1. Які особливості відрізняють бази даних від блокчейну?")
    r.p("Традиційна база даних керується одним адміністратором (організацією), який "
        "має повні права на створення, читання, зміну та видалення записів (CRUD); "
        "користувачі мають довіряти власнику. Блокчейн — децентралізований реєстр, "
        "копія якого зберігається на багатьох незалежних вузлах; записи лише додаються "
        "(append-only) і після підтвердження практично незмінні, а згода щодо стану "
        "досягається алгоритмом консенсусу без довіреної сторони. Інші відмінності:")
    for t in ("прозорість — у публічному блокчейні будь-хто може переглянути й перевірити "
              "всі транзакції, тоді як доступ до БД обмежується власником;",
              "стійкість — блокчейн витримує відмову або зловмисну поведінку частини "
              "вузлів (візантійська стійкість), БД зазвичай має одну точку відмови або "
              "контролю;",
              "продуктивність — БД обробляє тисячі–мільйони операцій за секунду, Bitcoin — "
              "кілька транзакцій за секунду, оскільки кожна операція перевіряється "
              "всією мережею;",
              "конфіденційність і вартість — БД легко обмежує доступ до даних і дешевша "
              "в обслуговуванні, блокчейн потребує ресурсів на консенсус і зберігання "
              "повної історії на кожному вузлі."):
        r.bullet(t)

    r.h2("2. Поясніть, як працює блокчейн, опишіть його основні характеристики.")
    r.p("Користувач формує транзакцію, підписує її своїм приватним ключем і надсилає "
        "в P2P-мережу. Вузли перевіряють підпис і відсутність подвійної витрати та "
        "додають транзакцію до мемпулу. Майнер обирає транзакції з мемпулу (як правило, "
        "з найвищою комісією), формує блок, будує дерево Меркла і виконує Proof-of-Work. "
        "Знайдений блок поширюється мережею, кожен вузол незалежно перевіряє його і "
        "додає до свого ланцюга; транзакції вважаються підтвердженими, а кожен "
        "наступний блок збільшує кількість підтверджень. Основні характеристики "
        "блокчейну: децентралізація, незмінність (immutability) історії, прозорість і "
        "можливість незалежної перевірки, псевдонімність учасників, криптографічний "
        "захист (хеш-функції, цифрові підписи), відмовостійкість і досягнення "
        "консенсусу без довіреної третьої сторони.")

    r.h2("3. Поясніть процес майнінгу в Bitcoin; що це за тип алгоритму консенсусу "
         "і як він працює.")
    r.p("Bitcoin використовує консенсус Proof-of-Work (доказ виконаної роботи), відомий "
        "як консенсус Накамото. Майнер формує блок-кандидат: першою додає "
        "coinbase-транзакцію, яка виплачує йому субсидію та комісії, далі — транзакції з "
        "мемпулу; обчислює Merkle root і заповнює заголовок. Потім він перебирає nonce "
        "(а після його вичерпання — extraNonce, timestamp і біти версії) та обчислює "
        "SHA-256(SHA-256(header)), доки результат не стане ≤ target. Імовірність успіху "
        "однієї спроби дуже мала, тому майнери об'єднуються в пули. Знайдений блок "
        "легко перевірити, після чого всі вузли переходять до побудови наступного. "
        "За наявності конкуруючих гілок дійсною вважається гілка з найбільшою сумарною "
        "роботою. Субсидія зменшується вдвічі кожні 210 000 блоків (халвінг), а нові "
        "монети з coinbase можна витратити лише через 100 блоків. Атака на мережу "
        "потребує контролю понад 50 % хешрейту, що робить її економічно невигідною.")

    r.h2("4. Опишіть структуру блоків у блокчейні Bitcoin. Що таке Merkle root?")
    r.p("Блок складається із заголовка розміром 80 байт, лічильника транзакцій "
        "(змінної довжини, VarInt) та списку транзакцій, перша з яких — coinbase. "
        "Заголовок містить шість полів: version (4 байти), hash попереднього блоку "
        "(32 байти), Merkle root (32 байти), timestamp (4 байти), bits — компактне "
        "представлення target (4 байти), nonce (4 байти). Хеш блоку обчислюється "
        "саме від заголовка.")
    r.p("Merkle root — корінь двійкового дерева хешів, листками якого є txid "
        "транзакцій блоку. Сусідні хеші попарно об'єднуються та хешуються SHA-256d "
        "до отримання одного значення. Будь-яка зміна, додавання чи перестановка "
        "транзакції змінює Merkle root, а отже і хеш блоку. Дерево Меркла дає змогу "
        "легким клієнтам (SPV) перевірити належність транзакції до блоку за "
        "log₂(n) хешами, не завантажуючи весь блок (для блоку №900 000 — 11 хешів "
        "замість 1 562 транзакцій).")

    r.h2("5. Що таке складність видобутку блоку (difficulty)? Що таке target? "
         "Як ці параметри визначаються в Bitcoin?")
    r.p("Target — 256-бітове порогове значення: блок дійсний, якщо його хеш ≤ target. "
        "Чим менший target, тим менше допустимих хешів і тим важче знайти блок. "
        "У заголовку target зберігається у компактному 4-байтному полі bits: "
        "target = мантиса · 256^(експонента − 3). Difficulty — відносна міра "
        "складності: D = target_max / target, де target_max = 0xFFFF · 256²⁶ — "
        "target генезис-блоку (D = 1). Середня кількість хешів для пошуку блоку "
        "дорівнює приблизно D · 2³².")
    r.p("Кожні 2016 блоків вузли перераховують target: "
        "target_new = target_old · T_actual / (2016 · 600 с), де T_actual — фактичний "
        "час видобутку останніх 2016 блоків. Якщо блоки знаходили швидше за 10 хвилин, "
        "target зменшується (складність зростає), і навпаки. Зміна за одне коригування "
        "обмежена коефіцієнтом 4 в обидва боки. Правило детерміноване, тому кожен "
        "вузол обчислює однаковий target без централізованого керування.")


def sources(r: Report):
    r.h1("Список використаних джерел")
    items = [
        "Nakamoto S. Bitcoin: A Peer-to-Peer Electronic Cash System. 2008. "
        "URL: https://bitcoin.org/bitcoin.pdf (дата звернення: 10.12.2026).",
        "Antonopoulos A. M., Harding D. A. Mastering Bitcoin: Programming the Open "
        "Blockchain. 3rd ed. Sebastopol : O'Reilly Media, 2023. 384 p.",
        "Bitcoin Developer Guide: Block Chain. URL: "
        "https://developer.bitcoin.org/devguide/block_chain.html (дата звернення: 10.12.2026).",
        "Bitcoin Wiki: Difficulty. URL: https://en.bitcoin.it/wiki/Difficulty "
        "(дата звернення: 10.12.2026).",
        "Bitcoin Wiki: Block hashing algorithm. URL: "
        "https://en.bitcoin.it/wiki/Block_hashing_algorithm (дата звернення: 10.12.2026).",
        "mempool.space REST API Documentation. URL: https://mempool.space/docs/api/rest "
        "(дата звернення: 10.12.2026).",
        "Btcscan: Bitcoin Explorer. URL: https://btcscan.org/ (дата звернення: 10.12.2026).",
        "BlockCypher API Documentation. URL: https://www.blockcypher.com/dev/bitcoin/ "
        "(дата звернення: 10.12.2026).",
        "Bitquery Explorer. URL: https://explorer.bitquery.io/ (дата звернення: 10.12.2026).",
        "ДСТУ 3008:2015. Інформація та документація. Звіти у сфері науки і техніки. "
        "Структура та правила оформлення. Київ : ДП «УкрНДНЦ», 2016. 31 с.",
    ]
    for i, t in enumerate(items, 1):
        r.p(f"{i}. {t}", indent=True)


def appendix(r: Report):
    r.h1("Додаток А")
    r.p("Програмний код (фрагменти)", align="center", indent=False, bold=True,
        space_after=6)
    r.p(f"Повний код, зібрані дані та графіки розміщено в репозиторії {REPO_URL}. "
        "Структура репозиторію:")
    r.code("""
src/btc_api.py             – клієнт API експлорерів із файловим кешем
src/block_structure.py     – завдання 3: розбір заголовка, PoW, Merkle root
src/difficulty_analysis.py – завдання 4: вибірка блоків, CSV, графіки
src/build_report.py        – генерація цього звіту (DOCX)
data/                      – отримані дані (JSON, CSV, кеш відповідей API)
figures/                   – графіки та знімки екрана
report/                    – звіт
""", size=10)
    r.p("Лістинг А.1 – Розбір заголовка, обчислення target і кореня дерева Меркла",
        align="left", indent=False, keep_next=True).paragraph_format.space_before = Pt(12)
    r.code('''
def sha256d(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()

def bits_to_target(bits: int) -> int:
    exponent = bits >> 24
    mantissa = bits & 0x00FFFFFF
    return mantissa * 256 ** (exponent - 3)

def parse_header(header: bytes) -> dict:
    version, = struct.unpack_from("<I", header, 0)
    prev_hash = header[4:36][::-1].hex()
    merkle_root = header[36:68][::-1].hex()
    timestamp, bits, nonce = struct.unpack_from("<III", header, 68)
    return {"version": version, "prev_block_hash": prev_hash,
            "merkle_root": merkle_root, "timestamp": timestamp,
            "bits": bits, "nonce": nonce}

def merkle_root(txids: list[str]) -> tuple[str, int]:
    level = [bytes.fromhex(t)[::-1] for t in txids]
    depth = 0
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [sha256d(level[i] + level[i + 1])
                 for i in range(0, len(level), 2)]
        depth += 1
    return level[0][::-1].hex(), depth

# Перевірка PoW
header = bytes.fromhex(api.block_header_hex(block_hash))
fields = parse_header(header)
block_id = sha256d(header)[::-1].hex()
target = bits_to_target(fields["bits"])
assert block_id == block_hash and int(block_id, 16) <= target
difficulty = MAX_TARGET / target      # MAX_TARGET = 0xFFFF * 256**26
''', size=9)
    r.p("Лістинг А.2 – Вибір випадкового блоку в заданому періоді",
        align="left", indent=False, keep_next=True).paragraph_format.space_before = Pt(12)
    r.code('''
rng = random.Random(2026)

def random_moment(rng, start, end) -> int:
    return rng.randint(ts(start), min(ts(end), ts(NOW)) - 1)

def sample_block(moment: int) -> dict:
    ref = api.block_at_timestamp(moment)   # /v1/mining/blocks/timestamp/{ts}
    blk = api.block(ref["hash"])           # /block/{hash}
    return {"height": blk["height"], "difficulty": blk["difficulty"],
            "bits": f"0x{blk['bits']:08x}", "nonce": blk["nonce"],
            "hashrate_ehs": blk["difficulty"] * 2**32 / 600 / 1e18, ...}
''', size=9)


def main():
    b, monthly, yearly = load()
    r = Report()
    title_page(r)
    section_goal(r)
    task1(r)
    task2(r)
    task3(r, b)
    task4(r, monthly, yearly)
    conclusions(r, b, monthly, yearly)
    answers(r)
    sources(r)
    appendix(r)
    r.save()
    print(f"Звіт збережено: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
