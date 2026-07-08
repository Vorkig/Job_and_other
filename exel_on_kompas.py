import pythoncom
from win32com.client import Dispatch, gencache
import xlrd  # для xls


EXCEL_PATH = r"I:\Python\SP.xls"
SHEET_INDEX = 0  # первый лист в книге


def get_api7():
    api7 = gencache.EnsureModule(
        "{69AC2981-37C0-4379-84FD-5DD2F3C0A520}", 0, 1, 0
    )
    app7 = api7.IApplication(
        Dispatch("Kompas.Application.7")._oleobj_.QueryInterface(
            api7.IApplication.CLSID, pythoncom.IID_IDispatch
        )
    )
    app7.Visible = True
    return app7, api7


def get_drawing_table(app7, api7):
    # Активный документ как чертёж
    kompas_doc = app7.ActiveDocument
    if kompas_doc is None:
        raise RuntimeError("Нет активного документа. Открой чертёж с таблицей и сделай его активным.")

    drawing_doc = api7.IDrawingDocument(
        kompas_doc._oleobj_.QueryInterface(
            api7.IDrawingDocument.CLSID, pythoncom.IID_IDispatch
        )
    )

    # Листы чертежа через LayoutSheets
    layouts = drawing_doc.LayoutSheets
    count = layouts.Count
    if count == 0:
        raise RuntimeError("В чертеже нет листов (LayoutSheets.Count = 0).")

    # Берём первый лист
    layout = layouts.Item(0)

    # Смотрим, какие свойства есть у layout (таблицы, объекты)
    # print("dir(layout):", dir(layout))  # можно раскомментировать для отладки

    # Таблицы на листе: у layout обычно есть свойство Tables
    tables = layout.Tables
    if tables is None or tables.Count == 0:
        raise RuntimeError("На листе нет таблиц. Вставь таблицу (спецификацию) на чертёж.")

    table = tables.Item(0)
    return drawing_doc, table


def fill_table_from_excel():
    pythoncom.CoInitialize()

    app7, api7 = get_api7()
    drawing_doc, table = get_drawing_table(app7, api7)

    wb = xlrd.open_workbook(EXCEL_PATH)
    ws = wb.sheet_by_index(SHEET_INDEX)

    # считаем, что строка 0 в таблице КОМПАС — шапка
    row_k = 1

    for row_xls in range(1, ws.nrows):
        pos = str(ws.cell_value(row_xls, 0)).strip()
        design = str(ws.cell_value(row_xls, 1)).strip()
        name = str(ws.cell_value(row_xls, 2)).strip()
        qty = ws.cell_value(row_xls, 3)

        if not pos and not design and not name:
            continue
        if qty in ("", None):
            qty = 1

        # добавляем строку при необходимости
        if row_k >= table.RowsCount:
            table.AddRow(row_k)

        # Ячейки строки (индексы столбцов 0..3)
        cell_pos = table.Cell(row_k, 0)
        cell_des = table.Cell(row_k, 1)
        cell_name = table.Cell(row_k, 2)
        cell_qty = table.Cell(row_k, 3)

        cell_pos.Text = pos
        cell_des.Text = design
        cell_name.Text = name
        cell_qty.Text = str(qty)

        row_k += 1

    drawing_doc.Rebuild()
    pythoncom.CoUninitialize()


if __name__ == "__main__":
    fill_table_from_excel()
