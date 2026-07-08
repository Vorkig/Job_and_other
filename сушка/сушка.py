import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression

def solve_any_poly(excel_file, poly_degree, n_digits):
    """
    excel_file: путь к файлу Excel
    output_file: имя итогового текстового файла
    poly_degree: степень уравнения (n)
    n_digits: точность знаков после запятой
    """
    output_file = f'res_{poly_degree}.txt'
    # 1. Загрузка данных
    df = pd.read_excel(excel_file)
    
    base_vars = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']
    target = 'Qg'
    
    # 2. Динамическое создание признаков до степени poly_degree
    X = pd.DataFrame()
    for var in base_vars:
        for p in range(1, poly_degree + 1):
            X[f"{var}^{p}"] = df[var]**p
            
    y = df[target]
    
    # 3. Расчет коэффициентов
    model = LinearRegression()
    model.fit(X, y)
    
    # 4. Запись в файл
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(f"УРАВНЕНИЕ {poly_degree}-Й СТЕПЕНИ\n")
        f.write(f"Точность вывода: {n_digits} знаков после запятой\n")
        f.write("="*60 + "\n")
        
        # Свободный член a
        f.write(f"a (intercept) = {model.intercept_:.{n_digits}f}\n\n")
        
        coeffs = model.coef_
        names = X.columns
        
        # Запись всех коэффициентов (b, c, d, e, f, g...)
        for name, val in zip(names, coeffs):
            f.write(f"Коэффициент при {name} = {val:.{n_digits}f}\n")
            
        f.write("="*60 + "\n")
        f.write(f"Точность модели (R^2): {model.score(X, y):.9f}\n")

    print(f"Готово! Модель {poly_degree}-й степени сохранена в {output_file}")

data = '1.xlsx'
for i in range(10):
    solve_any_poly(data, poly_degree=i+1, n_digits=4)


