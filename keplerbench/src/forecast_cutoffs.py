"""Forecasts for the cutoff slider: the same three pilot models, refitted with training ending at
several years (the paper reports only 1594). Writes data/cutoffs.json with, per cutoff, each model's
forecast on the 3-day grid after the cutoff and its held-out median absolute error (aggregate only;
no Tycho value is written). Run: ~/NCL/keplerbench/.venv/bin/python forecast_cutoffs.py
"""
import json, os, sys
import numpy as np
KB = os.path.expanduser("~/NCL/keplerbench")
sys.path.insert(0, os.path.join(KB, "experiments/pilot")); sys.path.insert(0, os.path.join(KB, "src"))
os.chdir(os.path.join(KB, "experiments/pilot"))
import ephem as E, models, pilot_data as data, run_pilot as RP
HERE = os.path.dirname(os.path.abspath(__file__)); F = 5.0
g0, g1 = float(E.julian_calendar_to_jd(1582, 1, 1)), float(E.julian_calendar_to_jd(1601, 1, 1))
grid = np.arange(g0, g1, 3.0)
out = {}
for Y in [int(a) for a in sys.argv[1:]] or [1588, 1590, 1592, 1594, 1596]:
    D = data.build(split_year=Y); jd, dec, split_jd = D["jd"], D["dec"], D["split_jd"]
    tr = jd < split_jd; jd_tr, dec_tr, jd_te, dec_te = jd[tr], dec[tr], jd[~tr], dec[~tr]
    jd_ref = float(np.median(jd_tr))
    fit_k = models.fit_kepler(jd_tr, dec_tr, jd_ref, n_restarts=60, seed=RP.SEED_KEPLER_HUBER, free_n=False, loss="huber", f_scale=F)
    t_tr = jd_tr - jd_ref
    order = models.greedy_order_robust(t_tr, dec_tr, models.frequency_lattice(), 12, f_scale=F)
    freqs = [f for f, _, _, _ in order[:12]]
    coef, _ = models.fit_harmonic_robust(t_tr, dec_tr, freqs, f_scale=F)
    gp = models.fit_gp_robust(t_tr, dec_tr, f_scale_arcmin=F, n_starts=RP.GP_N_STARTS, seed=RP.SEED_GP)
    pred = {"ellipse": lambda j: models.predict_kepler(j, fit_k),
            "epicycles": lambda j: models.predict_harmonic(j - jd_ref, freqs, coef),
            "gp": lambda j: models.predict_gp(j - jd_ref, gp)}
    after = grid >= split_jd
    held = {k: float(np.median(np.abs(dec_te - f(jd_te))) / E.ARCMIN) for k, f in pred.items()}
    ins = {k: float(np.median(np.abs(dec_tr - f(jd_tr))) / E.ARCMIN) for k, f in pred.items()}
    out[str(Y)] = dict(first_index=int(np.argmax(after)), n_train=int(tr.sum()), n_test=int((~tr).sum()),
                       forecast_deg={k: np.round(np.degrees(f(grid[after])), 3).tolist() for k, f in pred.items()},
                       held_out_median_arcmin=held, in_sample_median_arcmin=ins)
    print(Y, tr.sum(), (~tr).sum(), {k: round(v, 2) for k, v in ins.items()}, {k: round(v, 2) for k, v in held.items()}, flush=True)
prev = json.load(open(os.path.join(HERE, "data", "cutoffs.json"))) if os.path.exists(os.path.join(HERE, "data", "cutoffs.json")) else {}
prev.update(out); out = prev
json.dump(out, open(os.path.join(HERE, "data", "cutoffs.json"), "w"), separators=(",", ":"))
print("written")
