# Guide to `SCA13_Compare_Kv31_Kv33.ipynb`

This guide explains what the comparison notebook does, what each condition means, how to read every figure and table, and which results matter most. All numbers are from the current run (Dec 2, 2026).

---

## 1. The two models

| | Model A | Model B |
|---|---|---|
| File | `hh_neuron_sca13_Na500.nestml` | `hh_neuron_kv33_removed.nestml` (model name `hh_neuron_sca13_Kv31Kv33`) |
| Kv3 current | one current, `I_HT`: 150 nS with Kv3.1 kinetics (Macica) | split into `I_Kv31` (Macica kinetics) + `I_Kv33` (Desai 2008 kinetics) |
| Everything else | Na500 calibration: g_Na 500, g_LT 30, g_L 3 nS, E_L −57.57 mV, I_LT shifted −10 mV | identical to A |
| Calibrated against | Fig. 9 (Macica) | not yet calibrated |

**Model B's Kv3 parameters** (all can be set per run, no recompiling needed):

| Parameter | Default | Meaning |
|---|---|---|
| `g_Kv3_tot` | 150 nS | total Kv3 conductance (Kv3.1 + Kv3.3) |
| `f_Kv33` | 0.5 | share of the total that is Kv3.3 → default 75 nS Kv3.1 + 75 nS Kv3.3 |
| `block_Kv33` | 0 | fraction of Kv3.3 removed (1 = none left). **The only knob the Kv3.3-loss conditions use** |
| `comp_Kv31` | 0 | fraction of the removed Kv3.3 that is replaced by Kv3.1 (*not used in the notebook*) |
| `phos_Kv33` | 0 | PKC phosphorylation of Kv3.3 (Desai Fig. 8): doubles g_Kv33 and raises its non-inactivating part from 23% to 90% (*not used in the notebook*) |
| `q_Kv33` | 1 | speed factor for the Kv3.3 gates (1 = Desai's room-temperature rates) |

**Key identity:** with `f_Kv33 = 0`, all 150 nS is Kv3.1 and model B *is* model A. That makes A the "no Kv3.3" version of B and gives a built-in sanity check.

---

## 2. The conditions

The conditions are kept to the minimum needed for "what happens with less Kv3.3": one reference neuron and three Kv3.3 levels (100%, 50%, 0%).

### Model A

| Condition | Kv3.1 | What it represents |
|---|---|---|
| **WT** | 150 nS | the calibrated control neuron (reference for everything) |

### Model B

| Condition | Kv3.1 | Kv3.3 | What it represents |
|---|---|---|---|
| **WT (75 + 75 nS)** | 75 | 75 | wild type with both subunits, 50/50 split |
| **Kv3.3 −50% (heterozygous)** | 75 | 37.5 | one Kv3.3 allele lost, the simplest reading of a heterozygous SCA13 patient |
| **Kv3.3 removed (SCA13 null)** | 75 | 0 | no functional Kv3.3 (null / KO). R420H is dominant negative, so a heterozygous patient can sit between −50% and null |

**Note.** B can't remove *only* Kv3.1: no parameter does that, and `f_Kv33 = 1` turns all 150 nS into Kv3.3 instead. A Kv3.1-KO condition needs an extra `block_Kv31` parameter.

### Common protocol (same as the checks notebook)
- **Pulse:** 1.4 nA × 0.25 ms (Wang / Macica simulations). Passive depolarization ≈ Q/C = 35 mV.
- **Failure:** the peak after a pulse stays below −10 mV (Macica).
- **Trains:** 100 ms long, so 30/35/36/41 pulses at 300/350/360/410 Hz, as in Fig. 9.
- **Settling:** every simulation first runs 150 ms without stimulus, so each condition starts from its own resting state.

---

## 3. How to read each section

### Section 0: Sanity check (3 panels)
**Shows:** A (thick black) and B with `f_Kv33 = 0` (dashed orange) at rest, for a single AP, and for a 360 Hz train. The title gives the largest voltage difference.

**Read:** the curves must overlap and max |ΔV| must be tiny. **Result:** 4e-11, 2e-9 and 2e-7 mV, so they're identical. The split model changed nothing except Kv3, and every A-vs-B difference below comes from Kv3.3. (The 1e-3 mV dip at the start of the rest panel is just the settling from the initial values.)

### Section 1: The two Kv3 channels (3 panels, no simulation)
**Left, steady-state activation (n³∞ vs V):** the fraction of the channel that opens if you wait long enough at each voltage. Kv3.3 needs more depolarization and opens less.

**Middle, time constant τ (ms, vs V):** how fast the gate gets there. The grey band (0–1 ms) is the duration of an AP. **This is the key panel.** Kv3.1 is around 1–2 ms. Kv3.3 at `q = 1` is 5–10 ms, and stays above 2 ms even at `q = 4` (dotted).

**Right, opening during a step from −65 to +20 mV:** the open fraction over time. The grey band again marks one AP.

**Result:** after 0.5 ms at +20 mV, 3% of Kv3.1 is open but only **0.04%** of Kv3.3. Kv3.3 is too slow to open during a single AP.

### Section 2: Single AP (3 panels + table)
**Left:** the AP for every condition. A's WT is thick black, B's conditions are dashed. A wider AP means slower repolarization, which means less effective K⁺ current.

**Middle and right:** the K⁺ currents during A's WT and B's WT AP. Outward current is positive. Green is I_LT (Kv1), blue Kv3.1 (I_HT in A), red Kv3.3.

**Table columns:**

| Column | Meaning |
|---|---|
| `rest` | V before the pulse (mV); Macica: −64.2 |
| `peak` | AP peak (mV) |
| `half_width` | AP width at half amplitude (ms), measured from the pre-pulse potential |
| `ahp` | most negative V after the AP (mV); deeper = more K⁺ current |
| `Q_I_LT`, `Q_I_HT`, `Q_I_Kv31`, `Q_I_Kv33` | charge carried by each current over the 15 ms after the pulse (fC = pA·ms): **how much each channel contributes to repolarization** |
| `HW vs A WT` | half-width relative to A's WT. This is the broadening of project steps 2–3 (REF4: ≈ ×1.2 with half Kv3; REF3: ≈ ×1.4 for a single-subunit KO) |

**Result:**
- **Who carries the K⁺ charge:** in B's WT, I_LT carries 1371 fC, Kv3.1 436 fC and Kv3.3 only 14 fC (0.8% of the K⁺ charge).
- **I_LT does most of the repolarizing**, even in A, where it carries 64%.
- **I_LT partly takes over when Kv3 is removed:** its charge rises from 1216 to 1371 fC. This is why removing Kv3 broadens the AP so little.

### Section 3: Current steps, Fig. 7b (grid of traces + table)
**Shows:** one column per condition, with rows for 50, 100 and 150 pA steps of 100 ms. The number in each panel is the APs fired. **Target (paper):** one AP at the start of each step, so 1/1/1.

**Read:**
- 0 APs means below threshold.
- 1 AP is correct.
- More than 1 means repetitive firing, which I_LT should prevent.

**Result:** A gives 0/1/3 and every B condition 0/1/2, so removing Kv3.3 doesn't change the step response. **50 pA never fires:** the threshold is a little too high in both models.

### Section 4: Pulse trains, Fig. 9 (table + stacked traces)
**Table:** failures at 300/350/360/410 Hz for each model's control and with total Kv3 reduced to 100 nS (A: `g_Kv31`, B: `g_Kv3_tot`), next to the paper's counts.

**Traces:** one row per condition at 360 Hz. Red triangles mark failed stimuli.

**What a good result looks like:**
1. The control has its first failures around 350 Hz (paper 2 at 350, 5 at 360), in groups: several APs, then one failure.
2. **The "paradox":** the reduced condition fails *less* than the control at 350–360 Hz (paper 0/0).
3. Both conditions fail about every other pulse at 410 Hz (≈ 14/41), which is intermittent failure rather than a complete block.

**Result:**
- **A:** 0/2/6/13 and 0/0/0/13, matching the paper.
- **B:** 0/0/3/13, and **with 100 nS total it gets worse at 360 Hz (4 failures), so the paradox reverses.** Cutting `g_Kv3_tot` removes Kv3.1 and Kv3.3 equally, but only Kv3.1 acts within a pulse period (2.8 ms). So B's "reduced" condition is effectively A at 50 nS.

### Section 5: Summary table
One row per condition with every number above: rest, peak, half-width, HW vs A WT, APs per step, critical frequency (first frequency with a failure, scanned up from 250 Hz in 10 Hz steps) and failures at 350/360/410 Hz. Also saved as `compare_summary.csv`.

**How to use it:**
- **Same model, mutant vs WT** (B rows against B WT): that's the SCA13 effect.
- **B WT vs A WT:** that's the cost of the split. Ideally zero, because both should be "the healthy neuron".

---

## 4. What matters most

1. **Kv3.3, with Desai's room-temperature kinetics, is nearly invisible during an AP.** Its time constant is 5–10 ms against an AP of under 1 ms, and it carries under 1% of the repolarizing charge. Everything else follows from this.

2. **The SCA13 conditions therefore barely change the AP.** Kv3.3 null broadens the AP by **+0.1%** relative to B's WT, where the project's references expect **+20 to +40%**. In this model, the mutation can't reproduce the project's target.

3. **B's WT is not the calibrated neuron.**
   - Half the "Kv3" is now a channel that barely acts, so B's WT behaves like A with ≈ 75 nS of Kv3 : wider AP (×1.09), critical frequency 360 Hz.
   - It loses Fig. 9 (0/0/3/13), and the paradox reverses.
   - Mutant comparisons inside B are made against the wrong baseline until B is recalibrated.

4. **I_LT is the main repolarizing current in both models**, and it partly takes over when Kv3 is removed. This caps how much any Kv3 change can broaden the AP. It's the same issue the parameter sweep notebook found for the "Kv3 weight".

5. **Kv3.3 may matter more on long time scales.** In an earlier run, PKC-phosphorylated Kv3.3 (`phos_Kv33 = 1`, now dropped from the conditions) was the only setting that fixed the step response (0/1/1): over 100 ms the slow channel has time to open. Kv3.3's role is more likely to show in long steps and trains than in single APs.

### What to decide before the next comparisons
- **Kv3.3 speed (`q_Kv33`).** Desai recorded at room temperature. A Q10 of ≈ 3 to body temperature gives q ≈ 3–4, but even then Kv3.3 stays slower than Kv3.1 (section 1, dotted line). Is that what the data (REF3, Choudhury 2020) show for MNTB?
- **The split (`f_Kv33`)** and whether the *total* should stay at 150 nS. Wang's 150 nS was fitted to the whole native current at Kv3.1-like kinetics.
- **Recalibrate B's WT against Fig. 9** before comparing mutants.
- **Add `block_Kv31`** so the Kv3.1-KO and Kv3.3-KO of REF3 can be compared symmetrically, ideally in voltage clamp, where the data are cleanest.

---

## 5. Files

| File | Content |
|---|---|
| `SCA13_Compare_Kv31_Kv33.ipynb` | the comparison notebook (runs in under a minute in `ataxia_env`) |
| `compare_summary.csv` | the section 5 table |
| `hh_neuron_sca13_Na500.nestml`, `hh_neuron_kv33_removed.nestml` | the two models |
| `target_hh_neuron_sca13_Na500/`, `target_hh_neuron_sca13_Kv31Kv33/` | compiled NEST modules, rebuilt automatically when a `.nestml` changes |
| `SCA13_Checks_ActivityA.ipynb` | your copy of the full checks notebook (not modified) |

**To add a model or condition:** add an entry or a line to the `MODELS` dictionary in the first code cell. Every section loops over it.
