"""GRF2013 gain block (Guerrilla RF, class A, GaAs pHEMT), the driver of stage 04 on the +3.3 V RF rail: its compression point and gain at
915 MHz from the maker's data at 3.3 V. Imported by efficiency_budget.py (the driver's conditions in output_network_printed.py and
input_stage.py) and by diode_ring.py (the level the mixer must give), so that both use the same driver.

Data read on 19 December 2026 (PRD 04 section 2), all at 3.3 V: OP1dB 14.1 dBm at 20 mA (tune note, 941 MHz) and 17.9 dBm at 56 mA (tune
note, 1000 MHz), interpolated linearly in dBm against the quiescent current between the two points (an interpolation, not data); small-signal
S21 at 915 MHz from the measured S-parameters at 15 / 30 / 50 / 70 mA (data/grf2013_spars_3v3.json), interpolated in current. The current
under compression is not published: its DC power is the rail voltage times the quiescent current (efficiency_budget.driver_mw).
"""
import json
import os
import numpy as np
import jax
import jax.numpy as jnp

jax.config.update("jax_enable_x64", True)            # the functions below are differentiated by output_network_printed.py: double precision
I_DRV_LO_MA, I_DRV_HI_MA = 20.0, 56.0          # range of the quiescent current with measured compression points at its ends
OP1_POINTS = ((20.0, 14.1), (56.0, 17.9))      # (mA, dBm)
_GRF = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "grf2013_spars_3v3.json")))["sets"]
I_S21 = sorted(float(k[:-2]) for k in _GRF)
S21_DB = []
for _i in I_S21:
    _st = _GRF[f"{_i:.0f}mA"]
    _j = int(np.argmin(np.abs(np.array(_st["f_Hz"]) - 915e6)))
    S21_DB.append(20 * np.log10(abs(complex(*_st["ri"][_j][2:4]))))


def op1_dbm(i_ma):
    """Output 1 dB compression point at 3.3 V [dBm] for the quiescent current i_ma (20-56 mA), interpolated between the two measured points. JAX."""
    (i0, p0), (i1, p1) = OP1_POINTS
    return p0 + (i_ma - i0) * (p1 - p0) / (i1 - i0)


def gain_db(i_ma, p_out_dbm):
    """Gain at 915 MHz [dB] at quiescent current i_ma for output p_out_dbm: small-signal S21 less the compression, modelled as
    1 dB x P_out / P_1dB (linear powers; 1 dB at OP1dB, 0.1 dB 10 dB below it). JAX."""
    return jnp.interp(i_ma, jnp.asarray(I_S21), jnp.asarray(S21_DB)) - 10 ** ((p_out_dbm - op1_dbm(i_ma)) / 10)
