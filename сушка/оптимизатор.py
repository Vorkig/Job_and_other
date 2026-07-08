import pandas as pd
import numpy as np
from mpmath import mp
from scipy.optimize import minimize
import time

def solve_absolute_precision(excel_file, poly_degree, n_digits):
    mp.dps = n_digits + 10
    df = pd.read_excel(excel_file)
    base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
    target = 'Qg'
    
    X_raw, Y_raw = [], []
    for _, row in df.iterrows():
        current_row = [1.0]
        for var in base_vars:
            val = float(row[var])
            for p in range(1, poly_degree + 1):
                current_row.append(val**p)
        X_raw.append(current_row)
        Y_raw.append(float(row[target]))

    X_np = np.array(X_raw)
    Y_np = np.array(Y_raw).reshape(-1, 1)

    try:
        print(f"Решаем систему для степени {poly_degree} (n={n_digits})...")
        start_time = time.time()
        X_mp = mp.matrix(X_np.tolist())
        Y_mp = mp.matrix(Y_np.tolist())
        XTX = X_mp.T * X_mp
        XTY = X_mp.T * Y_mp
        coeffs = mp.lu_solve(XTX, XTY)
        print(f"Решено за {time.time() - start_time:.2f} сек.")

        Y_hat = X_mp * coeffs
        n_obs = len(Y_raw)
        mean_y = sum(Y_raw) / n_obs
        ss_res = sum((Y_raw[i] - float(Y_hat[i,0]))**2 for i in range(n_obs))
        ss_tot = sum((Y_raw[i] - mean_y)**2 for i in range(n_obs))
        r2 = 1 - (ss_res / ss_tot)

        output_file = f'res_{poly_degree}_{n_digits}_opt.txt'
        def fmt_n(val):
            return mp.nstr(val, n_digits, min_fixed=-n_digits, max_fixed=n_digits)

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"МАТЕМАТИЧЕСКАЯ МОДЕЛЬ (2025)\n")
            f.write(f"Степень: {poly_degree} | Точность (n): {n_digits}\n")
            f.write("="*80 + "\n")
            f.write(f"R^2: {fmt_n(r2)}\n")
            f.write("="*80 + "\n\n")
            
            eq_str = f"УРАВНЕНИЕ:\nQg = {fmt_n(coeffs[0])}"
            c_idx = 1
            for var in base_vars:
                for p in range(1, poly_degree + 1):
                    val = coeffs[c_idx]
                    sign = " + " if val >= 0 else " "
                    eq_str += f"{sign}{fmt_n(val)} * {var}^{p}"
                    c_idx += 1
            f.write(eq_str + "\n\n" + "="*80 + "\n\n")
            f.write(f"КОЭФФИЦИЕНТЫ:\na = {fmt_n(coeffs[0])}\n")
            idx = 1
            for var in base_vars:
                f.write(f"\n--- {var} ---\n")
                for p in range(1, poly_degree + 1):
                    f.write(f"{var}^{p}: {fmt_n(coeffs[idx])}\n")
                    idx += 1
        return True, coeffs, base_vars, output_file
    except Exception as e:
        print(f"Ошибка при n={n_digits}: {e}")
        return False, None, None, None

def find_minimum_qg(coeffs_mp, base_vars, poly_degree, output_file, digit_opt):
    mp.dps = digit_opt + 10
    
    def objective(params):
        p_dict = dict(zip(base_vars, params))
        # Фиксированные параметры согласно логике задачи
        p_dict['Wk'], p_dict['Tk'] = 240.0, 140.0 
        
        res_mp = coeffs_mp[0]
        idx_mp = 1
        for var in base_vars:
            val_mp = mp.mpf(str(p_dict[var]))
            for p in range(1, poly_degree + 1):
                res_mp += coeffs_mp[idx_mp] * (val_mp**p)
                idx_mp += 1
        return float(res_mp)

    bounds_dict = {
        'Wk': (250.0, 250.0),
        'Mk': (6.5, 6.5),
        'Q' : (20000.0, 40000.0),
        'Tk': (140.0, 140.0),
        'To': (110.0, 140.0),
        'Tr': (370.0, 560.0),
        'Ps': (4500.0, 6400.0),
        'Pr': (5500.0, 6800.0),
        'Pv': (7800.0, 10600.0)
    }
    bnds = [bounds_dict[v] for v in base_vars]

    # --- ОБНОВЛЕННЫЕ ОГРАНИЧЕНИЯ ---
    # 1. Pr >= Ps + 1000  =>  Pr - Ps - 1000 >= 0
    def constraint_pr_ps_gap(params):
        p = dict(zip(base_vars, params))
        return p['Pr'] - p['Ps'] - 1000.0

    # 2. Qg > 0
    def constraint_qg_positive(params):
        return objective(params) - 1e-6

    cons = [
        {'type': 'ineq', 'fun': constraint_pr_ps_gap},
        {'type': 'ineq', 'fun': constraint_qg_positive}
    ]

    # Начальная точка (x0) с учетом нового зазора
    x0 = []
    for v in base_vars:
        low, high = bounds_dict[v]
        if v == 'Pr': x0.append(6500.0)
        elif v == 'Ps': x0.append(4500.0)
        else: x0.append((low + high) / 2)

    res_opt = minimize(objective, x0, method='SLSQP', bounds=bnds, constraints=cons, 
                       options={'ftol': 1e-12, 'maxiter': 1000})

    with open(output_file, 'a', encoding='utf-8') as f:
        f.write("\n" + "="*80 + "\n")
        f.write(f"РЕЗУЛЬТАТ ОПТИМИЗАЦИИ (Pr > Ps + 1000, Qg > 0)\n")
        if res_opt.success:
            f.write(f"Минимальное значение Qg: {res_opt.fun:.{digit_opt}f}\n")
            f.write("-" * 80 + "\n")
            f.write("Параметры:\n")
            for name, val in zip(base_vars, res_opt.x):
                f.write(f"{name:4}: {val:.{digit_opt}f}\n")
            
            pr_val = res_opt.x[base_vars.index('Pr')]
            ps_val = res_opt.x[base_vars.index('Ps')]
            f.write(f"Разность Pr - Ps = {pr_val - ps_val:.{digit_opt}f} (должна быть >= 1000)\n")
        else:
            f.write(f"Ошибка оптимизации: {res_opt.message}\n")
        f.write("="*80 + "\n")

# --- ГЛАВНЫЙ ЦИКЛ ---
data_file = '1.xlsx'
min_digits_start = 4
digit_opt_after_comma = 12
max_degree = 3

for deg in range(1, max_degree + 1):
    for n in range(min_digits_start, 281):
        success, coeffs, vars_list, filename = solve_absolute_precision(data_file, deg, n)
        if success:
            find_minimum_qg(coeffs, vars_list, deg, filename, digit_opt_after_comma)
            print(f"Завершена модель {deg}-й степени (n={n}).")
            min_digits_start = n
            break
