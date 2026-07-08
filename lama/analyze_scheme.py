# analyze_scheme.py
import json
import ollama

JSON_PATH = r"I:\Python\vo_scheme_all.json"
MODEL = "llama3.1:8b"  # основная модель для анализа схем


def load_components(path: str):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Ожидается массив объектов в корне JSON")
    return data


def build_prompt(components: list, max_components: int = 100) -> str:
    """
    Готовит текст для модели: укороченный JSON + вопросы.
    max_components — чтобы не заливать сразу тысячи объектов.
    """
    # при необходимости обрезаем до N компонентов для теста
    subset = components[:max_components]

    # можно немного отфильтровать поля, чтобы промпт был компактнее
    simple = []
    for c in subset:
        simple.append({
            "id": c.get("id"),
            "type": c.get("type"),
            "value": c.get("value"),
            "label": c.get("label"),
            "x": c.get("x"),
            "y": c.get("y"),
            "width": c.get("width"),
            "height": c.get("height"),
        })

    simple_json = json.dumps(simple, ensure_ascii=False, indent=2)

    prompt = f"""
Ты опытный инженер-электрик и разработчик схем.

Ниже приведён фрагмент схемы в JSON-формате: каждый объект — это компонент,
с его типом, значением, положением на листе и размерами.

JSON компонентов (массив объектов):
{simple_json}

Проанализируй этот фрагмент схемы и ответь по пунктам:
1) Видны ли потенциальные ошибки или подозрительные места (по типам и значениям компонентов)?
2) Что можно улучшить в этой части схемы с точки зрения:
   - выбора номиналов;
   - структуры (логика, избыточность/недостаточность);
   - удобства чтения и обслуживания?
3) Какие дополнительные элементы ты бы предложил добавить (защита, фильтрация, индикация и т.п.)?

Отвечай кратко, по пунктам, с техническими аргументами.
"""
    return prompt.strip()


def analyze_scheme():
    components = load_components(JSON_PATH)
    print(f"Загружено компонентов: {len(components)}")

    prompt = build_prompt(components, max_components=150)

    resp = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    print("Ответ модели:")
    print(resp["message"]["content"])


if __name__ == "__main__":
    analyze_scheme()
