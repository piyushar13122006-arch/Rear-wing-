"""
Generate every figure in plots/ from the CSVs in data/.

Run from the repository root:
    python src/plot_results.py

Produces all eight figures. The lap-time and marginal-rate plots require
the vehicle-model gradients defined in CONFIG below; the aerodynamic
plots need only the sweep CSV.
"""

import csv
from pathlib import Path

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    raise SystemExit("matplotlib is required:  pip install matplotlib")


# ---------------------------------------------------------------- CONFIG

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PLOTS = ROOT / "plots"

MAIN = DATA / "sweep_10.84ms.csv"        # main sweep
COMP_VEL = DATA / "sweep_15ms.csv"       # velocity comparison
COMP_TURB = DATA / "sweep_10.84ms_SST.csv"   # turbulence model comparison

REF_AREA = 0.343        # m^2, half model

# Local gradients of the reference vehicle lap-time model, taken at its
# baseline entry. Units: seconds per unit S*C.
DT_DSCL = -0.4898
DT_DSCD = 0.8449
BREAK_EVEN = abs(DT_DSCD / DT_DSCL)

# Assumed installation scaling factors, from comparing the isolated 0 deg
# result against the reference installed figures. See README.
INSTALLED_SCL = 1.061156556
INSTALLED_SCD = 0.519277279

ELEMENTS = ["E1", "E2", "E3", "E4", "ENDPLATE"]

XLABEL = "Angle relative to as-supplied CAD (deg)"


# ------------------------------------------------------------------ IO

def load(path):
    """Read a sweep CSV into a list of dicts, sorted by angle."""
    if not path.exists():
        return None
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows.append({k.strip(): float(v) for k, v in r.items() if v != ""})
    return sorted(rows, key=lambda r: r["angle_deg"])


def scl_scd(row):
    """Full-wing S*C from a half-model row."""
    return 2 * abs(row["LIFT"]) * REF_AREA, 2 * row["DRAG"] * REF_AREA


def finish(fig, ax, ylabel, title, name, invert=False, legend=False):
    ax.set_xlabel(XLABEL, labelpad=8)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.axvline(0, color="grey", lw=0.8, alpha=0.5)
    if invert:
        ax.invert_yaxis()
    if legend:
        ax.legend(fontsize=9)
    PLOTS.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(PLOTS / name, dpi=150)
    plt.close(fig)
    print("  wrote", name)


# --------------------------------------------------------------- PLOTS

def plot_polar(main):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot([r["angle_deg"] for r in main], [r["LIFT"] for r in main],
            "o-", color="#1f4e79", lw=2, ms=6)
    finish(fig, ax, "$C_L$",
           "Lift coefficient vs angle  (isolated wing, 10.84 m/s)",
           "01_polar.png", invert=True)


def plot_drag(main):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot([r["angle_deg"] for r in main], [r["DRAG"] for r in main],
            "s-", color="#a03020", lw=2, ms=6)
    finish(fig, ax, "$C_D$", "Drag coefficient vs angle", "02_drag.png")


def plot_efficiency(main):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot([r["angle_deg"] for r in main],
            [abs(r["LIFT"] / r["DRAG"]) for r in main],
            "^-", color="#2e6b34", lw=2, ms=6)
    finish(fig, ax, "$|C_L|/C_D$", "Aerodynamic efficiency vs angle",
           "03_efficiency.png")


def plot_by_element(main, quantity, name, title, invert):
    fig, ax = plt.subplots(figsize=(7.5, 5))
    marker = "o-" if quantity == "LIFT" else "s-"
    for e in ELEMENTS:
        col = f"{quantity} {e}"
        if col not in main[0]:
            continue
        ax.plot([r["angle_deg"] for r in main], [r[col] for r in main],
                marker, lw=1.8, ms=5, label=e)
    if quantity == "DRAG":
        ax.axhline(0, color="grey", lw=0.8)
    finish(fig, ax, f"$C_{{{'L' if quantity == 'LIFT' else 'D'}}}$ contribution",
           title, name, invert=invert, legend=True)


