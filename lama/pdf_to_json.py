import fitz
import json

pdf_path = r"I:\Python\VO.pdf"
doc = fitz.open(pdf_path)

all_text = []
all_pages_scheme = []

def pt_to_mm(x): return x * 25.4 / 72.0

for page_index, page in enumerate(doc):
    # Текст
    page_text = page.get_text()
    all_text.append(f"=== Страница {page_index+1} ===\n{page_text}")

    scheme = {"page": page_index + 1, "lines": [], "texts": []}

    # Текстовые блоки
    for block in page.get_text("blocks"):
        x0, y0, x1, y1, text, *_ = block
        text = text.strip()
        if not text:
            continue
        scheme["texts"].append({
            "x": pt_to_mm(x0),
            "y": pt_to_mm(y0),
            "x1": pt_to_mm(x1),
            "y1": pt_to_mm(y1),
            "value": text,
        })

    # Линии и графика
    drawings = page.get_drawings()
    for d in drawings:
        for item in d["items"]:
            if item[0] == "l":  # линия
                p1, p2 = item[1], item[2]
                scheme["lines"].append({
                    "x1": pt_to_mm(p1.x),
                    "y1": pt_to_mm(p1.y),
                    "x2": pt_to_mm(p2.x),
                    "y2": pt_to_mm(p2.y),
                })

    all_pages_scheme.append(scheme)

# сохраним текст всего файла
with open(r"I:\Python\vo_text_all.txt", "w", encoding="utf-8") as f:
    f.write("\n\n".join(all_text))

# и общий JSON по всем страницам
with open(r"I:\Python\vo_scheme_all.json", "w", encoding="utf-8") as f:
    json.dump(all_pages_scheme, f, ensure_ascii=False, indent=2)
