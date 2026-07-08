from typing import List, Tuple

import pandas as pd
from mpmath import mp
from scipy.optimize import minimize

from config import base_vars, poly_degree, EXCEL_FILE, EXCEL_SHEET, initial_coeffs_list


# Глобальные коэффициенты (по умолчанию – стартовые)
coeffs_list: List[float] = initial_coeffs_list[:]
coeffs_mp = mp.matrix([[mp.mpf(str(c))] for c in coeffs_list])


def objective_qg(params: List[float]) -> float:
    """
    Аналог твоей функции objective(params) для 3-й степени.
    Qg = coeffs[0] + Σ_k Σ_p coeffs * var_k^p,
    где Wk и Tk фиксируются, остальные берутся из params.
    """
    from config import base_vars  # импортируем внутри, чтобы избежать циклического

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
    Ищет минимум Qg по параметрам, как твой find_minimum_qg,
    но возвращает только оптимальные Pr, Ps и минимальное Qg.
    current_values – текущие значения (Wk, Mk, Q, Tk, To, Tr, Ps, Pr, Pv).
    """
    from config import base_vars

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
    Строит полиномиальную модель 3-й степени по данным в Excel.
    Использует те же base_vars, что и модель, алгоритм как в solve_absolute_precision.
    Возвращает coeffs_list: [a0, a_Wk^1..3, ..., a_Pv^3].
    """
    from config import base_vars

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
    Обучает полином 3-й степени по данным из Excel и обновляет глобальные coeffs_list и coeffs_mp.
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
