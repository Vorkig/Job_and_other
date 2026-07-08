import pythoncom
import win32com.client

STYLE_LINE = 1
TEXT_HEIGHT = 3.0


def draw_scheme_in_active_doc_api5(scheme: dict):
    """
    Рисует схему в УЖЕ ОТКРЫТОМ активном 2D-чертежe КОМПАС-3D
    через KompasObject (API5), без API7 и типовых библиотек.
    """
    pythoncom.CoInitialize()

    # KompasObject (API5)
    kompas5 = win32com.client.Dispatch("KOMPAS.Application.5")
    kompas5.Visible = True

    # Активный 2D-документ API5
    doc2d = kompas5.ActiveDocument2D
    if doc2d is None:
        raise RuntimeError(
            "kompas5.ActiveDocument2D == None.\n"
            "Создай или открой 2D-чертёж в КОМПАС, сделай его активным и запусти скрипт ещё раз."
        )

    # Рисуем элементы
    for el in scheme.get("elements", []):
        etype = el.get("type")

        if etype == "line":
            x1 = float(el["x1"])
            y1 = float(el["y1"])
            x2 = float(el["x2"])
            y2 = float(el["y2"])
            doc2d.ksLineSeg(x1, y1, x2, y2, STYLE_LINE)

        elif etype == "text":
            x = float(el["x"])
            y = float(el["y"])
            value = str(el["value"])
            doc2d.ksText(x, y, TEXT_HEIGHT, 0.0, 0, 0, value)

    print("Схема нарисована в активном 2D-чертежe КОМПАС (API5).")


def main():
    # Тестовый JSON
    scheme = {
        "elements": [
            {"type": "line", "x1": 0, "y1": 0, "x2": 100, "y2": 0},
            {"type": "line", "x1": 0, "y1": 0, "x2": 0, "y2": 50},
            {"type": "line", "x1": 100, "y1": 0, "x2": 100, "y2": 50},
            {"type": "line", "x1": 0, "y1": 50, "x2": 100, "y2": 50},
            {"type": "text", "x": 10, "y": 10, "value": "TEST A1"}
        ]
    }

    print(f"Элементов в схеме: {len(scheme.get('elements', []))}")
    print("Рисую в активном чертеже КОМПАС-3D через API5...")
    draw_scheme_in_active_doc_api5(scheme)
    print("Готово.")


if __name__ == "__main__":
    main()
