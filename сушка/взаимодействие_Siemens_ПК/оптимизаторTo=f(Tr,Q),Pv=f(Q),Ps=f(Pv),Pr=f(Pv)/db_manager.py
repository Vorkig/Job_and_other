import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import config

class DataLog:
    def __init__(self):
        self.conn = sqlite3.connect(config.DB_FILE, check_same_thread=False)
        self._create_table()

    def _create_table(self):
        cols = ", ".join([f"{v} REAL" for v in config.VARS])
        self.conn.execute(f"CREATE TABLE IF NOT EXISTS logs (ts TIMESTAMP, {cols})")
        self.conn.commit()

    def save_snapshot(self, sensors):
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        query = f"INSERT INTO logs VALUES ({', '.join(['?']*10)})"
        self.conn.execute(query, [ts] + list(sensors))
        self.conn.commit()

    def get_month_data(self):
        """Метод для аналитика: выгрузка данных за 30 дней"""
        month_ago = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')
        query = f"SELECT * FROM logs WHERE ts >= '{month_ago}'"
        return pd.read_sql_query(query, self.conn)
