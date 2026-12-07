"""Plotting helpers for SCA13_MNTB_35C_model_search.ipynb.

Only drawing lives here: every number is computed in the notebook and passed in.
"""
import numpy as np
import matplotlib.pyplot as plt

# experiment = dark grey; models in a fixed categorical order (colour-blind-safe palette)
COL = {"REF": "#4d4d4d", "report-12": "#f47230", "run C": "#257de0", "extra": "#00b894", "extra2": "#f2a600"}
# REF3 Fig. 7 colours (grey WT, black KO, red + TEA), used where the model mimics that figure
R3C = {"WT": "#a6a6a6", "KO": "#191919", "KO33": "#8b1a1a", "TEA": "#d62020"}


def style():
    plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e6e6", "axes.axisbelow": True, "axes.edgecolor": "#999999",
                         "xtick.color": "#666666", "ytick.color": "#666666", "lines.linewidth": 2, "font.size": 10,
                         "legend.frameon": False})


def scalebar(ax, x, y, dx, dy, lx, ly):
    ax.plot([x, x + dx], [y, y], color="#191919", lw=1.2)
    ax.plot([x, x], [y, y + dy], color="#191919", lw=1.2)
    ax.text(x + dx / 2, y - .04 * np.ptp(ax.get_ylim()), lx, ha="center", va="top", fontsize=8)
    ax.text(x - .01 * np.ptp(ax.get_xlim()), y + dy / 2, ly, ha="right", va="center", fontsize=8)


def _title(ax, s, size=10):
    ax.set_title(s, loc="left", fontweight="bold", fontsize=size)


def zscore_plot(z, labels, n_fit):
    """z: {model: [z per measure]}; labels: measure names; the first n_fit were fitted."""
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    y = np.arange(len(labels))[::-1]
    ax.axvspan(-1, 1, color="#ededed", zorder=0); ax.axvline(0, color="#999999", lw=1)
    for j, (n, zz) in enumerate(z.items()):
        ax.plot(np.clip(zz, -6, 9), y + (.15 if j == 0 else -.15), "o", ms=8, color=COL[n], label=n, mec="white", mew=1.5)
    ax.axhline(y[n_fit - 1] - .5, color="#999999", lw=1, ls=":")
    ax.text(8.9, y[n_fit - 1] - .75, "validation (not fitted)", ha="right", va="top", color="#666666", fontsize=9)
    ax.set_yticks(y, labels); ax.set_xlim(-6.5, 9.5); ax.grid(axis="y", visible=False)
    ax.set_xlabel("z-score vs REF3 (clipped at −6 / +9)"); ax.legend(loc="upper right")
    _title(ax, "WT neuron at 35 °C against REF3", 11); plt.tight_layout(); plt.show()


def currents_fig7(families, Vgrid, iv, bars):
    """REF3 Fig. 7 layout.
    families: {genotype: [(t, I nA) per step]}; iv: {"WT", "TEA", "Kv3.1 KO", "Kv3.3 KO": I (nA) at Vgrid};
    bars: dict(cats, ref=[(mean, sd)], models={name: [nA]})."""
    fig = plt.figure(figsize=(11, 7.5)); gs = fig.add_gridspec(2, 3, hspace=.5, wspace=.35)
    ax = fig.add_subplot(gs[0, 0]); off = 0
    for (name, tr), c in zip(families.items(), [R3C["WT"], R3C["KO"], R3C["KO33"]]):
        for t, I in tr: ax.plot(t, I - off, color=c, lw=.6)
        ax.text(208, -off + 3, name, color=c, va="center", fontsize=8, fontweight="bold"); off += 16
    ax.axis("off"); ax.set_xlim(-5, 260); ax.set_ylim(-36, 15); scalebar(ax, 175, -35, 25, 5, "25 ms", "5 nA")
    _title(ax, "A  current families")
    for gi, ko in enumerate(["Kv3.1 KO", "Kv3.3 KO"]):
        ax = fig.add_subplot(gs[0, 1 + gi])
        ax.plot(Vgrid, iv["WT"], "-o", color=R3C["WT"], ms=4, lw=1.5, label="WT")
        ax.plot(Vgrid, iv[ko], "-^", color=R3C["KO"], ms=4, lw=1.5, label=ko)
        ax.plot(Vgrid, iv["TEA"], "-^", color=R3C["TEA"], ms=4, lw=1.5, label=ko + " + TEA")
        ax.axhline(0, color="#191919", lw=.8); ax.axvline(0, color="#191919", lw=.8); ax.grid(False)
        ax.set_xlim(-100, 50); ax.set_ylim(-3, 25); ax.set_xlabel("Vm (mV)"); ax.set_ylabel("I (nA)"); ax.legend(fontsize=7)
        _title(ax, f"{'BC'[gi]}  I/V, {ko}")
    ax = fig.add_subplot(gs[1, :2]); x = np.arange(len(bars["cats"])); w = .27
    ax.bar(x - w, [r[0] for r in bars["ref"]], w * .9, yerr=[r[1] for r in bars["ref"]], color=COL["REF"], capsize=3,
           label="REF3 mean ± SD")
    for j, (n, v) in enumerate(bars["models"].items()):
        b = ax.bar(x + j * w, v, w * .9, color=COL[n], label=n); ax.bar_label(b, fmt="%.1f", fontsize=8, padding=2)
    ax.set_xticks(x, bars["cats"]); ax.set_ylabel("current at +10 mV (nA)"); ax.legend(fontsize=8, loc="upper right")
    _title(ax, "D  current at +10 mV: REF3 vs both models"); plt.show()


