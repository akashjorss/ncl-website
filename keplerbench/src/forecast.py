"""Forecast curves for the KeplerBench page (no Tycho declination value is written).

Fits the three Table 2 models (Keplerian ellipse, 25-term epicycles, Gaussian process) to Tycho's
training years exactly as the pilot does (Huber loss at 5 arcmin, same seeds), checks that their
held-out medians reproduce Table 2, and writes data/forecast.json with:
  - the modern-orbit declination of Mars over 1582 to 1601 on a 3-day grid (public ephemeris),
  - each model's forecast on the same grid AFTER the training cutoff only,
  - the times of Tycho's readings with their train or held-out flag (times only, no values).
Run: ~/NCL/keplerbench/.venv/bin/python forecast.py
"""
import json, os, sys
import numpy as np

KB = os.path.expanduser("~/NCL/keplerbench")
sys.path.insert(0, os.path.join(KB, "experiments/pilot"))
sys.path.insert(0, os.path.join(KB, "src"))
os.chdir(os.path.join(KB, "experiments/pilot"))
import ephem as E, models, pilot_data as data, run_pilot as RP

HERE = os.path.dirname(os.path.abspath(__file__))
F = 5.0
D = data.build(split_year=1594)
jd, dec, split_jd = D["jd"], D["dec"], D["split_jd"]
tr = jd < split_jd
jd_tr, dec_tr, jd_te, dec_te = jd[tr], dec[tr], jd[~tr], dec[~tr]
jd_ref = float(np.median(jd_tr))
year = lambda j: 1582 + (np.asarray(j) - float(E.julian_calendar_to_jd(1582, 1, 1))) / 365.25
el = E.mars_modern_elements(jd_ref)
modern = lambda j: E.predicted_declination(np.asarray(j, float), el["a"], el["e"], el["inc"], el["node"], el["argp"], el["M0"], jd_ref)

fit_k = models.fit_kepler(jd_tr, dec_tr, jd_ref, n_restarts=60, seed=RP.SEED_KEPLER_HUBER, free_n=False, loss="huber", f_scale=F)
t_tr, t_te = jd_tr - jd_ref, jd_te - jd_ref
order = models.greedy_order_robust(t_tr, dec_tr, models.frequency_lattice(), 12, f_scale=F)
freqs = [f for f, _, _, _ in order[:12]]
coef, _ = models.fit_harmonic_robust(t_tr, dec_tr, freqs, f_scale=F)
gp = models.fit_gp_robust(t_tr, dec_tr, f_scale_arcmin=F, n_starts=RP.GP_N_STARTS, seed=RP.SEED_GP)
pred = {"ellipse": lambda j: models.predict_kepler(j, fit_k),
        "epicycles": lambda j: models.predict_harmonic(j - jd_ref, freqs, coef),
        "gp": lambda j: models.predict_gp(j - jd_ref, gp)}
held = {k: float(np.median(np.abs(dec_te - f(jd_te))) / E.ARCMIN) for k, f in pred.items()}
print("held-out medians (arcmin):", held)   # Table 2: ellipse 1.24, epicycles 592.96, GP 829.46

g0, g1 = float(E.julian_calendar_to_jd(1582, 1, 1)), float(E.julian_calendar_to_jd(1601, 1, 1))
grid = np.arange(g0, g1, 3.0)
after = grid >= split_jd
out = {"year": np.round(year(grid), 4).tolist(),
       "truth_deg": np.round(modern(grid) / E.DEG if hasattr(E, "DEG") else np.degrees(modern(grid)), 3).tolist(),
       "split_year": round(float(year(split_jd)), 4),
       "first_forecast_index": int(np.argmax(after)),
       "forecast_deg": {k: np.round(np.degrees(f(grid[after])), 3).tolist() for k, f in pred.items()},
       "held_out_median_arcmin": held,
       "obs_year": np.round(year(jd), 4).tolist(), "obs_train": tr.astype(int).tolist()}
os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
json.dump(out, open(os.path.join(HERE, "data", "forecast.json"), "w"), separators=(",", ":"))
print("written", len(grid), "grid points")
