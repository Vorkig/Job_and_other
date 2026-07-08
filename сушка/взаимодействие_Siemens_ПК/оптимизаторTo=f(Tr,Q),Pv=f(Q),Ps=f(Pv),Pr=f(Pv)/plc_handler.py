import snap7
from snap7.util import *
import config

class PLC:
    def __init__(self):
        self.client = snap7.client.Client()

    def sync(self, qg_val, wd):
        try:
            if not self.client.get_connected():
                self.client.connect(config.PLC_IP, 0, 1)
            
            # Чтение данных (9 LReal переменных)
            raw = self.client.db_read(config.DB_NUMBER, 0, 72)
            sensors = [get_lreal(raw, i*8) for i in range(9)]
            
            # Запись задания Qg и счетчика Watchdog
            out = bytearray(10)
            set_lreal(out, 0, qg_val)
            set_int(out, 8, wd)
            self.client.db_write(config.DB_NUMBER, 72, out)
            
            return sensors
        except Exception as e:
            print(f"Ошибка связи: {e}")
            return None
