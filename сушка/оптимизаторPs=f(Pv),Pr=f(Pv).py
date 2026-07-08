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
    return res

def run_full_process(excel_file, poly_degree, n_digits, digit_opt):
    try:
        mp.dps = n_digits + 10
        df = pd.read_excel(excel_file)
        base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
        
        c_qg = solve_model(df, 'Qg', base_vars, poly_degree, n_digits)
        c_ps = solve_model(df, 'Ps', ['Pv'], poly_degree, n_digits)
        c_pr = solve_model(df, 'Pr', ['Pv'], poly_degree, n_digits)

        def objective(params):
            p_dict = dict(zip(base_vars, params))
            # Приведение к float для scipy
            return float(get_model_val(c_qg, base_vars, p_dict, poly_degree))

        bounds_dict = {
            'Wk': (250.0, 250.0), 'Mk': (6.5, 6.5), 'Q': (20000.0, 40000.0),
            'Tk': (140.0, 140.0), 'To': (110.0, 140.0), 'Tr': (370.0, 560.0),
            'Ps': (4500.0, 6400.0), 'Pr': (5500.0, 6800.0), 'Pv': (7800.0, 10600.0)
        }
        bnds = [bounds_dict[v] for v in base_vars]

        # Допуск погрешности (0.1%), чтобы избежать конфликтов при оптимизации
        tol = 0.001 

        cons = [
            # Pr >= Ps + 1000
            {'type': 'ineq', 'fun': lambda x: x[base_vars.index('Pr')] - x[base_vars.index('Ps')] - 1000.0},
            # Qg > 0
            {'type': 'ineq', 'fun': lambda x: objective(x) - 1e-6},
            # Замена равенств на "коридор" неравенств
            {'type': 'ineq', 'fun': lambda x: tol * abs(float(get_model_val(c_ps, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree))) - 
                               abs(x[base_vars.index('Ps')] - float(get_model_val(c_ps, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree)))},
            {'type': 'ineq', 'fun': lambda x: tol * abs(float(get_model_val(c_pr, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree))) - 
                               abs(x[base_vars.index('Pr')] - float(get_model_val(c_pr, ['Pv'], {'Pv': x[base_vars.index('Pv')]}, poly_degree)))}
        ]

        # Улучшенная точка старта (центр диапазонов)
        x0 = [(lb + ub) / 2 for lb, ub in bnds]

        # Пытаемся решить
        res_opt = minimize(objective, x0, method='SLSQP', bounds=bnds, constraints=cons, 
                           options={'ftol': 1e-10, 'maxiter': 1000})

        output_file = f'res_deg{poly_degree}_n{n_digits}_PsPr.txt'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"МАТЕМАТИЧЕСКИЙ ОТЧЕТ\n")
            f.write(f"Степень: {poly_degree} | Точность (n): {n_digits}\n")
            f.write("="*80 + "\n\n")
            
            write_model_info(f, c_qg, 'Qg', base_vars, poly_degree, n_digits)
            write_model_info(f, c_ps, 'Ps', ['Pv'], poly_degree, n_digits)
            write_model_info(f, c_pr, 'Pr', ['Pv'], poly_degree, n_digits)

            f.write("РЕЗУЛЬТАТЫ ОПТИМИЗАЦИИ\n")
            f.write("-" * 30 + "\n")
            if res_opt.success:
                f.write(f"Статус: Успешно\n")
                f.write(f"Минимальное значение Qg: {res_opt.fun:.{digit_opt}f}\n\n")
                f.write("Параметры при минимуме:\n")
                for name, val in zip(base_vars, res_opt.x):
                    f.write(f"{name:4}: {val:.{digit_opt}f}\n")
            else:
                f.write(f"Статус: Не сошлось ({res_opt.message})\n")
                f.write(f"Последнее найденное Qg: {res_opt.fun:.{digit_opt}f}\n")
        return True
    except Exception as e:
        print(f"Ошибка при deg={poly_degree}, n={n_digits}: {e}")
        return False

# --- ГЛАВНЫЙ ЦИКЛ ---
data_file = '1.xlsx'
max_degree = 3
min_n = 4 

for deg in range(1, max_degree + 1):
    print(f"Обработка степени {deg}...")
    for n in range(min_n, 501, 10):
        if run_full_process(data_file, deg, n, digit_opt=12):
            print(f"Успешно для степени {deg} (n={n})")
            min_n = n 
            break
