import time
from scipy.optimize import minimize
import config
from db_manager import DataLog
from models import ProcessSolver
from plc_handler import PLC

def main():
    db = DataLog()
    solver = ProcessSolver()
    plc = PLC()
    wd_counter = 0

    print("Цифровой двойник сушилки запущен. Ведется запись в БД.")

    while True:
        # 1. Получаем данные процесса
        current_data = plc.communicate(0, wd_counter)
        
        if current_data:
            # 2. Сохраняем в историю
            db.save_snapshot(current_data)
            
            # 3. Настройка ограничений (Tr до 600C, влажность Wk по датчику)
            bounds = [
                (current_data[0], current_data[0]), # Wk (фиксируем)
                (current_data[1], current_data[1]), # Mk (фиксируем)
                (20000, 40000), (140, 140), (110, 140),
                (370, 600), # Tr (лимит 600 градусов)
                (4500, 6400), (5500, 6800), (7800, 10600)
            ]

            # 4. Оптимизация
            res = minimize(
                solver.objective, 
                x0=current_data, 
                method='SLSQP', 
                bounds=bounds, 
                constraints={'type': 'ineq', 'fun': solver.get_constraints}
            )

            if res.success:
                wd_counter = (wd_counter + 1) % 30000
                plc.communicate(res.fun, wd_counter)
                print(f"Qg: {res.fun:.2f} | Tr: {res.x[5]:.1f} | Ps: {res.x[6]:.1f}")
        
        time.sleep(5) # Шаг управления 5 секунд

if __name__ == "__main__":
    main()
