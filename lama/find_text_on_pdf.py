import os
from pathlib import Path

from pdf2image import convert_from_path
import pytesseract


# === НАСТРОЙКИ ПОЛЬЗОВАТЕЛЯ ===
PDF_PATH = r"I:\Python\doc.pdf"          # путь к твоему PDF
POPPLER_PATH = r"C:\poppler\bin"         # путь к poppler (для Windows); для Linux/Mac можно оставить None
SEARCH_TEXT = "регулиров"             # текст, который ищем (подстрока)
DPI = 300                                # DPI при конвертации страниц; 300 обычно достаточно для OCR


def pdf_to_images(pdf_path, poppler_path=None, dpi=300):
    """
    Конвертирует PDF в список PIL-изображений по страницам.
    Для Windows почти всегда нужен poppler и poppler_path. [web:431]
    """
    if poppler_path:
        images = convert_from_path(pdf_path, dpi=dpi, poppler_path=poppler_path)
    else:
        images = convert_from_path(pdf_path, dpi=dpi)
    return images


def ocr_page(image) -> str:
    """
    Выполняет OCR на одной странице (PIL Image) и возвращает распознанный текст.
    lang=\"rus+eng\" — для русско-английских документов, при условии, что языковые модели установлены. [web:430][web:431]
    """
    text = pytesseract.image_to_string(image, lang="rus+eng")
    return text


def search_text_in_pdf(pdf_path, search_text, poppler_path=None, dpi=300):
    """
    Ищет search_text в сканированном PDF.
    Логика:
      - конвертация PDF в изображения по страницам,
      - OCR каждой страницы,
      - разбиение текста на строки,
      - поиск подстроки в каждой строке (без учёта регистра).

    Возвращает список кортежей (page_no, line_no, line_text) для всех совпадений.
    """
    images = pdf_to_images(pdf_path, poppler_path=poppler_path, dpi=dpi)
    print(f"Всего страниц: {len(images)}")

    search_lower = search_text.lower()
    results = []

    for page_index, img in enumerate(images):
        page_no = page_index + 1
        print(f"\nOCR страницы {page_no}...")

        text = ocr_page(img)
        lines = text.splitlines()

        for line_no, line in enumerate(lines, start=1):
            if search_lower in line.lower():
                results.append((page_no, line_no, line))

    if not results:
        print(f"\nТекст '{search_text}' не найден ни на одной странице.")
    else:
        print(f"\nНайдено вхождений: {len(results)}")
        for page_no, line_no, line in results:
            print(f"Строчка с '{search_text}': страница {page_no}, строка {line_no}")
            print(f"  Полный текст строки: {line}")

    return results


def main():
    print(f"Файл: {PDF_PATH}")
    search_text_in_pdf(PDF_PATH, SEARCH_TEXT, poppler_path=POPPLER_PATH, dpi=DPI)


if __name__ == "__main__":
    main()
