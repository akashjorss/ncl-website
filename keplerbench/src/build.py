"""Build ../index.html (neuralcontinuitylabs.com/keplerbench) from template.html.

The page is the web version of the KeplerBench poster (NeurIPS 2026 Sim2Science workshop, 11 Dec 2026).
  data/results.json   the results table as printed on the poster
  ../hero.svg         the poster's figure of Mars seen from Earth and from the Sun
  ../results.svg      the poster's results figure
The Tycho's Mars column is checked against the keplerbench repository's committed pilot results
(version 0.3.1) for the methods the two share. The other files in data/ and forecast*.py belong to the
earlier explainer version of the page and are not used. Run: python3 build.py
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.expanduser("~/NCL/keplerbench")
load = lambda *p: json.load(open(os.path.join(*p)))

res = load(HERE, "data", "results.json")
TAU = res["discovered_below_arcmin"]

# the poster's Tycho column is the pilot's held-out median error
pilot = {r["model"]: r["held_out_medae"] for r in load(KB, "experiments/pilot/results_summary.json")["headline"]["table"]}
t2 = open(os.path.join(KB, "experiments/pilot/TABLE2.md")).read()
aif = float(next(l for l in t2.splitlines() if l.startswith("| Symbolic regression")).strip("|").split("|")[4].split()[0])
SHARED = {"Kepler ellipse": pilot["kepler6"], "Gaussian process": pilot["gp_quasiperiodic"],
          "Epicycles": pilot["epicycle_K25_saturated"], "Training mean": pilot["control_mean"], "AI Feynman": aif}
rows = {r["label"]: r for r in res["rows"]}
for label, v in SHARED.items():
    assert abs(rows[label]["tycho_value"] - v) < 0.01, (label, rows[label]["tycho_value"], v)

DOT = {"law": "law", "llm": "llm", "nn": "nn"}
cells = []
for r in res["rows"]:
    ok_t = " ok" if r["tycho_value"] < TAU else ""
    ok_f = " ok" if r["found"] else ""
    cells.append('<tr class="%s"><td style="--c:var(--k-%s)">%s</td><td class="n%s">%s</td><td class="n%s">%d/%d</td>'
                 '<td class="n">%s</td><td class="n">%s</td><td class="n">%s</td></tr>'
                 % (r["kind"], DOT.get(r["kind"], "fit"), r["label"], ok_t, r["tycho"], ok_f, r["found"], r["n"],
                    r["median"], r["flops"], r["tokens"]))

tpl = open(os.path.join(HERE, "template.html")).read()
assert tpl.count("<!--__RESULTS__-->") == 1
out = tpl.replace("<!--__RESULTS__-->", "\n          ".join(cells))
assert not re.search("[\u2013\u2014]", out)
for f in ("hero.svg", "results.svg", "og.png"):
    assert os.path.exists(os.path.join(os.path.dirname(HERE), f)), f
open(os.path.join(os.path.dirname(HERE), "index.html"), "w").write(out)
print("index.html", len(out), "bytes,", len(cells), "rows")