def ap_fig6(aps, labels, ref_hw=(.31, .43, .44), ref_sd=(.08, .09, .09)):
    """aps: {model: [(t from peak, V, measures) or None per genotype]}; labels: genotype names (first 3 = WT, KOs)."""
    fig, axs = plt.subplots(1, len(aps) + 1, figsize=(13, 3.8), gridspec_kw={"width_ratios": [1.3] * len(aps) + [1]})
    for ax, (n, rows) in zip(axs, aps.items()):
        for i, (r, lab) in enumerate(zip(rows, labels)):
            if r is None:
                ax.text(i * 1.8, -30, f"{lab}\nno AP\n(up to 4 nA)", ha="center", fontsize=8); continue
            t, V, m = r; sel = (t > -.5) & (t < 1.)
            ax.plot(t[sel] + i * 1.8, V[sel], color="#191919" if i < 3 else COL["REF"], lw=1.2)
            ax.hlines(-60 + m["amp"] / 2, i * 1.8 - m["hw"] / 2 - .05, i * 1.8 + m["hw"] / 2 + .05, color="#999999", lw=1)
            ax.text(i * 1.8, -72, f"{lab}\n{m['hw']:.2f} ms", ha="center", va="top", fontsize=8)
        ax.axis("off"); ax.set_xlim(-1.2, 6.4); ax.set_ylim(-82, 25); scalebar(ax, -1.1, 0, .4, 10, "0.4 ms", "10 mV")
        _title(ax, f"{n} neuron", 11)
    ax = axs[-1]; x = np.arange(3); w = .27
    ax.bar(x - w, ref_hw, w * .9, yerr=ref_sd, color=COL["REF"], capsize=3, label="REF3 mean ± SD")
    for j, (n, rows) in enumerate(aps.items()):
        v = [rows[i][2]["hw"] for i in range(3)]
        b = ax.bar(x + j * w, v, w * .9, color=COL[n], label=n)
        ax.bar_label(b, labels=[f"{v[0]:.2f}"] + [f"×{vv / v[0]:.2f}" for vv in v[1:]], fontsize=7.5, padding=2)
    ax.set_xticks(x, labels[:3]); ax.set_ylim(0, .7); ax.set_ylabel("half-width (ms)"); ax.legend(fontsize=7.5, loc="upper left")
    _title(ax, "half-width (REF3 KO/WT ×1.39 / ×1.42)", 9); plt.tight_layout(); plt.show()


def ko_cap(scales, curves, mech, ref_points):
    """curves: {variant: hw ratio per Kv3 scale}; mech: {mechanism: (Kv3 current ratio, hw ratio)};
    ref_points: [(current ratio, hw ratio, label)] for the REF3 knockouts."""
    vcol = [COL["run C"], COL["extra"], COL["report-12"]]
    fig, axs = plt.subplots(1, 2, figsize=(11.5, 4.2))
    ax = axs[0]; ax.axhspan(1.39, 1.42, color="#d9d9d9", zorder=0)
    ax.text(.97, 1.43, "REF3 KO ×1.39–1.42", ha="right", va="bottom", fontsize=8, transform=ax.get_yaxis_transform())
    for (n, r), c in zip(curves.items(), vcol):
        ax.plot(scales, r, "-o", color=c, label=n, ms=6, mec="white")
    ax.axvline(.5, color="#999999", lw=1, ls=":"); ax.invert_xaxis()
    ax.set_xlabel("Kv3 left (fraction of WT; 0.5 = naive KO, 0 = TEA)"); ax.set_ylabel("half-width / WT")
    ax.legend(fontsize=8, loc="upper left"); _title(ax, "(a) widening as Kv3 is removed", 11)
    ax = axs[1]
    for (k, (xc, yr)), c in zip(mech.items(), [COL["report-12"], COL["run C"], COL["extra"]]):
        ax.plot(xc, yr, "-o", color=c, label=k, ms=6, mec="white")
    ax.plot([p[0] for p in ref_points], [p[1] for p in ref_points], "*", ms=14, color=COL["REF"], mec="white",
            label="REF3 knockouts")
    for xx, yy, lab in ref_points:
        ax.annotate(lab, (xx, yy), xytext=(-4, 7), textcoords="offset points", ha="right", fontsize=8)
    ax.set_xlim(.2, 1.2); ax.set_xlabel("Kv3 current at +10 mV (fraction of WT)"); ax.set_ylabel("half-width / WT")
    ax.legend(fontsize=8, loc="lower left"); _title(ax, "(b) KO as gating change vs fewer channels", 11)
    plt.tight_layout(); plt.show()


