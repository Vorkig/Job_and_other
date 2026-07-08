import base64
import json
import pythoncom
import win32com.client
import fitz  # PyMuPDF
import ollama


# === НАСТРОЙКИ ПОЛЬЗОВАТЕЛЯ ===
PDF_PATH = r"I:\Python\VO.pdf"          # путь к PDF со схемой
JSON_PATH = r"I:\Python\scheme.json"    # куда сохранять общий JSON-схемы
RAW_PATH = r"I:\Python\raw_ollama.txt"  # куда сохранять последний сырой ответ

# LLaVA модель в Ollama
MODEL_VISION = "llava:7b"                  # при желании можно "llava:7b" или "llava-llama3" [web:373][web:374][web:378]

STYLE_LINE = 1                          # стиль линии в КОМПАС
TEXT_HEIGHT = 3.0                       # высота текста в мм
ZOOM = 1.0                              # масштаб рендера PDF

# Сетка тайлов А1
TILES_X = 40    # по X
TILES_Y = 40    # по Y


def pt_to_mm(x: float) -> float:
    """Перевод PDF-поинтов (1/72 inch) в мм."""
    return x * 25.4 / 72.0


def save_scheme_to_json(scheme: dict, path: str) -> None:
    """Сохраняет схему в JSON-файл."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scheme, f, ensure_ascii=False, indent=2)
    print(f"Схема сохранена в JSON: {path}")


def get_tiles(pdf_path: str, nx: int, ny: int, zoom: float = 1.0):
    """
    Режет первую страницу PDF на nx по X и ny по Y частей.
    Возвращает список тайлов:
    {
      "i": индекс по X,
      "j": индекс по Y,
      "clip": (x0, y0, x1, y1) в поинтах,
      "image_b64": base64 PNG
    }
    """
    doc = fitz.open(pdf_path)
    if doc.page_count == 0:
        raise RuntimeError("PDF не содержит страниц")

    page = doc[0]
    rect = page.rect  # полный прямоугольник страницы [web:210][web:215]

    tile_w = rect.width / nx
    tile_h = rect.height / ny

    tiles = []

    for j in range(ny):        # по вертикали (Y)
        for i in range(nx):    # по горизонтали (X)
            x0 = rect.x0 + i * tile_w
            y0 = rect.y0 + j * tile_h
            x1 = x0 + tile_w
            y1 = y0 + tile_h

            clip = fitz.Rect(x0, y0, x1, y1)

            if zoom != 1.0:
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat, clip=clip)
            else:
                pix = page.get_pixmap(clip=clip)  # [web:244][web:311][web:369][web:370]

            img_bytes = pix.tobytes("png")
            img_b64 = base64.b64encode(img_bytes).decode("utf-8")

            tiles.append({
                "i": i,
                "j": j,
                "clip": (x0, y0, x1, y1),
                "image_b64": img_b64,
            })

    return tiles, rect


def call_llava_on_tile(img_b64: str) -> str:
    """Вызов LLaVA на одном тайле, возвращает сырой текстовый ответ."""
    prompt = """
Ты — инженерный ИИ. По фрагменту электрической схемы
нужно выдать УПРОЩЁННУЮ геометрию в строго заданном JSON.

Формат ОЧЕНЬ СТРОГО:
{
  "elements": [
    {"type": "line", "x1": 0, "y1": 0, "x2": 100, "y2": 0},
    {"type": "text", "x": 10, "y": 5, "value": "R1"}
  ]
}

Только:
- "line"  — отрезки проводников / контуров;
- "text"  — подписи (обозначения элементов).

