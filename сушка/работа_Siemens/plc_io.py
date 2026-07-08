import snap7
from snap7.util import get_real, set_real

from config import (
    PLC_IP, RACK, SLOT,
    DB_NUM, DB_SIZE,
    OFF_Wk, OFF_Mk, OFF_Q, OFF_Tk, OFF_To, OFF_Tr, OFF_Ps, OFF_Pr, OFF_Pv,
    OFF_Opt_Pr, OFF_Opt_Ps, OFF_Opt_Qg,
)


def connect_plc() -> snap7.client.Client:
    plc = snap7.client.Client()
    plc.connect(PLC_IP, RACK, SLOT)
    if not plc.get_connected():
        raise RuntimeError("Не удалось подключиться к PLC")
    return plc


def read_db(plc: snap7.client.Client) -> bytearray:
    return plc.db_read(DB_NUM, 0, DB_SIZE)


def write_db(plc: snap7.client.Client, buf: bytearray):
    plc.db_write(DB_NUM, 0, buf)


def get_real_from_buf(buf: bytearray, offset: int) -> float:
    return get_real(buf, offset)


def set_real_in_buf(buf: bytearray, offset: int, value: float):
    set_real(buf, offset, value)


def read_process_values(plc: snap7.client.Client) -> dict:
    """
    Читает Wk, Mk, Q, Tk, To, Tr, Ps, Pr, Pv из DB и возвращает словарь.
    """
    buf = read_db(plc)

    return {
        'buf': buf,  # чтобы не читать DB дважды
        'Wk': get_real_from_buf(buf, OFF_Wk),
        'Mk': get_real_from_buf(buf, OFF_Mk),
        'Q':  get_real_from_buf(buf, OFF_Q),
        'Tk': get_real_from_buf(buf, OFF_Tk),
        'To': get_real_from_buf(buf, OFF_To),
        'Tr': get_real_from_buf(buf, OFF_Tr),
        'Ps': get_real_from_buf(buf, OFF_Ps),
        'Pr': get_real_from_buf(buf, OFF_Pr),
        'Pv': get_real_from_buf(buf, OFF_Pv),
    }


def write_optimal_values(plc: snap7.client.Client,
                         buf: bytearray,
                         opt_Pr: float,
                         opt_Ps: float,
                         opt_Qg: float):
    """
    Записывает оптимальные Pr, Ps, Qg обратно в DB.
    """
    set_real_in_buf(buf, OFF_Opt_Pr, float(opt_Pr))
    set_real_in_buf(buf, OFF_Opt_Ps, float(opt_Ps))
    set_real_in_buf(buf, OFF_Opt_Qg, float(opt_Qg))
    write_db(plc, buf)
