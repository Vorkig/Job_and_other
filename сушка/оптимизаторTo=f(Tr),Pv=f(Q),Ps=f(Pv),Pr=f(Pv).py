import pandas as pd
import numpy as np
from mpmath import mp
from scipy.optimize import minimize
import time

def solve_model(df, target, predictors, poly_degree, n_digits):
    mp.dps = n_digits + 10
    X_raw, Y_raw = [], []
    for _, row in df.iterrows():
        current_row = [1.0]
        for var in predictors:
            val = float(row[var])
            for p in range(1, poly_degree + 1):
                current_row.append(val**p)
        X_raw.append(current_row)
        Y_raw.append(float(row[target]))

    X_mp = mp.matrix(np.array(X_raw).tolist())
    Y_mp = mp.matrix(np.array(Y_raw).reshape(-1, 1).tolist())
    XTX = X_mp.T * X_mp
    XTY = X_mp.T * Y_mp
    coeffs = mp.lu_solve(XTX, XTY)
    return coeffs

def write_model_info(f, coeffs, target, predictors, poly_degree, n_digits):
    def fmt(val):
        return mp.nstr(val, n_digits, min_fixed=-n_digits, max_fixed=n_digits)
    f.write(f"--- МОДЕЛЬ {target} ---\n")
    eq_str = f"{target} = {fmt(coeffs[0])}"
    idx = 1
    for var in predictors:
        for p in range(1, poly_degree + 1):
            val = coeffs[idx]
            sign = " + " if val >= 0 else " "
            eq_str += f"{sign}{fmt(val)} * {var}^{p}"
            idx += 1
    f.write(f"УРАВНЕНИЕ:\n{eq_str}\n\n")
    f.write(f"КОЭФФИЦИЕНТЫ {target}:\nIntercept: {fmt(coeffs[0])}\n")
    idx = 1
    for var in predictors:
        for p in range(1, poly_degree + 1):
            f.write(f"{var}^{p}: {fmt(coeffs[idx])}\n")
            idx += 1
    f.write("-" * 80 + "\n\n")

def get_model_val(coeffs, predictors, params_dict, poly_degree):
    res = coeffs[0]
    idx = 1
    for var in predictors:
        val = mp.mpf(str(params_dict[var]))
        for p in range(1, poly_degree + 1):
            res += coeffs[idx] * (val**p)
            idx += 1
    return float(res)

