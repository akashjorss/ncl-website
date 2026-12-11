"""Build ../index.html (neuralcontinuitylabs.com/keplerbench) from template.html.

Every number comes from the keplerbench repository's committed results (version 0.3.1); the
Table 2 rows are checked against experiments/pilot/TABLE2.md. Curves come from data/:
  forecast.json  modern-orbit declination, times of Tycho's readings, and the 1594 forecasts (forecast.py)
  cutoffs.json   the same three models refitted with training ending 1588 to 1596 (forecast_cutoffs.py)
  orbits.json    modern-orbit positions of Mars and Earth, and the dates of Tycho's readings
  results.json   the results table printed on the Sim2Science poster (11 Dec 2026)
../results.svg is the poster's results figure, a static file beside index.html.
No Tycho declination value is embedded. Run: python3 build.py
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.expanduser("~/NCL/keplerbench")
DATA = os.path.join(HERE, "data")
load = lambda *p: json.load(open(os.path.join(*p)))

pilot = load(KB, "experiments/pilot/results_summary.json")
t2 = open(os.path.join(KB, "experiments/pilot/TABLE2.md")).read()

def md(label):
    line = next(l for l in t2.splitlines() if l.startswith("| " + label))
    c = [x.strip() for x in line.strip("|").split("|")]
    return float(c[3].split()[0]), float(c[4].split()[0])

ROWS = [  # key, label on the page, TABLE2.md label, headline model id (None: parse TABLE2.md)
    ("ellipse", "Kepler's ellipse, parametric form given", "Ellipse fitted to Tycho", "kepler6"),
    ("oracle", "True orbit, nothing fitted", "Oracle", "modern_unfitted"),
    ("gp", "Gaussian process, quasi-periodic kernel", "Flexible curve fit", "gp_quasiperiodic"),
    ("epicycles", "Epicycles, 25 terms", "Ptolemaic epicycles", "epicycle_K25_saturated"),
    ("sine", "Sine waves (ridge)", "Sine-wave fit", None),
    ("aif", "Symbolic regression (AI Feynman)", "Symbolic regression", None),
    ("const", "Training mean", "Constant", "control_mean"),
]
head = {r["model"]: r for r in pilot["headline"]["table"]}
table = []
for key, label, mdl, mid in ROWS:
    i, o = md(mdl)
    if mid:
        r = head[mid]
        assert round(r["in_sample_medae"], 2) == i and round(r["held_out_medae"], 2) == o, key
        i, o = r["in_sample_medae"], r["held_out_medae"]
    table.append(dict(key=key, label=label, ins=i, out=o))

fc = load(DATA, "forecast.json")
for k, key in (("ellipse", "ellipse"), ("epicycles", "epicycles"), ("gp", "gp")):
    assert abs(fc["held_out_median_arcmin"][k] - next(r["out"] for r in table if r["key"] == key)) < 0.01, k
orb = load(DATA, "orbits.json")
d = pilot["data"]
facts = dict(train=d["n_train"], test=d["n_test"], dates=len(orb["obs_jd"]))
assert (facts["train"], facts["test"], facts["dates"]) == (254, 86, 217)

tr = load(KB, "experiments/synthetic_demo/transfer_results.json")["inverse_square"]
law, flex = tr["shared_law"], tr["flexible"]
assert law["k_values"][-1] == flex["k_values"][-1] == 128
transfer = dict(k=128, law=law["mean_curve_arcminutes"][-1], flex=flex["mean_curve_arcminutes"][-1], worlds=len(law["worlds"]))
assert round(transfer["law"], 1) == 3.5 and round(transfer["flex"]) == 4607  # paper: 3.5 against 4607, ten worlds
cut = load(DATA, "cutoffs.json")  # forecast_cutoffs.py: same models refitted at five cutoffs
for k, key in (("ellipse", "ellipse"), ("epicycles", "epicycles"), ("gp", "gp")):
    assert abs(cut["1594"]["held_out_median_arcmin"][k] - next(r["out"] for r in table if r["key"] == key)) < 0.01, k
    assert cut["1594"]["forecast_deg"][k] == fc["forecast_deg"][k], k
assert (cut["1594"]["n_train"], cut["1594"]["n_test"]) == (254, 86) and cut["1594"]["first_index"] == fc["first_forecast_index"]
cs = load(KB, "experiments/pilot/cutoff_sensitivity.json")  # the paper's appendix cutoffs
MID = {"ellipse": "kepler6", "epicycles": "epicycle_K25_saturated", "gp": "gp_quasiperiodic"}
for sp in cs["splits"]:
    y = str(sp["split_year"])
    for k, mid in MID.items():
        assert abs(cut[y]["held_out_median_arcmin"][k] - sp["models"][mid]["held_out"]["medae"]) < 0.01, (y, k)
    assert cut[y]["n_test"] == sp["n_held_out"], y
SHOW = ("1588", "1590", "1592", "1593", "1594", "1595")  # 1588 and 1590 are new runs, the rest are in the paper
cut = {y: dict(first_index=c["first_index"], n_test=c["n_test"], held_out_median_arcmin=c["held_out_median_arcmin"],
               forecast_deg={k: [round(max(-200.0, min(200.0, v)), 2) for v in a] for k, a in c["forecast_deg"].items()}) for y, c in cut.items() if y in SHOW}
fc = {k: fc[k] for k in ("year", "truth_deg", "obs_year")}
data = dict(table=table, facts=facts, forecast=fc, orbits=orb, transfer=transfer, cutoffs=cut)
tpl = open(os.path.join(HERE, "template.html")).read()
# Results section: the table printed on the Sim2Science poster (data/results.json). Its Tycho column is the pilot
# table's held-out column, so the shared rows must agree.
res = load(DATA, "results.json")
TAU = res["discovered_below_arcmin"]
PILOT_OF = {"Kepler ellipse": "ellipse", "Gaussian process": "gp", "Epicycles": "epicycles", "AI Feynman": "aif",
            "Training mean": "const"}
for r in res["rows"]:
    if r["label"] in PILOT_OF:
        assert abs(r["tycho_value"] - next(t["out"] for t in table if t["key"] == PILOT_OF[r["label"]])) < 0.01, r["label"]
DOT = {"law": "law", "llm": "llm", "nn": "nn"}
cells = []
for r in res["rows"]:
    ok_t = ' ok' if r["tycho_value"] < TAU else ''
    ok_f = ' ok' if r["found"] else ''
    cells.append('<tr class="%s"><td style="--c:var(--k-%s)">%s</td><td class="n%s">%s</td><td class="n%s">%d/%d</td>'
                 '<td class="n">%s</td><td class="n">%s</td><td class="n">%s</td></tr>'
                 % (r["kind"], DOT.get(r["kind"], "fit"), r["label"], ok_t, r["tycho"], ok_f, r["found"], r["n"],
                    r["median"], r["flops"], r["tokens"]))
assert tpl.count("<!--__RESULTS__-->") == 1 and tpl.count("<!--__TAU__-->") == 1
tpl = tpl.replace("<!--__RESULTS__-->", "\n      ".join(cells)).replace("<!--__TAU__-->", "%g" % TAU)
out = tpl.replace("/*__DATA__*/", "window.KB=" + json.dumps(data, separators=(",", ":")) + ";")
gp = next(r for r in table if r["key"] == "gp")  # numbers typed into the static text must match the data
og = re.search(r'og:description" content="([^"]*)"', tpl).group(1)
assert "%.2f arcminutes" % gp["ins"] in og and "by %d." % round(gp["out"]) in og, og
assert "reduced to %d epochs," % (facts["train"] + facts["test"]) in tpl
assert not re.search("[–—]", out)
open(os.path.join(os.path.dirname(HERE), "index.html"), "w").write(out)
print("index.html", len(out), "bytes", facts)