Требования:
- координаты в МИЛЛИМЕТРАХ в пределах текущего фрагмента;
- оси: X вправо, Y вверх;
- НИКАКИХ пояснений до или после JSON;
- НИКАКИХ дополнительных JSON;
- ответ должен содержать только одну структуру JSON указанного формата.
""".strip()

    response = ollama.chat(
        model=MODEL_VISION,
        messages=[{
            "role": "user",
            "content": prompt,
            "images": [img_b64],
        }],
    )  # multimodal вызов для LLaVA [web:381][web:375][web:382]

    raw = response["message"]["content"].strip()
    return raw


def parse_json_from_raw(raw: str) -> dict | None:
    """Пытается вытащить один JSON-объект из текстового ответа модели."""
    # Если ответ завернут в ```...```, вырезаем первый блок
    if "```" in raw:
        first = raw.find("```")
        second = raw.find("```", first + 3)
        if second != -1:
            raw = raw[first + 3:second].strip()
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()

    start = raw.find("{")
    if start == -1:
        return None

    scheme = None
    for i, ch in enumerate(raw[start:], start=start):
        if ch == "}":
            candidate = raw[start:i + 1]
            try:
                scheme = json.loads(candidate)
                break
            except json.JSONDecodeError:
                continue

    return scheme


def build_full_scheme_from_tiles(pdf_path: str, nx: int, ny: int) -> dict:
    """
    Режет PDF на тайлы, гонит каждый через LLaVA и собирает единый scheme:
    координаты переводятся из локальных мм тайла в глобальные мм А1.
    """
    tiles, page_rect = get_tiles(pdf_path, nx, ny, zoom=ZOOM)

    full_scheme = {"elements": []}

    print(f"Всего тайлов: {len(tiles)}")

    for idx, tile in enumerate(tiles, start=1):
        i = tile["i"]
        j = tile["j"]
        x0_pt, y0_pt, x1_pt, y1_pt = tile["clip"]
        img_b64 = tile["image_b64"]

        print(f"Тайл {idx}/{len(tiles)} (i={i}, j={j})")

        # Вызов модели
        raw = call_llava_on_tile(img_b64)

        # Сохраняем последний сырой ответ (для отладки)
        with open(RAW_PATH, "w", encoding="utf-8") as f:
            f.write(raw)

        tile_scheme = parse_json_from_raw(raw)
        if tile_scheme is None or "elements" not in tile_scheme:
            print("  Не удалось распарсить JSON для этого тайла, пропускаем.")
            continue

        # Смещение тайла в ММ (координаты тайла в PDF-поинтах -> мм)
        # Предполагается, что модель выдала координаты в мм локально для этого фрагмента.
        x0_mm = pt_to_mm(x0_pt)
        y0_mm = pt_to_mm(y0_pt)

        for el in tile_scheme.get("elements", []):
            etype = el.get("type")

            if etype == "line":
                x1_local = float(el.get("x1", 0.0))
                y1_local = float(el.get("y1", 0.0))
                x2_local = float(el.get("x2", x1_local))
                y2_local = float(el.get("y2", y1_local))

                el_global = {
                    "type": "line",
                    "x1": x0_mm + x1_local,
                    "y1": y0_mm + y1_local,
                    "x2": x0_mm + x2_local,
                    "y2": y0_mm + y2_local,
                }
                full_scheme["elements"].append(el_global)

            elif etype == "text":
                x_local = float(el.get("x", 0.0))
                y_local = float(el.get("y", 0.0))
                value = str(el.get("value", ""))

                el_global = {
                    "type": "text",
                    "x": x0_mm + x_local,
                    "y": y0_mm + y_local,
                    "value": value,
                }
                full_scheme["elements"].append(el_global)

    return full_scheme


def draw_scheme_in_active_doc_api5(scheme: dict):
    """
    Рисует схему в УЖЕ ОТКРЫТОМ активном 2D-чертежe КОМПАС-3D через KompasObject (API5).
    Чертёж создаёшь руками в КОМПАС.
    """
    if not scheme.get("elements"):
        print("Список elements пуст — рисовать нечего.")
        return

    pythoncom.CoInitialize()

    kompas5 = win32com.client.Dispatch("KOMPAS.Application.5")
    kompas5.Visible = True

    doc2d = kompas5.ActiveDocument2D
    if doc2d is None:
        raise RuntimeError(
            "kompas5.ActiveDocument2D == None.\n"
            "Создай или открой 2D-чертёж в КОМПАС, сделай его активным и запусти скрипт ещё раз."
        )  #[11][12]

    for el in scheme.get("elements", []):
        print("Рисую элемент:", el)

        etype = el.get("type")

        if etype == "line":
            x1 = float(el.get("x1", 0.0))
            y1 = float(el.get("y1", 0.0))
            x2 = float(el.get("x2", x1))
            y2 = float(el.get("y2", y1))
            doc2d.ksLineSeg(x1, y1, x2, y2, STYLE_LINE)  #[12]

        elif etype == "text":
            x = float(el.get("x", 0.0))
            y = float(el.get("y", 0.0))
            value = str(el.get("value", ""))
            doc2d.ksText(x, y, TEXT_HEIGHT, 0.0, 0, 0, value)

    print("Схема нарисована в активном 2D-чертежe КОМПАС.")


def main():
    print(f"Читаю PDF: {PDF_PATH}")

    # Шаг 1: режем А1 на сетку и собираем общий scheme
    scheme = build_full_scheme_from_tiles(PDF_PATH, TILES_X, TILES_Y)

    print(f"Всего элементов после объединения тайлов: {len(scheme.get('elements', []))}")

    # Шаг 2: сохраняем общий JSON
    save_scheme_to_json(scheme, JSON_PATH)

    # Шаг 3: рисуем в активном чертеже КОМПАС
    print("Рисую в активном чертеже КОМПАС-3D...")
    draw_scheme_in_active_doc_api5(scheme)
    print("Готово.")


if __name__ == "__main__":
    main()