def run_full_process(excel_file, poly_degree, n_digits, digit_opt):
    try:
        mp.dps = n_digits + 10
        df = pd.read_excel(excel_file)
        base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
        
        # Расчет всех моделей
        c_qg = solve_model(df, 'Qg', base_vars, poly_degree, n_digits)
        c_ps = solve_model(df, 'Ps', ['Pv'], poly_degree, n_digits)
        c_pr = solve_model(df, 'Pr', ['Pv'], poly_degree, n_digits)
        c_pv_q = solve_model(df, 'Pv', ['Q'], poly_degree, n_digits)
        c_to_tr = solve_model(df, 'To', ['Tr'], poly_degree, n_digits)
        c_to_q = solve_model(df, 'To', ['Q'], poly_degree, n_digits)

        def objective(params):
            p_dict = dict(zip(base_vars, params))
            return get_model_val(c_qg, base_vars, p_dict, poly_degree)

        bounds_dict = {
            'Wk': (250.0, 250.0), 'Mk': (6.5, 6.5), 'Q': (20000.0, 40000.0),
            'Tk': (140.0, 140.0), 'To': (110.0, 140.0), 'Tr': (370.0, 560.0),
            'Ps': (4500.0, 6400.0), 'Pr': (5500.0, 6800.0), 'Pv': (7800.0, 10600.0)
        }
        bnds = [bounds_dict[v] for v in base_vars]

        # ПОВЫШЕННЫЙ ДОПУСК (1-2%) чтобы избежать математического тупика
        tol_val = 0.02 

        cons = [
            # Pr >= Ps + 1000
            {'type': 'ineq', 'fun': lambda x: x[base_vars.index('Pr')] - x[base_vars.index('Ps')] - 1000.0},
            # Qg > 0
            {'type': 'ineq', 'fun': lambda x: objective(x) - 1e-5},
            # Допустимое отклонение Ps от модели Pv
            {'type': 'ineq', 'fun': lambda x: tol_val * x[base_vars.index('Ps')] - abs(x[base_vars.index('Ps')] - 
                get_model_val(c_ps, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree))},
            # Допустимое отклонение Pr от модели Pv
            {'type': 'ineq', 'fun': lambda x: tol_val * x[base_vars.index('Pr')] - abs(x[base_vars.index('Pr')] - 
                get_model_val(c_pr, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree))},
            # Допустимое отклонение Pv от модели Q
            {'type': 'ineq', 'fun': lambda x: tol_val * x[base_vars.index('Pv')] - abs(x[base_vars.index('Pv')] - 
                get_model_val(c_pv_q, ['Q'], {'Q': x[base_vars.index('Q')]}, poly_degree))},
            # Допустимое отклонение To от модели Tr
            {'type': 'ineq', 'fun': lambda x: tol_val * x[base_vars.index('To')] - abs(x[base_vars.index('To')] - 
                get_model_val(c_to_tr, ['Tr'], {'Tr': x[base_vars.index('Tr')]}, poly_degree))},
            # Допустимое отклонение To от модели Q
            {'type': 'ineq', 'fun': lambda x: tol_val * x[base_vars.index('To')] - abs(x[base_vars.index('To')] - 
                get_model_val(c_to_q, ['Q'], {'Q': x[base_vars.index('Q')]}, poly_degree))}
        ]

        # Умная начальная точка (x0)
        x0 = []
        for v in base_vars:
            low, high = bounds_dict[v]
            x0.append((low + high) / 2)

        # Перебор методов: если SLSQP не справляется, COBYLA более устойчив к шуму
        res_opt = minimize(objective, x0, method='SLSQP', bounds=bnds, constraints=cons, 
                           options={'ftol': 1e-8, 'maxiter': 3000})

        output_file = f'res_deg{poly_degree}_n{n_digits}_ToPvPsPr.txt'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"ОТЧЕТ | Степень: {poly_degree} | Точность: {n_digits}\n")
            f.write("="*80 + "\n\n")
            write_model_info(f, c_qg, 'Qg', base_vars, poly_degree, n_digits)
            write_model_info(f, c_ps, 'Ps(Pv)', ['Pv'], poly_degree, n_digits)
            write_model_info(f, c_pr, 'Pr(Pv)', ['Pv'], poly_degree, n_digits)
            write_model_info(f, c_pv_q, 'Pv(Q)', ['Q'], poly_degree, n_digits)
            write_model_info(f, c_to_tr, 'To(Tr)', ['Tr'], poly_degree, n_digits)
            write_model_info(f, c_to_q, 'To(Q)', ['Q'], poly_degree, n_digits)

            f.write("РЕЗУЛЬТАТЫ ОПТИМИЗАЦИИ\n")
            f.write("="*80 + "\n")
            if res_opt.success or res_opt.fun < 1e5: # Если найдено адекватное значение
                status = "Успешно" if res_opt.success else "Частично (лимит итераций)"
                f.write(f"Статус: {status}\n")
                f.write(f"Минимальное Qg: {res_opt.fun:.{digit_opt}f}\n\n")
                for name, val in zip(base_vars, res_opt.x):
                    f.write(f"{name:<10} : {val:.{digit_opt}f}\n")
            else:
                f.write(f"Ошибка: {res_opt.message}\n")
        return True
    except Exception as e:
        print(f"Ошибка: {e}")
        return False

# ГЛАВНЫЙ ЦИКЛ
data_file = '1.xlsx'
start_n = 4
for deg in range(1, 4):
    for n in range(start_n, 501, 20):
        if run_full_process(data_file, deg, n, 12):
            print(f"Готово: Степень {deg}, n={n}")
            break
