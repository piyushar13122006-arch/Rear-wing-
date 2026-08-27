# Automated CFD Study — Formula Student Rear Wing

An automated angle-of-attack study of a four-element Formula Student rear wing in Simcenter STAR-CCM+, driven end to end from a single input value, with the aerodynamic output converted into predicted lap time.

![Lap time effect](plots/06_lap_time.png)

*Modelled result. Isolated downforce peaks at +3°. With the reference vehicle model and assumed installation scaling, the predicted lap-time optimum is −15°; settings above 0° are slower under this model.*

---

## The problem

A multi-element rear wing has an angle it can be mounted at, and that angle changes both how much downforce it makes and how much drag it costs. More angle usually means more of both. The question is where the useful trade sits, and a single simulation cannot answer it — you need the whole curve.

Twelve angles, each needing a rotated geometry, a rebuilt fluid volume, a new mesh and a converged solve. By hand that is a day's work and twelve chances to do something slightly differently between cases.

## What I built

A Java macro and a Python driver. You hand it a list of angles; it returns a results table.

One value drives geometry rotation, Boolean reconstruction, meshing, solving and force extraction. Twelve angles take about 151 minutes with nobody watching.

The time saved was not really the point. Every configuration goes through an identical path, which is what makes the cases comparable — and the workflow can be adapted to another configured STAR-CCM+ model by updating its geometry operation names and report setup.

SC<sub>L</sub> and SC<sub>D</sub> are the full-wing reference area multiplied by the corresponding coefficient. Negative C<sub>L</sub> denotes downforce.

**Notation:** `[M]` measured here · `[T]` reference data · `[E]` derived, basis stated.

---

## The wing

<!-- To add a labelled geometry image: upload it to plots/geometry_elements.png -->
<!-- then delete this comment block and uncomment the line below -->
<!-- ![Wing geometry](plots/geometry_elements.png) -->

Four aerofoil elements in a cascade, plus an endplate. Air passing through the slot gaps between elements keeps the flow attached over each successive element, which is what lets a multi-element wing run at angles a single aerofoil could not.

Elements are labelled **E1** through **E4** from front to back. Every finding below refers to these.

| | |
|---|---|
| Streamwise length | 920 mm `[M]` |
| Span | 746.5 mm `[M]` |
| Height | 462.2 mm `[M]` |

Simulated as a half model with a symmetry plane on the centreline, which halves the cell count for identical physics.

---

## Headline results

| | |
|---|---|
| Angles simulated | 12, from −21° to +12° `[M]` |
| Baseline (0°) | C<sub>L</sub> −2.755, C<sub>D</sub> 1.189, L/D 2.317 `[M]` |
| Peak downforce | +3° `[M]` |
| Peak drag | +6° `[M]` |
| Lap-time optimum | −15° `[E]` |
| Runtime | 12.6 min per case, 1.4 M cells, 8 cores `[M]` |

All angles are relative to the CAD as supplied. Its absolute mounting angle is unknown, so the sweep measures change rather than position.

---

## How it works

```
sweep.py
   ├── prompts for angles, cores, baseline .sim
   ├── writes RunAngle_<angle>.java from a template
   └── starccm+ -batch <macro> -np 8 <case>.sim
                    │
                    ├── set rotation angle
                    ├── execute Transform
                    ├── execute Subtract       ← rebuilds the fluid cavity
                    ├── execute Automated Mesh
                    ├── clear solution, initialise
                    ├── solve
                    ├── read every report present
                    └── append row to CSV
```

**Three decisions worth explaining.**

*The Boolean happens inside the solver, not in CAD.* My first version subtracted the wing from the domain in SolidWorks. It worked, and it could only ever produce one result — the wing existed as a cavity inside a single solid, so rotating it rotated the entire domain with it. Moving the Boolean into STAR-CCM+ made the angle a live parameter instead of something baked into the imported file.

*Reports are discovered, not listed.* The macro iterates every report in the simulation rather than reading a fixed set of names, so instrumentation added later is picked up without editing the macro. One caveat: the CSV header is written on first creation, so a sweep appending to an existing file keeps the original columns. The driver archives any previous CSV before starting for this reason.

*The .sim carries the setup.* Mesh controls, physics models, boundary conditions and report definitions live in the simulation file. The macro sets only what varies between cases — about forty lines instead of several hundred.

---

## Verification

Four verification checks, all completed before any result was used. Three vary one aspect of the setup and report how much the answer moves; none is a formal independence study, which would need a third refinement level and a convergence order. The fourth is a reproducibility check rather than a sensitivity study.