def plot_lap_time(main):
    base = next(r for r in main if r["angle_deg"] == 0)
    s0, d0 = scl_scd(base)
    kl, kd = INSTALLED_SCL / s0, INSTALLED_SCD / d0

    ang = [r["angle_deg"] for r in main]
    raw, scaled = [], []
    for r in main:
        s, d = scl_scd(r)
        raw.append(DT_DSCL * (s - s0) + DT_DSCD * (d - d0))
        scaled.append(DT_DSCL * (s - s0) * kl + DT_DSCD * (d - d0) * kd)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(ang, raw, "o--", color="#999", lw=1.5, ms=5, label="isolated deltas")
    ax.plot(ang, scaled, "o-", color="#8a2f2f", lw=2.2, ms=6,
            label="with assumed installation scaling")
    ax.axhline(0, color="grey", lw=1)
    ax.fill_between(ang, scaled, 0, where=[v < 0 for v in scaled],
                    color="#2e6b34", alpha=0.12)
    ax.fill_between(ang, scaled, 0, where=[v > 0 for v in scaled],
                    color="#8a2f2f", alpha=0.10)

    pk = min(range(len(main)), key=lambda i: main[i]["LIFT"])
    ax.annotate("peak downforce", xy=(ang[pk], scaled[pk]),
                xytext=(ang[pk] + 1, scaled[pk] + 0.02), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#444"))
    op = min(range(len(scaled)), key=lambda i: scaled[i])
    ax.annotate("lap-time optimum", xy=(ang[op], scaled[op]),
                xytext=(ang[op] - 2, scaled[op] - 0.025), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#444"))

    ax.set_ylabel("Lap time delta (s)")
    finish(fig, ax, "Lap time delta (s)",
           "Predicted lap time effect\n(reference vehicle model; green = faster)",
           "06_lap_time.png", legend=True)


def plot_marginal(main):
    """
    Marginal exchange rate, computed with the same assumed installation
    scaling used in the lap-time plot. Comparing an unscaled CFD ratio
    against a break-even derived from installed data would be inconsistent.
    """
    base = next(r for r in main if r["angle_deg"] == 0)
    s0, d0 = scl_scd(base)
    kl, kd = INSTALLED_SCL / s0, INSTALLED_SCD / d0

    mids, ratios = [], []
    for a, b in zip(main[:-1], main[1:]):
        s1, d1 = scl_scd(a)
        s2, d2 = scl_scd(b)
        if d2 - d1 <= 0:          # ratio undefined once drag stops rising
            continue
        mids.append((a["angle_deg"] + b["angle_deg"]) / 2)
        ratios.append((kl * (s2 - s1)) / (kd * (d2 - d1)))

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(mids, ratios, "o-", color="#1f4e79", lw=2, ms=7,
            label="marginal $\\Delta SCL/\\Delta SCD$")
    ax.axhline(BREAK_EVEN, color="#8a2f2f", lw=2, ls="--",
               label=f"break-even {BREAK_EVEN:.3f}")
    ax.fill_between([-24, 10], BREAK_EVEN, 2.6, color="#2e6b34", alpha=0.07)
    ax.fill_between([-24, 10], -1.6, BREAK_EVEN, color="#8a2f2f", alpha=0.06)
    ax.text(2, 2.15, "adding angle pays", color="#2e6b34",
            fontsize=10, weight="bold", ha="center")
    ax.text(2, 0.4, "adding angle costs time", color="#8a2f2f",
            fontsize=10, weight="bold", ha="center")
    ax.set_xlim(-24, 10)
    ax.set_ylim(-1.6, 2.6)   # low enough to show the negative interval
    finish(fig, ax, "Marginal $\\Delta SCL / \\Delta SCD$",
           "Marginal exchange rate vs lap-time break-even\n(with assumed installation scaling)",
           "07_marginal_rate.png", legend=True)


def plot_sensitivity(main, vel, turb):
    if vel is None and turb is None:
        print("  skipping 08 (comparison CSVs not found)")
        return

    m = {r["angle_deg"]: r for r in main}
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))

    if vel:
        v = {r["angle_deg"]: r for r in vel}
        xs = sorted(set(v) & set(m))
        ax1.plot(xs, [(m[x]["LIFT"] - v[x]["LIFT"]) / abs(v[x]["LIFT"]) * 100
                      for x in xs],
                 "o-", color="#1f4e79", lw=2)
    ax1.axhline(0, color="grey", lw=0.8)
    ax1.set_ylim(-3, 3)
    ax1.set_title("Reynolds-number sensitivity\n15.0 vs 10.84 m/s")
    ax1.set_ylabel("$\\Delta C_L$ (%)")
    ax1.set_xlabel("Angle (deg)")
    ax1.grid(alpha=0.3)

    if turb:
        s = {r["angle_deg"]: r for r in turb}
        xs = sorted(set(s) & set(m))
        ax2.plot(xs, [(s[x]["LIFT"] - m[x]["LIFT"]) / abs(m[x]["LIFT"]) * 100
                      for x in xs],
                 "s-", color="#a03020", lw=2, ms=7)
    ax2.axhline(0, color="grey", lw=0.8)
    ax2.set_ylim(-3, 3)
    ax2.set_title("Turbulence-model sensitivity\n"
                  "Spalart-Allmaras vs k-$\\omega$ SST")
    ax2.set_xlabel("Angle (deg)")
    ax2.grid(alpha=0.3)

    PLOTS.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(PLOTS / "08_sensitivity.png", dpi=150)
    plt.close(fig)
    print("  wrote 08_sensitivity.png")


# ---------------------------------------------------------------- MAIN

def main():
    main_sweep = load(MAIN)
    if main_sweep is None:
        raise SystemExit(f"Cannot find {MAIN}")

    print(f"\nLoaded {len(main_sweep)} angles from {MAIN.name}")
    print("Writing plots:")

    plot_polar(main_sweep)
    plot_drag(main_sweep)
    plot_efficiency(main_sweep)
    plot_by_element(main_sweep, "LIFT", "04_lift_by_element.png",
                    "Lift by element  (observed maxima span at least 27$\\degree$)",
                    invert=True)
    plot_by_element(main_sweep, "DRAG", "05_drag_by_element.png",
                    "Drag by element  (E1 negative = forward streamwise contribution)", invert=False)
    plot_lap_time(main_sweep)
    plot_marginal(main_sweep)
    plot_sensitivity(main_sweep, load(COMP_VEL), load(COMP_TURB))

    # summary table
    print()
    print(f"{'Angle':>7}  {'CL':>9}  {'CD':>9}  {'|L|/D':>7}")
    print("-" * 38)
    for r in main_sweep:
        print(f"{r['angle_deg']:>+7.1f}  {r['LIFT']:>9.4f}  "
              f"{r['DRAG']:>9.4f}  {abs(r['LIFT'] / r['DRAG']):>7.2f}")
    print()


if __name__ == "__main__":
    main()
