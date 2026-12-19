# Rules for every program in `src/` and every document of this package

These rules are binding. They were set by the project owner, the first of them on 13 December 2026 after an agent wasted most of a
session waiting on slow programs. A program or a command that breaks one of them is a failed program: fix the
program, do not wait for it.

## 1. Hard time limit: 45 seconds, for prototype and piloting programs

**Scope** (set by the project owner on 14 December 2026). The limit covers the programs in `src/prototypes/` and any new piloting
program that finds or tunes a design parameter before the FEM simulations. It also covers every data readout (set by the project owner on 15 December 2026):
reading, converting or tabulating results that exist already, for example `perf report`, `perf script`, `perf annotate`, `objdump`, a parser of a log or
of a trace. Such a command runs under `timeout 45`; if it does not finish, the readout is narrowed (one process, one symbol, fewer files), not given more time. It does not cover work that is known to be slow and
heavy by nature: the FEM runs (`src/em/`: meshing, factorisation, frequency sweeps, adjoint solves), other external field or
circuit solvers, and one-time work such as building a library. Those may take as long as they need and may run in the
background; their size and expected time are estimated first, their time and peak memory are recorded, and they are not used for a search
that a prototype program should make. In this section "a run" means a run inside the scope.


- **Every run of a design or optimisation program finishes inside 45 s of wall-clock time, in total.** That is the
  whole process: model set-up and compilation, every optimiser call, every field solution, reports and drawings.
- **Run it under a hard limit, in the foreground:** `timeout 45 python3 <program>.py`. Never a longer `timeout`,
  never `nohup` or `&`, never `sleep` followed by reading a log, never several runs chained in one command so that
  the command takes longer than 45 s.
- Inside the program, all optimiser calls share **one** budget of 45 s (`BUDGET` in `output_network_printed.py`).
  When the budget is used up the program stops and reports the best point it has; it does not start another search.
- If a run does not finish in 45 s, the cause is one of: a search that is too wide, a start point that is not good
  enough, gradients by finite differences, or a list being scanned. Remove the cause. Do not raise the limit.
- A slow step inside such a program (for example the first compilation of its JAX model) is cached on disk so that the next
  run is fast. It is not an excuse for a longer limit.

## 2. Everything printed is a continuous variable, with automatic differentiation

- **Every printed dimension that can vary continuously is a continuous variable of the optimiser:** trace lengths,
  trace widths, gaps, the inductance and width of every printed inductor, loop sizes, positions.
- **Gradients come from automatic differentiation** (JAX, double precision): the exact gradient of the objective and
  the exact Jacobian of the constraints. No finite differences.
- **The optimiser is local**, from a start point that is written in the program with its origin stated, inside narrow
  bounds. No global search, no random multi-start, no evolution strategy.
- **List scanning is allowed only for what is bought in steps or is a choice of structure:** capacitor values (E24)
  and the topology. Keep even these scans as small as possible: fix one capacitor at a time and re-optimise every
  other variable, instead of trying combinations.
- The field solver (`meander_inductor.py`) is not differentiated. It calibrates the differentiable model at the
  current point, and the optimiser runs again from the last values until the calibration stops moving.

## 3. What went wrong on 13 December 2026: do not repeat

Each of these was done in this project and cost minutes for nothing.