Underlying values for the mesh and rebuild checks are in [`data/verification_summary.csv`](data/verification_summary.csv). The Reynolds and turbulence-model comparisons use the full sweep CSVs in `data/`.

![Verification checks](plots/08_sensitivity.png)

*Left: the same sweep at two velocities. Right: the same angles with two turbulence models. Both stay inside ±2%.*

| Check | What it tests | Result |
|---|---|---|
| Mesh sensitivity | how much the answer moves with cell count | 0.3% C<sub>L</sub> across a 2.1× change `[M]` |
| Pipeline reproducibility | whether the workflow gives the same answer twice | within 0.8% across three independent rebuilds `[M]` |
| Reynolds-number sensitivity | how much the coefficients move with speed | 0.49% mean C<sub>L</sub>, 15.0 → 10.84 m/s `[M]` |
| Turbulence-model sensitivity | how much the physics model moves the result | 1.54% max C<sub>L</sub>, S-A vs k-ω SST `[M]` |

The mesh check had a practical consequence. The coarser mesh used 53% fewer cells, with changes of 0.3% in C<sub>L</sub> and 0.7% in C<sub>D</sub> for the tested case, so it was adopted for the sweep. Cases on the adopted mesh averaged 12.6 min on 8 cores.

<!-- To add a mesh image: upload to plots/mesh_surface.png and uncomment -->
<!-- ![Surface mesh](plots/mesh_surface.png) -->

---

## Findings

### Peak downforce is not peak performance

![Polar](plots/01_polar.png)

*Lift coefficient against angle. Rises steadily, peaks at +3°, then falls away as the flow separates.*

Lift peaks at +3°. Drag peaks at +6°. There are three degrees in between where the wing produces less downforce than it did and more drag than it did.

A vehicle-level lap time model tabulates lap time against SCL and SCD `[T]`. Taking local gradients at the baseline gives −0.490 s per unit SCL and +0.845 s per unit SCD. The ratio matters more than either figure: a change must return **more than 1.725 units of downforce per unit of drag** to make the car faster.

Under the assumed installation scaling, the maximum-downforce setting is predicted to run 0.089 s/lap slower than the optimum — roughly 2 s across an estimated 20–22-lap endurance event `[E]`.

### Average and marginal efficiency disagree

![Marginal rate](plots/07_marginal_rate.png)

*What each additional unit of drag buys in downforce. Above the dashed line the trade is worth taking. Below it, adding angle costs lap time.*

In the reference full-car dataset, rear-wing L/D is 2.044 `[T]`, above the model's local break-even value of 1.725. However, the marginal return from increasing angle is already below that threshold.

Computed with the same assumed installation scaling as the lap-time plot, the marginal rate is 0.906 at the baseline and 0.674 three degrees steeper. It falls below the break-even threshold after −15°: the −18° to −15° increment returns 2.040, the −15° to −12° increment returns 1.563. That places the changeover at −15°, consistent with the predicted optimum.

An average above threshold and a marginal rate below it point in opposite directions. Only the second says whether further angle is worth adding.

### The elements want different angles

![Lift by element](plots/04_lift_by_element.png)

*Each element's contribution separately. They do not peak together.*

Within the sampled range, the elements' maximum observed loads span at least 27° `[M]` — E4 at −21°, E2 at −12°, E1 at +3°, E3 at +6°. E4's largest observed value sits at the boundary of the sweep, so its true maximum may lie below −21°.

Because all four elements rotate together, +3° is the constrained whole-wing maximum, but it does not maximise every element individually. The spread motivates testing independent element angles; the present study does not yet demonstrate that independent adjustment would improve vehicle performance.

### One element carries the inefficiency

At 0°, shares of the assembly total `[M]`:

| Element | Lift | Drag | L/D |
|---|---|---|---|
| E1 | 15.7% | −1.9% | 19.36 |
| E2 | 3.4% | 4.9% | 1.62 |
| E3 | 72.6% | 58.5% | 2.88 |
| **E4** | **8.2%** | **36.9%** | **0.51** |
| Endplate | 0.1% | 1.6% | 0.08 |

The rearmost flap contributes 8% of the downforce and 37% of the drag. Element forces sum to the assembly total to five decimal places, confirming that the component reports close exactly to the assembly report.

None of this appears in a total-force number.

![Drag by element](plots/05_drag_by_element.png)

*E1 records a forward streamwise force over part of the sweep under the chosen force decomposition, consistent with its pressure resultant. The complete wing continues to produce positive drag.*

