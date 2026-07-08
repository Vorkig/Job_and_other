import time
from typing import List, Tuple

import snap7
from snap7.util import get_real, set_real

import pandas as pd
from mpmath import mp
from scipy.optimize import minimize


# ===================== КОНФИГ =====================

# --- PLC ---
PLC_IP = "192.168.0.10"
RACK = 0
SLOT = 1

DB_NUM = 1
DB_SIZE = 128  # подстрой под фактический размер DB

# Смещения (byte offset) переменных (REAL=4 байта)
OFF_Wk = 0
OFF_Mk = 4
OFF_Q  = 8
OFF_Tk = 12
OFF_To = 16
OFF_Tr = 20
OFF_Ps = 24
OFF_Pr = 28
OFF_Pv = 32

OFF_Opt_Pr = 40
OFF_Opt_Ps = 44
OFF_Opt_Qg = 48

# --- модель ---
base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
poly_degree = 3  # фиксируем 3-ю степень

# стартовые коэффициенты (замени на свои)
initial_coeffs_list = [
    1.234567,  # a0

    # Wk^1..3
    0.1, 0.01, 0.001,
    # Mk^1..3
    0.2, 0.02, 0.002,
    # Q^1..3
    0.3, 0.03, 0.003,
    # Tk^1..3
    0.4, 0.04, 0.004,
    # To^1..3
    0.5, 0.05, 0.005,
    # Tr^1..3
    0.6, 0.06, 0.006,
    # Ps^1..3
    0.7, 0.07, 0.007,
    # Pr^1..3
    0.8, 0.08, 0.008,
    # Pv^1..3
    0.9, 0.09, 0.009,
]

# --- лог и обучение ---
EXCEL_FILE = "data.xlsx"
EXCEL_SHEET = "Data"

CYCLE_TIME_S = 5.0       # период цикла обмена, сек
RETRAIN_EVERY = 720      # раз в сколько циклов переобучать (0 = не переобучать)
DIGIT_OPT = 6            # точность при оптимизации


# ===================== ГЛОБАЛЬНЫЕ КОЭФФИЦИЕНТЫ =====================

coeffs_list: List[float] = initial_coeffs_list[:]
coeffs_mp = mp.matrix([[mp.mpf(str(c))] for c in coeffs_list])


# ===================== PLC ФУНКЦИИ =====================

def connect_plc() -> snap7.client.Client:
    plc = snap7.client.Client()
    plc.connect(PLC_IP, RACK, SLOT)
    if not plc.get_connected():
        raise RuntimeError("Не удалось подключиться к PLC")
    return plc


def read_db(plc: snap7.client.Client) -> bytearray:
    return plc.db_read(DB_NUM, 0, DB_SIZE)


def write_db(plc: snap7.client.Client, buf: bytearray):
    plc.db_write(DB_NUM, 0, buf)


def get_real_from_buf(buf: bytearray, offset: int) -> float:
    return get_real(buf, offset)


def set_real_in_buf(buf: bytearray, offset: int, value: float):
    set_real(buf, offset, value)


def read_process_values(plc: snap7.client.Client) -> dict:
    buf = read_db(plc)
    return {
        'buf': buf,
        'Wk': get_real_from_buf(buf, OFF_Wk),
        'Mk': get_real_from_buf(buf, OFF_Mk),
        'Q':  get_real_from_buf(buf, OFF_Q),
        'Tk': get_real_from_buf(buf, OFF_Tk),
        'To': get_real_from_buf(buf, OFF_To),
        'Tr': get_real_from_buf(buf, OFF_Tr),
        'Ps': get_real_from_buf(buf, OFF_Ps),
        'Pr': get_real_from_buf(buf, OFF_Pr),
        'Pv': get_real_from_buf(buf, OFF_Pv),
    }


