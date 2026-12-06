"""Build ../index.html (neuralcontinuitylabs.com/keplerbench) from template.html, inlining every
number and curve from the keplerbench repository's committed result files. Run: python3 build.py"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.expanduser("~/NCL/keplerbench")  # the public code repo with the result files
DATA = os.path.join(HERE, "data")  # modern-orbit Mars/Earth paths and synthetic sky tracks

def load(*p):
    return json.load(open(os.path.join(*p)))

pilot = load(KB, "experiments/pilot/results_summary.json")
transfer = load(KB, "experiments/synthetic_demo/transfer_results.json")
rollout = load(KB, "experiments/synthetic_demo/rollout_results.json")
expo = load(KB, "experiments/synthetic_demo/exponent_recovery.json")
orbits = load(DATA, "orbits.json")
fig = load(DATA, "synthetic_tracks.json")

# Table 2: six rows from the headline table, AI Feynman row parsed from the regenerated TABLE2.md
names = {
    "modern_unfitted": ("Oracle (true orbit, no fitting)", "reference"),
    "kepler6": ("Ellipse fitted to Tycho (Keplerian)", "law"),
    "epicycle_K25_saturated": ("Ptolemaic epicycles (25 terms)", "flexible"),
    "gp_quasiperiodic": ("Flexible curve fit (Gaussian process)", "flexible"),
    "control_mean": ("Constant (training mean)", "control"),
}
rows = {r["model"]: r for r in pilot["headline"]["table"]}
table = []
for key, (label, kind) in names.items():
    r = rows[key]
    table.append(dict(label=label, kind=kind, dof=round(r["effective_dof"]),
                      ins=r["in_sample_medae"], ins_ci=r["in_sample_ci95"],
                      out=r["held_out_medae"], out_ci=r["held_out_ci95"]))
t2 = open(os.path.join(KB, "experiments/pilot/TABLE2.md")).read()
def md_row(label):
    line = next(l for l in t2.splitlines() if l.startswith("| " + label))
    cells = [c.strip() for c in line.strip("|").split("|")]
    def num(s):
        m = re.match(r"([\d.]+) \[([\d.]+), ([\d.]+)\]", s)
        return float(m.group(1)), [float(m.group(2)), float(m.group(3))]
    return cells, num(cells[3]), num(cells[4])
for label, kind in (("Sine-wave fit (ridge)", "control"), ("Symbolic regression (AI Feynman)", "control")):
    cells, (i, ici), (o, oci) = md_row(label)
    table.append(dict(label=label, kind=kind, dof=None if cells[2] == "--" else int(cells[2]),
                      ins=i, ins_ci=ici, out=o, out_ci=oci))
# cross-check every row against TABLE2.md as printed
for row in table:
    _, (i, _), (o, _) = md_row(row["label"])
    assert abs(round(row["ins"], 2) - i) < 1e-9 and abs(round(row["out"], 2) - o) < 1e-9, row["label"]
order = ["Oracle", "Ellipse", "Ptolemaic", "Flexible", "Sine", "Symbolic", "Constant"]
table.sort(key=lambda r: next(i for i, p in enumerate(order) if r["label"].startswith(p)))

d = pilot["data"]
facts = dict(raw=d["n_raw_rows"], epochs=d["n_epochs"], train=d["n_train"], test=d["n_test"],
             dates=len(orbits["obs_jd"]), split=d["split_year"])
assert facts["epochs"] == 340 and facts["dates"] == 217

def curves(fam):
    return {k: dict(k=v["k_values"], mean=[round(x, 2) for x in v["mean_curve_arcminutes"]])
            for k, v in transfer[fam].items() if isinstance(v, dict) and "k_values" in v}

import statistics
w0 = rollout["worlds"]
data = dict(
    table=table, facts=facts,
    orbits=dict(jd0=orbits["jd0"], step=orbits["step"], mars=orbits["mars"], earth=orbits["earth"],
                obs=orbits["obs_jd"]),
    transfer=dict(inv=curves("inverse_square"), hid=curves("hidden_exponent"), worlds=len(transfer["inverse_square"]["shared_law"]["worlds"])),
    expo_median_abs=statistics.median(x["abs_error"] for x in expo["worlds"]),
    rollout=fig["rollout"],
    rollout_worlds=len(w0),
    counterfactual=fig["counterfactual"],
)
AFFILIATION = '<a href="https://neuralcontinuitylabs.com/">Neural Continuity Labs</a>, Inria-Saclay'
tpl = open(os.path.join(HERE, "template.html")).read().replace("__AFFILIATION__", AFFILIATION)
out = tpl.replace("/*__DATA__*/", "window.KB=" + json.dumps(data, separators=(",", ":")) + ";")
open(os.path.join(os.path.dirname(HERE), "index.html"), "w").write(out)
print("index.html", len(out), "bytes; facts", facts, "; expo", data["expo_median_abs"])
