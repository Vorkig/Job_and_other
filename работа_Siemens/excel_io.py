import pandas as pd

from config import EXCEL_FILE, EXCEL_SHEET


def append_row_to_excel(row: dict):
    """
    Добавляет одну строку в Excel-файл.
    row – словарь, ключи = имена столбцов.
    """
    df_new = pd.DataFrame([row])

    try:
        with pd.ExcelWriter(EXCEL_FILE, mode="a", if_sheet_exists="overlay") as writer:
            df_new.to_excel(writer, sheet_name=EXCEL_SHEET, index=False, header=False)
    except FileNotFoundError:
        with pd.ExcelWriter(EXCEL_FILE, mode="w") as writer:
            df_new.to_excel(writer, sheet_name=EXCEL_SHEET, index=False)
