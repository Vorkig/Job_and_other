# pdf_to_json_and_analyze.py
import json
import fitz  # PyMuPDF
import ollama


# === НАСТРОЙКИ ===
PDF_PATH = r"I:\Python\VO.pdf"
JSON_PATH = r"I:\Python\vo_scheme_all.json"
MODEL = "llama3.1:8b"  # модель для анализа схем [web:387]

MAX_COMPONENTS_FOR_PROMPT = 200   # сколько объектов схемы давать в промпт за раз
REFINE_ROUNDS = 3                 # сколько циклов самоперепроверки сделать


def pt_to_mm(x: float) -> float:
    return x * 25.4 / 72.0


def extract_scheme_from_pdf(pdf_path: str) -> list[dict]:
    doc = fitz.open(pdf_path)
    pages_scheme: list[dict] = []

    for page_index, page in enumerate(doc):
        page_no = page_index + 1
        print(f"Обрабатываю страницу {page_no}")

        scheme = {"page": page_no, "lines": [], "texts": []}

        # Текстовые блоки [web:362][web:210]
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

        # Векторные линии [web:409][web:244][web:410]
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

        pages_scheme.append(scheme)

    return pages_scheme


def save_scheme_to_json(scheme: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scheme, f, ensure_ascii=False, indent=2)  # [web:337][web:338]
    print(f"Схема по всем страницам сохранена в JSON: {path}")


def build_components_list(pages_scheme: list[dict]) -> list[dict]:
    """Разворачивает pages_scheme в плоский список «объектов схемы»."""
    components = []
    for page in pages_scheme:
        page_no = page["page"]

        for t in page.get("texts", []):
            components.append({
                "page": page_no,
                "kind": "text",
                "value": t["value"],
                "x": t["x"],
                "y": t["y"],
            })

        for l in page.get("lines", []):
            components.append({
                "page": page_no,
                "kind": "line",
                "x1": l["x1"],
                "y1": l["y1"],
                "x2": l["x2"],
                "y2": l["y2"],
            })

    return components


def build_analysis_prompt(components: list[dict], max_components: int) -> str:
    total = len(components)
    subset = components[:max_components]

    subset_json = json.dumps(subset, ensure_ascii=False, indent=2)

    prompt = f"""
Ты опытный инженер-электрик и разработчик схем.

Ниже приведён фрагмент схемы в JSON-формате. Каждый объект описывает
либо текстовую надпись (обозначение, параметр), либо линию (проводник/контур).
Координаты в мм, поле "page" — номер страницы PDF.

Всего объектов в схеме: {total}
В промпте показаны первые {len(subset)} объектов:

{subset_json}

Задача: проанализировать эту часть схемы и предложить улучшения.

Сформируй ОТВЕТ по пунктам:
1) Потенциальные ошибки или подозрительные места (по логике схемы, текстам, структуре).
2) Предложения по улучшению: номиналы, структура, читаемость, удобство обслуживания.
3) Идеи по добавлению элементов (защита, фильтрация, индикация и т.п.).

Пиши чётко по пунктам.
"""
    return prompt.strip()


def ask_model(prompt: str, model: str = MODEL) -> str:
    resp = ollama.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )  # [web:312][web:414]
    return resp["message"]["content"].strip()


def refine_answer(original_prompt: str, draft_answer: str, rounds: int, model: str = MODEL) -> str:
    """
    Реализует self-refine:
    - draft_answer — черновой ответ;
    - затем rounds раз: критика -> улучшенный ответ. [web:417][web:418][web:419]
    """
    current_answer = draft_answer

    for r in range(1, rounds + 1):
        print(f"\n=== Раунд самопроверки {r}/{rounds} ===")

        # Шаг 1: модель критикует свой предыдущий ответ
        critique_prompt = f"""
Ты тот же инженер-электрик.

Тебе дан исходный запрос по схеме и ТВОЙ предыдущий ответ.

Исходный запрос:
\"\"\"{original_prompt}\"\"\"

Твой предыдущий ответ:
\"\"\"{current_answer}\"\"\"

1) Кратко перечисли недостатки этого ответа (что неполно, неучтено, можно уточнить).
2) Очень конкретно предложи, что добавить или скорректировать.

Пиши только критику и предложения, без нового полного ответа.
"""
        critique = ask_model(critique_prompt, model=model)

        # Шаг 2: модель выдаёт улучшенную версию ответа с учётом критики
        refine_prompt = f"""
Ты тот же инженер-электрик.

Исходный запрос:
\"\"\"{original_prompt}\"\"\"

Твой предыдущий ответ:
\"\"\"{current_answer}\"\"\"

Твоя критика и предложения по улучшению:
\"\"\"{critique}\"\"\"

Теперь СФОРМИРУЙ НОВЫЙ, улучшенный вариант ответа на исходный запрос.
Сохрани структуру по пунктам (1, 2, 3), учти все разумные замечания из критики
и добавь больше технических деталей, где это полезно.
"""
        refined = ask_model(refine_prompt, model=model)
        current_answer = refined

    return current_answer


def main():
    print(f"Читаю PDF: {PDF_PATH}")

    # 1. PDF -> структура по страницам
    pages_scheme = extract_scheme_from_pdf(PDF_PATH)
    print(f"Извлечено страниц: {len(pages_scheme)}")

    # 2. Сохраняем JSON
    save_scheme_to_json(pages_scheme, JSON_PATH)

    # 3. Готовим список объектов и базовый промпт
    components = build_components_list(pages_scheme)
    print(f"Всего объектов (текст + линии): {len(components)}")

    base_prompt = build_analysis_prompt(components, MAX_COMPONENTS_FOR_PROMPT)

    # 4. Черновой ответ
    print("Получаю черновой ответ модели...")
    draft = ask_model(base_prompt, model=MODEL)
    print("\n=== Черновой ответ ===")
    print(draft)

    # 5. Самоперепроверка и улучшение
    print("\nЗапускаю циклы самопроверки и уточнения...")
    final_answer = refine_answer(base_prompt, draft, rounds=REFINE_ROUNDS, model=MODEL)

    print("\n=== Итоговый улучшенный ответ ===")
    print(final_answer)


if __name__ == "__main__":
    main()
