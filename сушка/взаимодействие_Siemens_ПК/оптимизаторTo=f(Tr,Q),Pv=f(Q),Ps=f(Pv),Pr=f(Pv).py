import time
import sqlite3
import snap7
import numpy as np
import pandas as pd
from mpmath import mp
from snap7.util import *
from scipy.optimize import minimize
from datetime import datetime, timedelta

# =================================================================
# 1. НАСТРОЙКИ И КОЭФФИЦИЕНТЫ
# =================================================================
PLC_IP = '192.168.0.10'
DB_NUMBER = 10
DB_FILE = 'process_history.db'
N_DIGITS = 60          # Высокая точность расчетов
TOLERANCE = 0.02       # Допуск 2% на отклонение от моделей

VARS = ['Wk', 'Mk', 'Q', 'Tk', 'To', 'Tr', 'Ps', 'Pr', 'Pv']

# Коэффициенты (подставьте актуальные значения из вашего анализа)
COEFFS = {
    'qg': [0.0] * 19,      # Qg = f(all)
    'ps_pv': [0.0] * 3,    # Ps = f(Pv)
    'pr_pv': [0.0] * 3,    # Pr = f(Pv)
    'pv_q': [0.0] * 3,     # Pv = f(Q)
    'to_qtr': [0.0] * 5    # To = f(Q, Tr)
}

# =================================================================
# 2. РАБОТА С БАЗОЙ ДАННЫХ
# =================================================================
class DataLog:
    def __init__(self):
        self.conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self._setup()

    def _setup(self):
        cols = ", ".join([f"{v} REAL" for v in VARS])
        self.conn.execute(f"CREATE TABLE IF NOT EXISTS logs (ts TIMESTAMP, {cols})")
        self.conn.commit()

    def write(self, sensors):
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        query = f"INSERT INTO logs VALUES ({', '.join(['?']*10)})"
        self.conn.execute(query, [ts] + list(sensors))
        self.conn.commit()

    def get_month_data(self):
        """Выгрузка данных за последние 30 дней"""
        limit = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        return pd.read_sql_query(f"SELECT * FROM logs WHERE ts >= '{limit}'", self.conn)

# =================================================================
# 3. МАТЕМАТИЧЕСКАЯ МОДЕЛЬ
# =================================================================
class Solver:
    def __init__(self):
        mp.dps = N_DIGITS

    def _poly(self, coeffs, vals):
        res = mp.mpf(str(coeffs))
        idx = 1
        for v in vals:
            mv = mp.mpf(str(v))
            for p in range(1, 3):
                if idx < len(coeffs):
                    res += mp.mpf(str(coeffs[idx])) * (mv**p)
                    idx += 1
        return float(res)

    def goal(self, x):
        return self._poly(COEFFS['qg'], x)

    def constraints(self, x):
        d = dict(zip(VARS, x))
        # Проверка соответствия параметров физическим моделям
        t_model = self._poly(COEFFS['to_qtr'], [d['Q'], d['Tr']])
        v_model = self._poly(COEFFS['pv_q'], [d['Q']])
        s_model = self._poly(COEFFS['ps_pv'], [d['Pv']])
        r_model = self._poly(COEFFS['pr_pv'], [d['Pv']])
        
        return [
            TOLERANCE * x - abs(x - t_model),
            TOLERANCE * x - abs(x - v_model),
            TOLERANCE * x - abs(x - s_model),
            TOLERANCE * x - abs(x - r_model),
            x - x - 1000.0  # Pr - Ps >= 1000
        ]

# =================================================================
# 4. СВЯЗЬ С ПЛК
# =================================================================
class PLC:
    def __init__(self):
        self.client = snap7.client.Client()

    def sync(self, qg_val, wd):
        try:
            if not self.client.get_connected():
                self.client.connect(PLC_IP, 0, 1)
            
            # Чтение 72 байт (9 LReal переменных)
            raw = self.client.db_read(DB_NUMBER, 0, 72)
            sensors = [get_lreal(raw, i*8) for i in range(9)]
            
            # Запись Qg (LReal) и Watchdog (Int)
            out = bytearray(10)
            set_lreal(out, 0, qg_val)
            set_int(out, 8, wd)
            self.client.db_write(DB_NUMBER, 72, out)
            
            return sensors
        except:
            return None

# =================================================================
# 5. ОСНОВНОЙ ЦИКЛ
# =================================================================
if __name__ == "__main__":
    db, solver, plc = DataLog(), Solver(), PLC()
    wd = 0

    print("Система мониторинга и оптимизации запущена.")

    while True:
        data = plc.sync(0, wd)
        
        if data:
            db.write(data) # Запись в историю
            
            # Границы: Wk и Mk по факту, Tr жестко до 600 градусов
            bnds = [
                (data, data), (data, data), (20000, 40000),
                (140, 140), (110, 140), (370, 600), 
                (4500, 6400), (5500, 6800), (7800, 10600)
            ]

            res = minimize(solver.goal, x0=data, method='SLSQP', 
                           bounds=bnds, constraints={'type': 'ineq', 'fun': solver.constraints})

            if res.success:
                wd = (wd + 1) % 30000
                plc.sync(res.fun, wd)
                print(f"Update: Qg={res.fun:.2f} | Tr={res.x:.1f}")
        
        time.sleep(5)