<!-- To add a velocity field image: upload to plots/velocity_0deg.png and uncomment -->
<!-- ![Velocity field at 0 deg](plots/velocity_0deg.png) -->

---

## Exploratory comparison with reference full-car data

A reference full-car rear-wing dataset was used to explore how installation scaling could affect the vehicle-level conclusion. It does not represent physical validation of the exact geometry analysed here. Compared at matched velocity:

| | Isolated `[M]` | Reference installed `[T]` | Implied scaling |
|---|---|---|---|
| SCL | 1.890 | 1.061 | 56.2% |
| SCD | 0.816 | 0.519 | 63.7% |
| L/D | 2.317 | 2.044 | 88.2% |

The reference values have approximately 12% lower L/D than the isolated model. Because the reference dataset does not represent the exact geometry analysed, the unequal scaling factors cannot identify the physical cause of this difference. They are used only to test how unequal downforce and drag scaling affects the vehicle-level conclusion.

Applying these as assumed installation scaling factors moves the predicted optimum from −12° to −15° and reduces the penalty from 0.109 to 0.089 s/lap. They are assumed, not measured on this geometry.

---

## Other results

![Drag](plots/02_drag.png)

*Drag coefficient against angle. Keeps rising past the lift peak, then falls as the wing loses substantial load after separation.*

![Efficiency](plots/03_efficiency.png)

*L/D against angle. Within the sampled range, L/D generally increases as the setting becomes shallower, even where the wing makes less downforce.*

---

## Limitations

- **Angles are relative.** Measured from the CAD as supplied. The absolute mounting angle is unknown.
- **Isolated wing.** No car body, ground effect or upstream wake. Their possible effect is explored through assumed scaling, not physically validated.
- **Steady RANS in separated flow.** Above +6° the flow separates and is inherently unsteady. Force monitors converged; residuals plateaued higher than in attached cases.
- **Lap-time model applied to one component.** The rear wing was varied with everything else fixed. Real changes shift aerodynamic balance, which the model treats separately.
- **Local linearisation.** The gradients are valid near the reference baseline, not across the whole table.
- **Endurance lap count estimated.** Endurance is 22 km; lap length varies by venue. The per-lap figure needs no assumption; the total does.

---

## Repository

```
├── src/
│   ├── sweep.py            driver — prompts, generates macros, launches batch
│   ├── RunAngle.java       per-case macro — {{ANGLE}} substituted per run
│   └── plot_results.py     regenerates all eight figures from data/
├── data/
│   ├── sweep_10.84ms.csv        main sweep, 12 angles, Spalart-Allmaras
│   ├── sweep_15ms.csv           Reynolds comparison, 9 angles
│   ├── sweep_10.84ms_SST.csv    turbulence model comparison, 4 angles
│   └── verification_summary.csv underlying values for the verification table
├── plots/
├── requirements.txt
└── .gitignore
```

Simulation files are excluded — they run to gigabytes each.

---

## Running it

Put `sweep.py`, `RunAngle.java` and a configured `.sim` in one folder:

```
python sweep.py
```

It finds the `.sim` files, asks which angles and how many cores, then runs each case in batch. Results append to a CSV. Nothing to edit.

```
python src/plot_results.py
```

Reads the CSVs in `data/` and regenerates all eight figures in `plots/`.

**Requires:** Simcenter STAR-CCM+ 20.04.008 on PATH, Python 3.8+, matplotlib (`pip install -r requirements.txt`).

Macro APIs vary between STAR-CCM+ releases; the macro was written against 20.04.008.

---

## Where this goes next

**Per-element flap angles.** The 27° spread is the argument: four elements wanting different settings cannot be served by one rotation. The pipeline architecture could be extended by assigning a separate transform and pivot to each element and accepting four independent angle inputs; report discovery means the extra instrumentation needs no macro change. Sampling four angles properly means a design-of-experiments approach rather than a line sweep, then fitting a surrogate model to interpolate between runs.

**A lap simulation of my own, in MATLAB.** The current lap-time figure comes from local gradients of an existing table, which is why it carries a linearisation caveat. A quasi-steady point-mass lap simulation would take the aero map directly and return lap time without that assumption, and could be compared against the reference figure.

**Energy modelling in Simulink.** Formula Student endurance is energy-limited as well as time-limited. Coupling the aero map to a battery and powertrain model would answer a question the current work cannot: whether a faster setting is one the car can actually complete the event on.

---

*Self-directed, Summer 2026.*