| What was done | Why it was wrong | What to do instead |
|---|---|---|
| `meander_inductor.py` survey: 6 trace widths × 3 gaps × up to 11 leg counts × 3 shapes × 2 inductances, each sized by repeated field solutions. About 6 minutes, started with `nohup … &` and polled with `sleep 100` and a 580 s wait | A list scan over printed dimensions | Width, gap and size are continuous variables of one optimisation |
| `differential_evolution(…, popsize=14, maxiter=220)` over 13 variables with wide bounds (for example L2 from 5 to 11 nH, CB from 8 to 47 pF). It ran for more than 4 minutes and was killed | A global search over wide ranges | A stated start point, narrow bounds, a local optimiser |
| Reading "45 s limit" as 45 s per optimiser call: global search 45 s + local 45 s + E24 stage 45 s per iteration, then `sleep 150`, `sleep 200`, `sleep 270` to wait for it | The limit is for the run as a whole | One 45 s budget shared by every optimiser call |
| An "explore" script: 7 model variants × 10 random starts of a least-squares search, about 3 minutes | Random multi-start | Local optimiser from the stated start point |
| Trace widths tried by hand as lists over separate runs: `for w in "0.35 0.30 0.30" "0.40 0.35 0.35" "0.40 0.25 0.25"`, then `"0.60 0.25 0.25" "0.80 0.25 0.25"`, about 18 s each | A list scan over a printed dimension, by hand | Widths are variables: the optimiser chose 0.463, 0.173 and 0.193 mm in 1.1 s |
| SLSQP with finite-difference gradients: 8 to 11 s of optimiser time per run, with a 21-condition constraint vector re-evaluated for every variable | Finite differences | Automatic differentiation: the same run took 1.1 s in 12 calls |
| E24 rounding by trying all 16 combinations of the two nearest values of four capacitors, each re-optimised | A combination scan | One capacitor at a time, nearest to a standard value first |
| Commands wrapped in `timeout 280`, `timeout 300`, `timeout 200` three times in one loop, and tool time limits of 590 s | A long limit hides a failed program | `timeout 45`, one run per command |
| `perf report` over ten profiles without a limit: one of them ran for 6 minutes resolving symbols of the `sudo` and `env` wrappers (14 December 2026) | A readout without a limit | `timeout 45`, and only the solver process (`--comm`) |
| Three limit variants chained in one shell loop (`for opt in "2f=-50" "2f=-55" "2f=-60"`), up to 600 s, pushed to the background | A scan by hand, and far beyond the limit | One question, one run, 45 s |

## 4. The frequency mask is a design goal at nominal values

- **The harmonic and spectral limits are met at the nominal values of the parts and dimensions.** That is the design goal, and it
  is what the optimiser is constrained to.
- **Do not constrain or re-shape the design on theoretical worst corners** (capacitor tolerance corners, Monte-Carlo unit spread,
  stacked tolerances) **before measured samples exist.** Such corners are estimates of estimates; designing to them early costs loss,
  area and margin for a problem that may not be there. On 13 December 2026 an agent did exactly this: it added 48 tolerance samples
  as constraints, then lowered a limit (2f from -70 to -50 dBc) to make them feasible. Both were reverted.
- **Never change a limit to make a design pass.** A limit changes only when the owner says so.
- A tolerance run is still made and **reported**, as information for the first samples. It is not a constraint and not a pass/fail.
- One robustness is kept because the owner asked for it by name: the harmonics must not depend on the self-resonance or stray
  capacitance of an inductor, so the mask must also hold with the printed loops' stray capacitance 20 % above and below its
  computed value.
- When samples have been measured, their spread replaces the estimates, and only then is the design adjusted for it.

## 5. Documents describe the current design, and nothing else

Set by the project owner on 14 December 2026, in these words: "adding a lazy 'superseded section' statement is NEVER
an acceptable way of editing the documents. The reconciled document means EVERY paragraph is about THE CURRENT design
UNAMBIGUOUSLY."

- **Every paragraph, table row, picture, file name and program comment is about the current design.** A reader who
  opens any file at any line must not be able to mistake an old design for the current one.
- **Never mark old text and leave it.** "Superseded by section X", "no longer used", "kept as a record", "see the new
  section below" are not edits. Neither is a new section appended after the old one, or a status note stacked on
  text that still describes the old design.
- **When the design changes, rewrite every place that states the old design, and delete what is no longer true:**
  the stage PRD (interfaces, tasks, acceptance criteria, bench plan, deliverables, open questions, not only the
  section that changed), the system PRD, the other stages' interface tables, both README files, the bill of
  materials, the parts log, the program docstrings and comments, `run_all.sh`, the pictures, and the design doc.
- **No history in a design document.** No "earlier versions said", "corrected on", "replaced on", "the old network
  gave". Old designs are not kept in the package, in a `legacy/` folder or anywhere else.
- **A number computed for an old design is not a number of this design.** Recompute it or remove it. If it cannot be
  recomputed now, it is one open task in the stage's task list, with no old result beside it.
- **A program of the current design does not import, or copy a constant from, a program of an old design.** Numbers
  that pass from one program to another are read from the producing program's result file.
- **One choice per part.** "Printed or wirewound", "A or B" is not a design: decide, compute, write the one choice.
- **The deliverable is the zip.** Check the built zip, not the working folder (checklist item 8).

Negative examples, 13 and 14 December 2026:

