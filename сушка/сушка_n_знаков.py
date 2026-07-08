import pandas as pd
import numpy as np
from mpmath import mp
from scipy.optimize import minimize

def solve_absolute_precision(excel_file, poly_degree, n_digits, digits_R2):
    mp.dps = n_digits + 5 
    
    df = pd.read_excel(excel_file)
    base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
    target = 'Qg'
    
    X_list, Y_list = [], []
    for _, row in df.iterrows():
        current_row = [mp.mpf(1)] 
        for var in base_vars:
            val = mp.mpf(str(row[var]))
            for p in range(1, poly_degree + 1):
                current_row.append(val**p)
        X_list.append(current_row)
        Y_list.append([mp.mpf(str(row[target]))])
    
    X, Y = mp.matrix(X_list), mp.matrix(Y_list)
    
    try:
        XT = X.T
        coeffs = mp.lu_solve(XT * X, XT * Y)
        
        # Расчет статистик
        Y_hat = X * coeffs
        n_obs = len(Y_list)
        k_vars = len(coeffs) - 1
        mean_y = sum(Y_list[i] for i in range(n_obs)) / n_obs
        ss_res = sum((Y_list[i] - Y_hat[i,0])**2 for i in range(n_obs))
        ss_tot = sum((Y_list[i] - mean_y)**2 for i in range(n_obs))
        
        r2 = 1 - (ss_res / ss_tot)
        df1, df2 = k_vars, n_obs - k_vars - 1
        f_stat = ((ss_tot - ss_res) / df1) / (ss_res / df2) if df2 > 0 else mp.mpf(0)

        # 1. ЗАПИСЬ ПЕРВОЙ ЧАСТИ (МОДЕЛЬ И КОЭФФИЦИЕНТЫ)
        output_file = f'res_{poly_degree}_{n_digits}_opt.txt'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"МАТЕМАТИЧЕСКАЯ МОДЕЛЬ (2025)\n")
            f.write(f"Степень полинома: {poly_degree}\n")
            f.write(f"Точность вычислений: {n_digits} знаков\n")
            f.write("="*70 + "\n")
            f.write(f"Коэффициент детерминации R^2: {mp.nstr(r2, digits_R2)}\n")
            f.write(f"Критерий Фишера (F-набл):   {mp.nstr(f_stat, digits_R2)}\n")
            f.write(f"Степени свободы:            df1={df1}, df2={df2}\n")
            f.write("="*70 + "\n\n")
            
            f.write(f"a (свободный член) = {mp.nstr(coeffs[0], n_digits)}\n")
            idx = 1
            for var in base_vars:
                f.write(f"\n--- Группа {var} ---\n")
                for p in range(1, poly_degree + 1):
                    f.write(f"{var}^{p}: {mp.nstr(coeffs[idx], n_digits)}\n")
                    idx += 1
            f.write("\n\n")

        print(f"Степень {poly_degree}, знаков {n_digits}: расчет окончен. R2={mp.nstr(r2, 4)}")
        
        return True, coeffs, base_vars, output_file
    except Exception as e:
        return False, None, None, None

def find_minimum_qg(coeffs_mp, base_vars, poly_degree, output_file):
    """Оптимизация и дозапись результатов в тот же файл"""
    
    def objective_function(params):
        p_dict = dict(zip(base_vars, [mp.mpf(str(x)) for x in params]))
        p_dict['Wk'] = mp.mpf('240.0')
        p_dict['Tk'] = mp.mpf('140.0')
        
        res = coeffs_mp[0] 
        idx = 1
        for var in base_vars:
            val = p_dict[var]
            for p in range(1, poly_degree + 1):
                res += coeffs_mp[idx] * (val**p)
                idx += 1
        return float(res)

    bounds_dict = {
        'Wk': (240.0, 240.0), 'Mk': (5.0, 7.0), 'Q' : (10000.0, 40000.0),
        'Tk': (140.0, 140.0), 'To': (70.0, 140.0), 'Tr': (300.0, 560.0),
        'Ps': (4500.0, 6400.0), 'Pr': (5500.0, 6800.0), 'Pv': (7800.0, 10600.0)
    }
    bnds = [bounds_dict[v] for v in base_vars]
    x0 = [(b[0] + b[1]) / 2 for b in bnds]

    res_opt = minimize(objective_function, x0, method='Powell', bounds=bnds, 
                       options={'xtol': 1e-6, 'ftol': 1e-6, 'maxiter': 5000})

    # 2. ДОЗАПИСЬ ВТОРОЙ ЧАСТИ (ОПТИМИЗАЦИЯ) В ТОТ ЖЕ ФАЙЛ
    with open(output_file, 'a', encoding='utf-8') as f:
        f.write("="*70 + "\n")
        f.write("РЕЗУЛЬТАТЫ ПОИСКА МИНИМУМА Qg ПРИ ЗАДАННЫХ УСЛОВИЯХ\n")
        f.write("="*70 + "\n")
        if res_opt.success:
            f.write(f"СТАТУС: Минимум успешно найден\n")
            f.write(f"Минимальное значение Qg: {res_opt.fun:.12f}\n")
            f.write("-" * 40 + "\n")
            f.write("Значения параметров при минимуме:\n")
            for name, val in zip(base_vars, res_opt.x):
                f.write(f"{name:4}: {val:.4f}\n")
            f.write("="*70 + "\n")
        else:
            f.write(f"СТАТУС: Оптимизация не сошлась ({res_opt.message})\n")
            f.write("="*70 + "\n")

# --- Основной цикл ---
data_file = '1.xlsx'
min_digits_start = 4
need_digits_R2 = 6

for deg in range(1, 4):
    for n in range(min_digits_start, 281):
        # success теперь возвращает имя созданного файла
        success, coeffs, vars_list, filename = solve_absolute_precision(data_file, deg, n, need_digits_R2)
        if success:
            # Передаем filename для дозаписи результатов оптимизации
            find_minimum_qg(coeffs, vars_list, deg, filename)
            min_digits_start = n 
            break