def write_optimal_values(plc: snap7.client.Client,
                         buf: bytearray,
                         opt_Pr: float,
                         opt_Ps: float,
                         opt_Qg: float):
    set_real_in_buf(buf, OFF_Opt_Pr, float(opt_Pr))
    set_real_in_buf(buf, OFF_Opt_Ps, float(opt_Ps))
    set_real_in_buf(buf, OFF_Opt_Qg, float(opt_Qg))
    write_db(plc, buf)


# ===================== EXCEL ФУНКЦИИ =====================

def append_row_to_excel(row: dict):
    df_new = pd.DataFrame([row])
    try:
        with pd.ExcelWriter(EXCEL_FILE, mode="a", if_sheet_exists="overlay") as writer:
            df_new.to_excel(writer, sheet_name=EXCEL_SHEET, index=False, header=False)
    except FileNotFoundError:
        with pd.ExcelWriter(EXCEL_FILE, mode="w") as writer:
            df_new.to_excel(writer, sheet_name=EXCEL_SHEET, index=False)


# ===================== МОДЕЛЬ И ОПТИМИЗАЦИЯ =====================

def objective_qg(params: List[float]) -> float:
    """
    Аналог твоего objective(params) для 3-й степени.
    Wk и Tk фиксируем на 240 и 140.
    """
    global coeffs_mp

    p_dict = dict(zip(base_vars, params))
    p_dict['Wk'] = 240.0
    p_dict['Tk'] = 140.0

    res_mp = coeffs_mp[0]
    idx_mp = 1

    for var in base_vars:
        val_mp = mp.mpf(str(p_dict[var]))
        for _p in range(1, poly_degree + 1):
            res_mp += coeffs_mp[idx_mp] * (val_mp ** _p)
            idx_mp += 1

    return float(res_mp)


def compute_optimal_params(current_values: dict,
                           digit_opt: int = 6) -> Tuple[float, float, float]:
    """
    Поиск минимума Qg с ограничениями Pr > Ps, Qg > 0.
    Возвращает (opt_Pr, opt_Ps, min_qg).
    """
    global base_vars

    mp.dps = digit_opt + 10

    bounds_dict = {
        'Wk': (240.0, 240.0),
        'Mk': (5.0, 7.0),
        'Q':  (10000.0, 40000.0),
        'Tk': (140.0, 140.0),
        'To': (70.0, 140.0),
        'Tr': (300.0, 560.0),
        'Ps': (4500.0, 6400.0),
        'Pr': (5500.0, 6800.0),
        'Pv': (7800.0, 10600.0),
    }

    def constraint_pr_ps(params):
        p = dict(zip(base_vars, params))
        return p['Pr'] - p['Ps']

    def constraint_qg_positive(params):
        return objective_qg(params) - 1e-6

    cons = [
        {'type': 'ineq', 'fun': constraint_pr_ps},
        {'type': 'ineq', 'fun': constraint_qg_positive},
    ]

    x0 = []
    for v in base_vars:
        low, high = bounds_dict[v]
        if v in current_values:
            start_val = max(min(current_values[v], high), low)
        else:
            start_val = (low + high) / 2

        if v == 'Pr':
            start_val = 6800.0
        elif v == 'Ps':
            start_val = 4500.0

        x0.append(start_val)

    bnds = [bounds_dict[v] for v in base_vars]

    res_opt = minimize(
        objective_qg,
        x0,
        method='SLSQP',
        bounds=bnds,
        constraints=cons,
        options={'ftol': 1e-12, 'maxiter': 200},
    )

    if not res_opt.success:
        return current_values['Pr'], current_values['Ps'], objective_qg(x0)

    opt_params = dict(zip(base_vars, res_opt.x))
    opt_Pr = opt_params['Pr']
    opt_Ps = opt_params['Ps']
    min_qg = res_opt.fun
    return opt_Pr, opt_Ps, min_qg