def ref4_fig(target, ratios, traces):
    """target: {measure: REF4 ratio}; ratios: DataFrame (scenarios x measures, WT excluded);
    traces: {scenario: (t from peak, V, measures)} including WT."""
    labels = {"hw": "Half-width", "min_dvdt": "Repolarization\n(min dV/dt)", "max_dvdt": "Upstroke\n(max dV/dt)",
              "R_in": "R_in", "tau_m": "τ_m"}
    keys = list(target); x = np.arange(len(keys)); w = .2
    cols = [COL["extra2"], COL["extra"], COL["run C"]]
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.2), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axs[0]
    b = ax.bar(x - 1.5 * w, [target[k] for k in keys], w * .92, color=COL["REF"], label="REF4 HOM / WT")
    ax.bar_label(b, fmt="%.2f", fontsize=8, padding=2)
    for j, (n, c) in enumerate(zip(ratios.index, cols)):
        bb = ax.bar(x + (j - .5) * w, ratios.loc[n, keys], w * .92, color=c, label=n)
        if j == len(ratios) - 1: ax.bar_label(bb, fmt="%.2f", fontsize=8, padding=2)
    ax.axhline(1, color="#191919", lw=1); ax.set_ylim(0, 1.45); ax.set_ylabel("R420H / WT")
    ax.set_xticks(x, [labels[k] for k in keys]); ax.legend(fontsize=8, ncol=2)
    _title(ax, "REF4 ratios vs model scenarios (run C, 35 °C)", 11)
    ax = axs[1]
    for (n, (t, V, m)), c in zip(traces.items(), [COL["REF"]] + cols):
        ax.plot(t, V, color=c, label=f"{n} ({m['hw']:.2f} ms)")
    ax.set_xlim(-.8, 1.6); ax.set_ylim(-80, 20); ax.set_xlabel("time from peak (ms)"); ax.set_ylabel("V (mV)")
    ax.legend(fontsize=7.5); _title(ax, "AP shape", 11); plt.tight_layout(); plt.show()


def macica_delays(delays, freqs, conditions, model_name):
    """delays: [ {freq: delay per pulse (NaN = failure)} per condition ] -- Macica Fig. 9a layout."""
    fig = plt.figure(figsize=(10, 7)); gs = fig.add_gridspec(len(freqs), len(conditions), hspace=.6, wspace=.25)
    for c, (d, lab) in enumerate(zip(delays, conditions)):
        for r, f in enumerate(freqs):
            ax = fig.add_subplot(gs[r, c]); y = d[f]; k = np.arange(1, len(y) + 1); fl = np.isnan(y)
            ax.plot(k, y, ".", ms=3, color="#191919")
            ax.plot(k[fl], np.full(fl.sum(), .12), "^", ms=3.5, color=COL["report-12"])
            ax.set_ylim(0, 1.5); ax.set_xlim(0, 42); ax.grid(False); ax.tick_params(labelsize=7)
            ax.text(41, 1.35, f"{f} Hz" + (f"  ({fl.sum()} fail.)" if fl.sum() else ""), ha="right", va="top", fontsize=8)
            if r == 0: _title(ax, f"{model_name}: {lab}", 9)
            if c == 0: ax.set_ylabel("delay (ms)", fontsize=8)
            if r == len(freqs) - 1: ax.set_xlabel("stimulus number", fontsize=8)
    plt.show()


def macica_failures(freqs, fail, ref_freqs, ref_fail):
    """fail: {model: (control {f: n}, PMA {f: n})}."""
    fig, axs = plt.subplots(1, len(fail), figsize=(12, 3.6), sharey=True)
    for ax, (n, (fc, fp)) in zip(axs, fail.items()):
        ax.plot(freqs, [fc[f] for f in freqs], "-", color=COL[n], label="control")
        ax.plot(freqs, [fp[f] for f in freqs], "--", color=COL[n], label="PMA (Kv3 −1/3)")
        ax.plot(ref_freqs, ref_fail, "*", ms=13, color=COL["REF"], mec="white", label="Macica model, control")
        ff = next((f for f in freqs if fc[f] > 0), None)
        _title(ax, f"{n} at 23 °C: first failure {ff} Hz", 11)
        ax.set_xlabel("stimulus frequency (Hz)"); ax.legend(fontsize=8, loc="upper left")
    axs[0].set_ylabel("failures in 100 ms train"); plt.tight_layout(); plt.show()


def synapse_demo(traces, title):
    """traces: {label: (t ms, V mV)} -- membrane potential with spike input."""
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for i, (lab, (t, V)) in enumerate(traces.items()):
        ax.plot(t, V, color=COL.get(lab, [COL["extra"], COL["extra2"]][i % 2]), label=lab, lw=1.5)
    ax.set_xlabel("time (ms)"); ax.set_ylabel("V (mV)"); ax.legend(fontsize=8)
    _title(ax, title, 11); plt.tight_layout(); plt.show()
