import pandas as pd
from mpmath import mp

def solve_absolute_precision(excel_file, poly_degree, n_digits, digits_R2):
    # Установка глобальной точности вычислений в mpmath
    # Добавляем 5 знаков запаса для исключения ошибок округления
    mp.dps = n_digits + 5 
    
    # Загрузка данных
    df = pd.read_excel(excel_file)
    base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
    target = 'Qg'
    
    # Формирование матрицы X и вектора Y в формате mpmath
    # Каждая строка: [1, x1, x1^2, ..., x9^poly_degree]
    X_list = []
    Y_list = []
    
    for _, row in df.iterrows():
        current_row = [mp.mpf(1)] # Свободный член 'a'
        for var in base_vars:
            val = mp.mpf(str(row[var])) # Преобразуем из строки для точности
            for p in range(1, poly_degree + 1):
                current_row.append(val**p)
        X_list.append(current_row)
        Y_list.append([mp.mpf(str(row[target]))])
    
    X = mp.matrix(X_list)
    Y = mp.matrix(Y_list)
    
    # Решение методом наименьших квадратов
    # Формула: B = (X^T * X)^-1 * X^T * Y
    XT = X.T
    XTX = XT * X
    XTY = XT * Y
    
    # Решаем систему уравнений напрямую в mpmath с заданной точностью
    # Это исключает потерю точности на этапе работы с матрицей
    try:
        coeffs = mp.lu_solve(XTX, XTY)
    except:
        print("Ошибка: Матрица плохо обусловлена. Попробуйте уменьшить степень или проверьте данные.")
        return

    # Запись результатов в файл с заданной точностью n_digits
    output_file = f'res_{poly_degree}_{n_digits}.txt'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"УРАВНЕНИЕ {poly_degree}-Й СТЕПЕНИ (АБСОЛЮТНАЯ ТОЧНОСТЬ)\n")
        f.write(f"Вычисления проведены с точностью: {n_digits} знаков\n")
        f.write("="*70 + "\n")
        
        # Индекс 0 — это свободный член a
        f.write(f"a (свободный член) = {mp.nstr(coeffs[0], n_digits)}\n")
        
        # Остальные коэффициенты
        idx = 1
        for var in base_vars:
            f.write(f"\n--- Группа коэффициентов для {var} ---\n")
            for p in range(1, poly_degree + 1):
                name = f"{var}^{p}"
                val = coeffs[idx]
                f.write(f"{name:10} = {mp.nstr(val, n_digits)}\n")
                idx += 1
        
        # Расчет R^2 для проверки адекватности модели
        # Прогнозные значения: Y_hat = X * coeffs
        Y_hat = X * coeffs
        mean_y = sum(Y_list[i][0] for i in range(len(Y_list))) / len(Y_list)
        ss_res = sum((Y_list[i][0] - Y_hat[i,0])**2 for i in range(len(Y_list)))
        ss_tot = sum((Y_list[i][0] - mean_y)**2 for i in range(len(Y_list)))
        r2 = 1 - (ss_res / ss_tot)
        
        f.write("\n" + "="*70 + "\n")
        f.write(f"Точность модели (R^2): {mp.nstr(r2, digits_R2)}\n")

    print(f"Готово. Все коэффициенты сохранены в {output_file}")

data = '1.xlsx'
need_digits = 280
need_digits_R2 = 6
start_degree = 1
need_degree = 31
for i in range(start_degree, need_degree + 1):
    solve_absolute_precision(data, i, need_digits, need_digits_R2)

