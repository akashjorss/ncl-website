"""Build ../index.html (neuralcontinuitylabs.com/keplerbench) from template.html.

The page is an article on KeplerBench. Its argument, terms and numbers are those of the poster shown at the
NeurIPS 2026 Sim2Science workshop (printed 11 Dec 2026).
  data/results.json   the results table as printed on the poster
  ../results.svg      the poster's results figure; its labels give the counts per kind of world
  ../hero.svg         the poster's figure of Mars seen from Earth and from the Sun (shown without JavaScript)
  data/per_world.json the error of every method on every test world, exported from kepler-test at the commit
                      of the printed poster (8eb6095); the interactive results figure draws these
  data/orbits.json    modern orbits of Earth and Mars and the dates of Tycho's observations, for the viewpoint figure
Every number in the running text is a {{token}} filled from these files or from the keplerbench repository's
committed pilot results (version 0.3.1), and every statement made in words about the results is asserted below.
The synthetic world figure integrates one world in the page with the equations of keplerbench/synthetic.py.
The other files in data/ and forecast*.py belong to the first explainer version of the page and are not used.
Run: python3 build.py
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.dirname(HERE)
KB = os.path.expanduser("~/NCL/keplerbench")
load = lambda *p: json.load(open(os.path.join(*p)))

res = load(HERE, "data", "results.json")
TAU = res["discovered_below_arcmin"]
rows = {r["label"]: r for r in res["rows"]}
order = [r["label"] for r in res["rows"]]

# the Tycho's Mars column is the pilot's held-out median error for the methods the two share
pilot = {r["model"]: r for r in load(KB, "experiments/pilot/results_summary.json")["headline"]["table"]}
t2 = open(os.path.join(KB, "experiments/pilot/TABLE2.md")).read()
aif = float(next(l for l in t2.splitlines() if l.startswith("| Symbolic regression")).strip("|").split("|")[4].split()[0])
SHARED = {"Kepler ellipse": pilot["kepler6"]["held_out_medae"], "Gaussian process": pilot["gp_quasiperiodic"]["held_out_medae"],
          "Epicycles": pilot["epicycle_K25_saturated"]["held_out_medae"], "Training mean": pilot["control_mean"]["held_out_medae"],
          "AI Feynman": aif}
for label, v in SHARED.items():
    assert abs(rows[label]["tycho_value"] - v) < 0.01, (label, rows[label]["tycho_value"], v)

# counts per kind of world, read from the labels of the printed figure (inverse-square panel, then counterfactual)
frac = [(int(a), int(b)) for a, b in re.findall(r">(\d+)/(\d+)<", open(os.path.join(PAGE, "results.svg")).read())]
assert len(frac) == 2 * len(order), len(frac)
inv = dict(zip(order, frac[:len(order)]))
cf = dict(zip(order, frac[len(order):]))
for label, r in rows.items():
    mars = 1 if r["tycho_value"] < TAU else 0
    assert inv[label][0] + cf[label][0] + mars == r["found"], label
    assert inv[label][1] + cf[label][1] + 1 == r["n"], label

num = lambda s: float(s.replace(",", ""))
kind = lambda k: [r for r in res["rows"] if r["kind"] == k]
N = rows["Force law fit"]["n"]
LLM_N = rows["Claude Opus 5.5"]["n"]

# statements made in words in the template
assert all(r["n"] == N for r in res["rows"] if r["kind"] != "llm") and N == 101
assert all(r["n"] == LLM_N for r in kind("llm"))
assert inv["Kepler ellipse"][1] == cf["Kepler ellipse"][1] == 50
assert cf["Kepler ellipse"][0] == 0 and rows["Kepler ellipse"]["tycho_value"] < TAU                 # "and on Tycho's Mars, but in none of the counterfactual worlds"
assert all(r["found"] == 0 and 100 <= num(r["median"]) < 1000 for r in kind("nn")) and len(kind("nn")) == 4   # "in the hundreds of arcmin"
assert rows["Epicycles"]["found"] == 0 and rows["AI Feynman"]["found"] == 0 and rows["Qwen3.5 9B"]["found"] == 0
for best in ("Claude Opus 5.5", "GPT-6.2 Sol"):                                                     # "in all 11, including the 5 counterfactual worlds"
    assert rows[best]["found"] == rows[best]["n"] and cf[best][0] == cf[best][1]
assert not any(r["found"] == r["n"] for r in kind("llm") if r["label"] not in ("Claude Opus 5.5", "GPT-6.2 Sol"))

TOK = {
    "tau": TAU, "n_methods": len(order), "n_worlds": N, "inv_n": inv["Kepler ellipse"][1],
    "force.found": rows["Force law fit"]["found"], "ellipse.inv": inv["Kepler ellipse"][0],
    "gp.train": "%.1f" % pilot["gp_quasiperiodic"]["in_sample_medae"], "gp.test": rows["Gaussian process"]["tycho"],
    "gp.found": rows["Gaussian process"]["found"],
    "llm_n": LLM_N, "llm_cf_n": cf["Claude Opus 5.5"][1],
    "sonnet.found": rows["Claude Sonnet 5.5"]["found"], "haiku.found": rows["Claude Haiku 5.5"]["found"],
}

# data for the interactive figures
sig3 = lambda v: float("%.3g" % v)
FAM = {"inv": "inverse-square", "cf": "hidden-exponent"}
per_world = load(HERE, "data", "per_world.json")
fig_rows = []
for label in order:
    row = {"label": label, "kind": rows[label]["kind"], "tycho": rows[label]["tycho"]}
    for key, fam in FAM.items():
        vals = per_world[label][fam]
        row[key] = [sig3(v) for _, v in vals if v is not None]
        row["n_" + key] = len(vals)
        want = (inv if key == "inv" else cf)[label]
        assert (sum(v < TAU for v in row[key]), len(vals)) == want, (label, key, want)   # the page's dots give the printed counts
    fig_rows.append(row)
orb = load(HERE, "data", "orbits.json")
last = int(round((2304000 - orb["jd0"]) / orb["step"]))          # 1580 to 1596
r3 = lambda a: [[round(x, 3), round(y, 3)] for x, y, *_ in a[:last + 1]]
obs = [round((j - orb["jd0"]) / orb["step"], 2) for j in orb["obs_jd"]]
WORLD = {"mu": 1.0, "R": 1.4, "e": 0.25, "ph": 0.4, "Ro": 1.0, "pho": 0.0, "T": 40.0, "n": 480, "sub": 12, "train": 0.7,
         "pmin": 1.8, "pmax": 2.2}
DATA = {"tau": TAU, "rows": fig_rows, "world": WORLD,
        "orbits": {"step": orb["step"], "mars": r3(orb["mars"]), "earth": r3(orb["earth"]), "obs": [f for f in obs if 0 <= f <= last]}}
TOK.update({"world.pmin": WORLD["pmin"], "world.pmax": WORLD["pmax"]})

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
used = set(re.findall(r"\{\{([^}]+)\}\}", tpl))
assert used == set(TOK), (used ^ set(TOK))
out = re.sub(r"\{\{([^}]+)\}\}", lambda m: str(TOK[m.group(1)]), tpl)
out = out.replace("<!--__RESULTS__-->", "\n          ".join(cells))
assert out.count("<!--__DATA__-->") == 1
blob = json.dumps(DATA, separators=(",", ":"))
assert "</" not in blob
out = out.replace("<!--__DATA__-->", '<script type="application/json" id="kb-data">' + blob + "</script>")
assert not re.search("[–—]", out) and "{{" not in out
for f in ("hero.svg", "results.svg", "og.png"):
    assert os.path.exists(os.path.join(PAGE, f)), f
open(os.path.join(PAGE, "index.html"), "w").write(out)
print("index.html", len(out), "bytes,", len(cells), "rows;", {k: TOK[k] for k in sorted(TOK)})