def fit_poly_degree3_from_excel(
    excel_file: str = EXCEL_FILE,
    sheet_name: str = EXCEL_SHEET,
    target_col: str = "Qg"
) -> List[float]:
    """
    Подгон полинома 3-й степени по данным в Excel.
    Возвращает новый coeffs_list.
    """
    global base_vars

    poly_degree_local = 3
    mp.dps = 40

    df = pd.read_excel(excel_file, sheet_name=sheet_name)

    for col in base_vars + [target_col]:
        if col not in df.columns:
            raise ValueError(f"В Excel нет столбца '{col}'")

    X_raw, Y_raw = [], []

    for _, row in df.iterrows():
        current_row = [1.0]
        for var in base_vars:
            val = float(row[var])
            for p in range(1, poly_degree_local + 1):
                current_row.append(val ** p)
        X_raw.append(current_row)
        Y_raw.append(float(row[target_col]))

    X_mp = mp.matrix(X_raw)
    Y_mp = mp.matrix([[y] for y in Y_raw])

    XTX = X_mp.T * X_mp
    XTY = X_mp.T * Y_mp
    coeffs_mp_local = mp.lu_solve(XTX, XTY)

    coeffs_list_new = [float(coeffs_mp_local[i, 0]) for i in range(len(coeffs_mp_local))]

    Y_hat = X_mp * coeffs_mp_local
    n_obs = len(Y_raw)
    mean_y = sum(Y_raw) / n_obs
    ss_res = sum((Y_raw[i] - float(Y_hat[i, 0])) ** 2 for i in range(n_obs))
    ss_tot = sum((Y_raw[i] - mean_y) ** 2 for i in range(n_obs))
    r2 = 1 - ss_res / ss_tot
    print(f"Модель 3-й степени обучена, R^2 = {r2:.6f}")

    return coeffs_list_new


def update_coeffs_from_excel():
    """
    Переобучение полинома 3-й степени по Excel и обновление глобальных coeffs_list/coeffs_mp.
    """
    global coeffs_list, coeffs_mp

    coeffs_list_new = fit_poly_degree3_from_excel(
        excel_file=EXCEL_FILE,
        sheet_name=EXCEL_SHEET,
        target_col="Qg",
    )

    coeffs_list = coeffs_list_new
    coeffs_mp = mp.matrix([[mp.mpf(str(c))] for c in coeffs_list])

    print("Коэффициенты полинома 3-й степени обновлены.")


# ===================== ГЛАВНЫЙ ЦИКЛ =====================

def main_loop():
    plc = connect_plc()
    print("Соединение с PLC установлено.")

    loop_counter = 0

    while True:
        loop_counter += 1

        # 1) чтение PLC
        data = read_process_values(plc)
        buf = data['buf']
        current_values = {k: data[k] for k in base_vars}

        # 2) логирование в Excel
        row = dict(current_values)

        # если Qg приходит из ПЛК — сюда лучше подставлять его.
        # пока считаем Qg по текущей модели (без оптимизации):
        params_for_obj = [current_values[v] for v in base_vars]
        row["Qg"] = objective_qg(params_for_obj)
        row["timestamp"] = pd.Timestamp.now()
        append_row_to_excel(row)

        # 3) оптимизация
        opt_Pr, opt_Ps, min_qg = compute_optimal_params(current_values, digit_opt=DIGIT_OPT)
        write_optimal_values(plc, buf, opt_Pr, opt_Ps, min_qg)

        print(f"[{pd.Timestamp.now()}] "
              f"Wk={current_values['Wk']:.2f} "
              f"Mk={current_values['Mk']:.2f} "
              f"Q={current_values['Q']:.2f} "
              f"Ps={current_values['Ps']:.2f} "
              f"Pr={current_values['Pr']:.2f} "
              f"Pv={current_values['Pv']:.2f} "
              f"-> Opt_Pr={opt_Pr:.2f} Opt_Ps={opt_Ps:.2f} Qg_min={min_qg:.4f}")

        # 4) периодическое переобучение по Excel
        if RETRAIN_EVERY > 0 and (loop_counter % RETRAIN_EVERY == 0):
            try:
                update_coeffs_from_excel()
            except Exception as e:
                print(f"Ошибка при переобучении модели: {e}")

        time.sleep(CYCLE_TIME_S)


if __name__ == "__main__":
    main_loop()
