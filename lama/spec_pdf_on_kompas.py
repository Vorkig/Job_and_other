from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional
import re

from pdf2image import convert_from_path
import pytesseract
from PIL import Image


PDF_PATH = r"I:\Python\doc_spec.pdf"
POPPLER_PATH = r"C:\poppler\poppler-25.12.0\Library\bin"
OCR_LANG = "rus+eng"
PDF_DPI = 600


@dataclass
class SpecItem:
    pos: str
    design: str
    name: str


def setup_tesseract():
    pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def pdf_to_images(pdf_path: str, poppler_path: str, dpi: int = 300):
    return convert_from_path(pdf_path, dpi=dpi, poppler_path=poppler_path)


def ocr_page(img: Image.Image, lang: str = "rus+eng") -> str:
    # базовый вызов OCR
    return pytesseract.image_to_string(img, lang=lang)


def is_pos_line(line: str) -> bool:
    """
    Строка позиции: число 1–3 знака и почти ничего больше.
    Примеры: '5', '12', '43'
    """
    s = line.strip()
    return bool(re.fullmatch(r"\d{1,3}", s))


def extract_design(line: str) -> Optional[str]:
    """
    Обозначение: что-то типа 12651-019, 665.019, 07020102000 и т.п.
    Берём первую последовательность цифр с точками/дефисами.
    """
    m = re.search(r"\d{2,}[0-9\.\-]{2,}", line)
    return m.group(0) if m else None


def extract_rus_name(line: str) -> Optional[str]:
    """
    Наименование: первая более-менее нормальная русская фраза.
    Требуем несколько русских букв подряд.
    """
    m = re.search(r"[А-Яа-яЁё]{3,}.*", line)
    return m.group(0).strip() if m else None


def is_footer_line(line: str) -> bool:
    """
    Фильтр подвала: КОНТРОЛЬНЫЙ, подписи, дата, № и т.п.,
    чтобы не пытаться это парсить как позиции.
    """
    s = line.upper()
    bad_words = [
        "КОНТРОЛЬНЫЙ",
        "ДАТА",
        "ПОДПИС",
        "№",
        "NODN",
        "EM 07020102000",
    ]
    return any(w in s for w in bad_words)


def parse_spec_text(text: str) -> List[SpecItem]:
    """
    Разбор “рваного” OCR:
    - позиция идёт отдельной строкой с числом;
    - дальше по нескольким строкам ищем обозначение и русское наименование;
    - ГОСТы/подписи/подвал игнорируем.
    """
    raw_lines = text.splitlines()
    lines = [l.strip("| ").rstrip() for l in raw_lines]

    items: List[SpecItem] = []

    buf_pos: Optional[str] = None
    buf_design: Optional[str] = None
    buf_name: Optional[str] = None

    for line in lines:
        if not line.strip():
            # пустая строка — закрываем блок, если что-то накопилось
            if buf_pos and (buf_design or buf_name):
                items.append(
                    SpecItem(
                        pos=buf_pos,
                        design=buf_design or "",
                        name=buf_name or "",
                    )
                )
            buf_pos = buf_design = buf_name = None
            continue

        # подвал/служебные строки выкидываем сразу
        if is_footer_line(line):
            continue

        # новая позиция
        if is_pos_line(line):
            if buf_pos and (buf_design or buf_name):
                items.append(
                    SpecItem(
                        pos=buf_pos,
                        design=buf_design or "",
                        name=buf_name or "",
                    )
                )
            buf_pos = line.strip()
            buf_design = None
            buf_name = None
            continue

        # если позиция уже есть — пытаемся добрать обозначение и имя
        if buf_pos:
            if not buf_design:
                d = extract_design(line)
                if d:
                    buf_design = d

            if not buf_name:
                n = extract_rus_name(line)
                if n:
                    buf_name = n

        # строки вне блока позиции игнорируем

    # хвост без завершающей пустой строки
    if buf_pos and (buf_design or buf_name):
        items.append(
            SpecItem(
                pos=buf_pos,
                design=buf_design or "",
                name=buf_name or "",
            )
        )

    return items


def main():
    setup_tesseract()

    images = pdf_to_images(PDF_PATH, POPPLER_PATH, dpi=PDF_DPI)
    img = images[0]

    # если у тебя есть обрезка области таблицы — вставь сюда:
    # img = crop_table_area(img)

    text = ocr_page(img, lang=OCR_LANG)
    Path("debug_ocr.txt").write_text(text, encoding="utf-8")

    items = parse_spec_text(text)
    for it in items:
        print(f"{it.pos}\t{it.design}\t{it.name}")


if __name__ == "__main__":
    main()