| What was done | Why it is wrong |
|---|---|
| PRD 05 got a new section for the printed network and a banner "Superseded ... sections 4.3 to 4.7 are kept as the record" | Five sections of the old network stayed; the tasks, acceptance criteria, deliverables and open questions still asked for the old parts and their 3D model |
| Bill of materials rows marked "No longer used" | A bill of materials lists what is used |
| README: a paragraph announcing the printed network on top of a stage table that still listed the old parts | Two statements about one stage, one of them false |
| The new design program imported the old one; the drive program kept `Z3 = 338.0` with a comment naming the old program | Results of the current design depended on an old design's code and on one of its numbers |
| Design doc: "The tuning ranges ... were computed for an earlier version and have not been re-run" | A paragraph about an old design; the tuning ranges of the current design were simply missing |
| The zip was rebuilt and sent after a search of the working folder for a few numbers | The old pictures, programs, results and sections were all still inside |

## 6. Before running anything, and before sending anything

1. Prototype or piloting program: does the run finish in 45 s? If you are not sure, it does not: make it smaller first. FEM or other heavy run: are
   its memory and time estimated, and does it fit this machine?
2. Is any printed dimension fixed or scanned by a list? Make it a variable.
3. Is the start point written down with its origin, and are the bounds narrow?
4. Prototype or piloting program: is the command `timeout 45 python3 …`, in the foreground, one run?
5. Are the limits the owner's limits, applied at nominal values, with no tolerance corner among the constraints?
6. Does the run end with `RESULT: PASS`, and have you looked at the drawing it wrote? A design is not reported, and no document is updated, from a run that printed `CLEARANCE VIOLATION` or `RESULT: FAIL`. Negative example, 13 December: a drawing with the 50 Ω line 0.109 mm from the L3 loop was about to be published; the placement rule was fixed and the violation made fatal.

7. After a design change: have you listed the terms of the old design (part numbers, values, file names, section
   numbers, element names) and rewritten every file that contains one? Is every "or" between two parts decided?
8. Before sending the zip: unpack the built zip into an empty folder and search it for the old design's terms and for
   "supersed", "no longer", "earlier", "legacy", "replaced". Only this file may match. Then run the programs that
   were touched, from the unpacked copy.
9. Before ending the turn: is `git status` clean, and is every answer given in this turn also what the documents say (rule 7)?
10. Before and with a merge into `main`: are the unused paths, fallbacks and experiment switches removed, and the branch and worktree retired (rule 9)?
11. Heavy run: is every step of more than 2 minutes a checkpoint in the run database, so that the run resumes after its last good step (rule 10)?
12. Part in the design: is its stock check a row of the parts log with a screenshot, made as rule 11 says?

## 7. Version control and reconciliation

Set by the project owner on 14 December 2026.

- **All code relevant to the design lives in this repository under `src/` and is version controlled:** programs, parameters, geometry
  generators, solver scripts, build scripts of the tools. Nothing the design depends on stays only in `~/opt`, a scratch folder or a
  chat. Installed tools and their build trees stay outside the repository.
- **Commit before the turn ends.** `git status` is clean at the end of every turn. Generated caches (meshes, field snapshots, compiled
  models) are listed in `.gitignore`; results that a document quotes are committed.
- **Every question of the owner is checked against the documents.** If the answer is new information, or conflicts with what a document
  says, the document is reconciled first (rule 5: every place that states it) and committed; then the answer is given.

## 8. Every wait blocks: CPU use is real work

Set by the project owner on 14 December 2026. Cloud CPUs are oversubscribed: a thread or process that spins while it waits slows
everything else down, and its 100 % in `top` hides that nothing is computed.

- **No busy waiting.** A thread or process that waits (barrier, message, lock, idle worker) sleeps in the kernel until it is woken. Polling
  loops and loops around `sched_yield` are busy waiting too. This covers the libraries that we choose, not only our own code.
- **One machine, one process with threads.** No MPI for parallel work inside one machine.
- **Measure before parallelizing further.** With blocking waits, CPU time divided by wall time is the number of cores that do work. Sample the
  stacks, find the serial or waiting part from that, and parallelize that part.
- **A failed run is reported as failed.** A chain of commands does not end in a step that prints a result file of an earlier run.

## 9. Code on main is the current design, in one version

Set by the project owner on 15 December 2026. Rule 5 holds for code as it does for documents, on the `main` branch.

