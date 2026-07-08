import time
import pandas as pd

from config import (
    base_vars,
    CYCLE_TIME_S,
    RETRAIN_EVERY,
    DIGIT_OPT,
)
from plc_io import (
    connect_plc,
    read_process_values,
    write_optimal_values,
)
from excel_io import append_row_to_excel
from model import (
    objective_qg,
    compute_optimal_params,
    update_coeffs_from_excel,
)


def main_loop():
    plc = connect_plc()
    print("Соединение с PLC установлено.")

    loop_counter = 0

    while True:
        loop_counter += 1

        # --- 1) Чтение данных из PLC ---
        data = read_process_values(plc)
        buf = data['buf']

        current_values = {k: data[k] for k in base_vars}

        # --- 2) Логирование в Excel ---
        row = dict(current_values)
        # Если у тебя Qg приходит из ПЛК – лучше подставлять его туда.
        # Здесь для примера Qg считаем из текущей модели.
        params_for_obj = [current_values[v] for v in base_vars]
        row["Qg"] = objective_qg(params_for_obj)
        row["timestamp"] = pd.Timestamp.now()
        append_row_to_excel(row)

        # --- 3) Оптимизация ---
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

        # --- 4) Периодическое переобучение коэффициентов 3-й степени ---
        if RETRAIN_EVERY > 0 and (loop_counter % RETRAIN_EVERY == 0):
            try:
                update_coeffs_from_excel()
            except Exception as e:
                print(f"Ошибка при переобучении модели: {e}")

        time.sleep(CYCLE_TIME_S)


if __name__ == "__main__":
    main_loop()
