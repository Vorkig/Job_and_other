from mpmath import mp
import config

class ProcessSolver:
    def __init__(self):
        mp.dps = config.N_DIGITS

    def _poly_calc(self, coeffs, input_vals):
        """Расчет значения полинома 2-й степени"""
        res = mp.mpf(str(coeffs[0]))
        idx = 1
        for val in input_vals:
            m_val = mp.mpf(str(val))
            for p in range(1, 3):
                if idx < len(coeffs):
                    res += mp.mpf(str(coeffs[idx])) * (m_val**p)
                    idx += 1
        return float(res)

    def objective(self, x):
        """Целевая функция: минимизация расхода Qg"""
        return self._poly_calc(config.COEFFS['qg'], x)

    def get_constraints(self, x):
        """Физические связи между параметрами (To, Pv, Ps, Pr)"""
        d = dict(zip(config.VARS, x))
        
        # Теоретические значения по моделям
        t_model = self._poly_calc(config.COEFFS['to_qtr'], [d['Q'], d['Tr']])
        v_model = self._poly_calc(config.COEFFS['pv_q'], [d['Q']])
        s_model = self._poly_calc(config.COEFFS['ps_pv'], [d['Pv']])
        r_model = self._poly_calc(config.COEFFS['pr_pv'], [d['Pv']])
        
        # SLSQP: значения должны быть >= 0
        return [
            config.TOLERANCE * d['To'] - abs(d['To'] - t_model),
            config.TOLERANCE * d['Pv'] - abs(d['Pv'] - v_model),
            config.TOLERANCE * d['Ps'] - abs(d['Ps'] - s_model),
            config.TOLERANCE * d['Pr'] - abs(d['Pr'] - r_model),
            d['Pr'] - d['Ps'] - 1000.0 # Перепад на инжекторе
        ]