- **On `main`, every program, solver and build script is about the current design or solver, in one unambiguous version.** No alternative paths kept
  "just in case", no fallbacks that silently take another route (a failure stops the run with a message), no switches or environment variables left from
  experiments, no unused functions, no commented-out code, no second build of a library that could be linked instead.
- **A choice made by measurement is part of the design, not an alternative:** for example, OpenBLAS for products too small for our kernel. Such a route is
  fixed by the shape of the call, and the measurement that set it is written where the route is (comment or `ANALYSIS.md`).
- **Feature branches may carry debt:** variants side by side, experiment switches, fallbacks, unfinished paths. That is what they are for.
- **Merging into `main` includes the cleanup.** Before or with the merge: unused paths are removed, the variants are reduced to the one that was chosen, and
  the documents describe that one (rule 5). Then the branch and its worktree are retired: the worktree removed, the branch deleted. Further work on the merged
  code is done on `main` or on a new branch.
- **History moves forward only.** Git history keeps every removed path, so nothing is kept in the code for the record. On `main` no commit is amended, rebased,
  reset away, squashed after the fact or force-pushed, and no history is rewritten or filtered (`filter-branch`, `filter-repo` or the like). A mistake on
  `main` is corrected by a new commit.

Negative example, 15 December 2026: the solver was merged with fallbacks to OpenBLAS for a failed allocation and for beta other than 0 or 1, an environment
switch for MUMPS' KEEP array, and a link line that would have taken the conda-forge MUMPS if our build was missing; the worktree and branch stayed. The owner
had them removed: one version at 524 Gflop/s, failures stop the run, the libraries linked by path, the branch retired.

## 10. Long computations keep checkpoints on disk and resume

Set by the project owner on 15 December 2026.

- **Every computation that takes longer than 2 minutes is split into steps whose results are written to disk:** a solution, a gradient, a pass of
  an adaption, a check by moved meshes, a frequency sweep. A step that could itself take longer than 2 minutes is split further.
- **A local SQLite database tracks them:** `src/em/runs.py`, database `src/em/cache/runs.sqlite`, files in `src/em/cache/runs/` (both outside version
  control). A step's key is a hash of its name, of the code it depends on (functions by their source, files by their contents) and of its inputs
  (the mesh itself, parameters, the keys of the steps it starts from). `python3 src/em/runs.py` lists the runs and which steps were computed or read.
- **A run that stopped, failed or was changed resumes after its last good step.** Steps whose code and inputs are unchanged are read back, not
  computed again; a step whose code or inputs changed is computed again, with everything that depends on it. A step is recorded only after its
  files are complete.
- **One version (rule 9):** the checkpoint is the way the step runs, not a switch beside it; there is no "recompute everything" flag. To force a step,
  change what it depends on.

Negative example, 15 December 2026: `lengths.py` stopped at the moved-mesh solve after 7 minutes (base solution, gradient, check by 10 moved
meshes). The corrected program started again from nothing and repeated the 77 s solution and the 3 minute check, whose results were unchanged.


## 11. Stock checks in a browser

Set by the project owner on 18 December 2026; it applies to the whole project (owner, 19 December 2026).

- **The agent makes the stock checks of `00_system/parts_live_check.md` itself**, with `src/tools/live_page.py`: Playwright and Chromium
  in `~/opt/playwright-venv` and `~/opt/playwright-browsers`. Each check keeps a full-page screenshot in `~/Desktop/stock_checks_<date>/`
  and is a row of the parts log: where, when (UTC), the status and the stock the page showed.
- **Headless first. If a site answers headless with a bot check or a denial, the page is opened headed on the owner's xrdp desktop**
  (the X display of that session, `/tmp/.X11-unix/X<n>`). The owner sees the window and answers a check by hand if one appears.
- **Nothing hides the automation and no program answers a check**: no flags or user agents that disguise the browser, no scripted
  clicks on a challenge. If the headed page is still blocked, the check is reported as blocked.
- **No xrdp desktop logged in: the check stops** and the agent asks the owner to log in; it does not try another route.
- A distributor aggregator (findchips.com) counts as a live page for the stock it lists per distributor; the maker's own page is read
  as well when it can be opened, for status and electrical figures. What the page does not show (for example a lifecycle flag) is
  written as not shown.
- **Which sites open from this machine.** Distributor and maker sites behind Cloudflare (DigiKey, Mouser, st.com) refuse this machine's
  AWS address, headless and headed. findchips.com works. A site that refuses is written in the row as could not be opened.
