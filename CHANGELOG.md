# Changelog

All notable changes to UltraDES-Python are documented in this file.

## [Unreleased]

### Added
- `ultrades.notebook`, notebook tools (optional extra `pip install "ultrades-python[notebook]"` for
  ipywidgets, matplotlib and graphviz):
  - Rich display: automata, NFAs, Petri nets, EFAs and EFA systems are drawn as static SVG when
    they are the last expression of a cell (Colab, JupyterLab, classic Notebook, VS Code; the
    output is saved in the notebook). Graphviz `dot` is used when available, otherwise a
    built-in layered layout in pure Python. Initial-state arrow, marked states as double
    circles, controllable events solid and uncontrollable events dashed, left-to-right layout.
    Models over `options.max_states` (30) show a summary. `render`, `to_svg`, `to_dot`,
    `Diagram`, `enable_rich_display`, `disable_rich_display` (opt out with
    `ULTRADES_RICH_DISPLAY=0`).
  - `Simulator` (step, back, reset, run, enabled/disabled events, supervisor mode following
    G || S), `trajectory`, the ipywidgets front end `simulate` and the self-contained animation
    `play`.
  - UltraDES.MaxPlus charts: `heap_schedule` (occupation intervals of each slot, read from the
    library's upper contours), `plot_gantt`, `makespan_curve`, `plot_makespan`,
    `plot_worst_case_heights` and `plot_daters`.
  - `interactive_graph`: pan, zoom, drag, search and neighborhood highlight for large models,
    using a vendored Cytoscape.js 3.35.1 (MIT) inside an iframe, with no network access needed.
- Example notebook `examples/UltraDES_Python_Notebook_Visuals.ipynb`.

### Changed
- Static diagrams are drawn for models with up to 30 states by default (`options.max_states`, previously 150);
  larger models show the summary that points to `interactive_graph`.
- `simulate(..., show_supervisor=True)` draws the supervisor with disablement stubs by default
  (`show_disabled=False` hides them).
- Disablement stubs: `render`, `to_svg` and `to_dot` accept `disabled=` and `plant=`, and `Diagram.disabled`
  tells whether stubs were drawn. A stub is a short red dashed arrow pointing up from a state to an invisible
  point, labelled with the events of the alphabet that have no transition in that state (both rendering
  engines). `plant=` keeps only the events enabled in the paired plant state (supervisor disablement).
  Default off (`options.show_disabled = False`).
- `show_automaton` and `show_petri_net` keep their signatures but, inside IPython, now display
  the static SVG diagram instead of loading viz.js 1.8.1 from GitHub, which only worked in Colab.
  Outside IPython they still return the previous `Javascript` object.
- The CI installs the `notebook` extra and, on Linux, Graphviz.

## [3.1.1] - 2026-12-16

### Changed
- Default UltraDES and UltraDES.MaxPlus version 3.1.2. UltraDES 3.1.2 fixes reading and
  resaving legacy `BinaryFormatter` files whose automata store transitions in `BitArray`
  instances (adjacency matrices with more than 64 events, as in the `ev70` fixtures) on
  .NET 10, which failed with `ArgumentException` ("Object of type `System.Int32[]` cannot
  be converted to type `System.Byte[]`"). The regression tests cover `ev70` on every
  runtime, .NET 10 included.

## [3.1.0] - unreleased

The Python binding now tracks UltraDES 3.1.1 and UltraDES.MaxPlus 3.1.1.

### Added
- `ultrades.pipes`: `Run`/`SetRun` wrappers for the UltraDES pipe operators (`|` lenient,
  `>>` strict), `start`, `start_at`, `start_set`, `execute`, `try_execute`, `try_step`.
- `ultrades.systems`: the `UltraDES.Systems` interfaces (`interfaces`, `implements`) and the
  generic algorithms (reachability, deadlocks, nonblocking, reversibility, SCCs, traces,
  `accepts`, `generates`, reachability graph, finite transition systems).
- `ultrades.petrinets`: builder and markings, incidence matrices, P/T-invariants, structural
  properties, siphons and traps, state equation, net classes, reachability and minimal
  coverability graphs, boundedness, liveness levels, home markings, extended nets
  (inhibitor/reset arcs, capacities), labelled nets, GMEC monitors and admissibility,
  basis-marking diagnosis, S3PR deadlock prevention, GSPN steady state and timed event graphs.
- `ultrades.conversions`: DFA/NFA/regular expression/Petri net/EFA/TEG conversions.
- `ultrades.efa`: extended finite automata with Python operators on guards (`Expr`, `Var`),
  EFA systems, flattening, symbolic supervisors and guards, CIF export/import, discrete clocks.
- `ultrades.timed`: activity and timed transition graphs (Brandin-Wonham), controllability with
  forcible events and supremal controllable sublanguages.
- `ultrades.maxplus`: bindings for UltraDES.MaxPlus (scalars, vectors, matrices, Kleene star,
  residuation, Karp/Howard eigenvalues, cyclicity, linear systems, timed event graphs, heaps
  of pieces, min-plus duality).
- `ultrades.automata`: event parsing/formatting, deconstruction helpers, `enabled_events`,
  `step`, `execute`, `try_execute` and conversions to NFA, Petri net and EFA.
- More EFA helpers: configuration and state accessors, guard inspection (`guard_holds`, `guard_is_always_true`, ...), allowed/forbidden states of symbolic supervisors, clock helpers, expression AST properties on `Expr`; activity-graph accessors in `ultrades.timed`; max-plus parsing (`try_parse_*`), predicates (`is_epsilon`, `is_finite`, ...), rows/columns, `dot`, `scale`, min-plus constants and semiring helpers.
- `add_maxplus_reference()`; `runtime_info()` reports `ultrades_framework` and `maxplus_assembly`.

### Fixed (through UltraDES 3.1.1)
- EFA systems with variables now round-trip through CIF: `from_cif(to_cif(system))`
  keeps the variables, their initial values and `MarkedValues`, and imports unowned
  variables (UltraDES 3.1.0 raised `NotSupportedException` on the additional initial
  predicates it emitted).
- `read_bin_legacy` and `write_bin_legacy` work on .NET 9 or later, and on .NET 8
  without `allow_unsafe_binary_formatter(True)`, through the safe NRBF fallback of
  UltraDES 3.1.1. A legacy file loaded with the safe reader can be resaved with
  `write_bin_legacy` and read again.

### Changed
- Default UltraDES version 3.1.1 (UltraDES 3.1.0 during development). The assembly is taken from `lib/net8.0` on .NET 8 or later
  and from `lib/netstandard2.1` elsewhere, and cached per framework.
- `Microsoft.Bcl.AsyncInterfaces` 8.0.0 joins the downloaded dependencies.

## [3.0.0] - unreleased

The Python binding now tracks UltraDES 3.0.0 and uses its version number.

### Added
- `ultrades.symbolic`: BDD-based supervisor synthesis (`monolithic_supervisor`,
  `compositional_modular_supervisors`, `is_conflicting`), a `synthesis_options`
  builder that accepts enum names as strings (variable order, edge order,
  reachability algorithm, state-exclusion application, nonblocking, reachable-state
  computation, BDD table sizes), `state_exclusion`, supervisor queries
  (`initial_state`, `is_allowed`, `is_reachable`, `is_enabled`, `enabled_events`,
  `step`, `to_automaton`) and `statistics`.
- `ultrades.cif`: Eclipse ESCET CIF import (`read_cif`, `parse_cif` with an optional
  import resolver), data-based symbolic synthesis (`synthesize`), explicit
  plant/specification construction (`to_plant_and_specification`), model and
  supervisor helpers (`model_summary`, `valuation`, `enabled_events`, `successors`,
  state counts) and the `CifParseException`, `CifUnsupportedException` and
  `CifEvaluationException` types.
- `ultrades.opacity`: initial-state, current-state, K-step and initial-final-state
  opacity with an `initial_states` argument (`None`, `"all"` or an iterable).
- `ultrades.detectability`: strong, weak, strong periodic and weak periodic
  detectability and `create_detector`, with `initial_states`.
- `ultrades.bisimulation`: bisimulation and observation equivalence checks,
  partitions and quotients.
- `ultrades.automata`: `compositional_modular_supervisors`,
  `is_conflicting_compositional`, `read_bin_legacy`, `write_bin_legacy` and
  `allow_unsafe_binary_formatter`.
- `ultrades.__version__` and `ultrades.runtime_info()`.

### Changed
- The UltraDES NuGet package defaults to version 3.0.0 instead of the newest stable
  release. `ULTRADES_NUGET_VERSION` still overrides it; `latest` restores the old
  behavior.
- The UltraDES 3.0.0 dependencies that the .NET runtime may not provide
  (`System.Formats.Nrbf` 10.0.15, `System.Reflection.Metadata` and
  `System.Collections.Immutable` 10.0.15, `Microsoft.Bcl.HashCode` 6.0.0 and
  `Newtonsoft.Json` 13.0.3) are downloaded into the same user cache and resolved on
  demand through a dedicated `AssemblyLoadContext`.
- Behavior inherited from UltraDES 3.0.0:
  - `write_bin` writes ULDS v1; `read_bin` detects ULDS and UltraDES 2.x
    (`BinaryFormatter`) files and reads the latter without `BinaryFormatter`.
  - Opacity checks use `{initial state}` as the set of possible initial states;
    pass `initial_states="all"` (in `ultrades.opacity`) for the previous setting.
  - Many algorithm fixes (product, projection/determinization, controllability,
    file I/O, Petri nets, minimization); see the UltraDES changelog.

### Fixed
- `initial_state_opacity`, `current_step_opacity`, `k_steps_opacity` and
  `initial_final_state_opacity` raised `TypeError` because they passed lists where
  UltraDES expects hash sets.
- Composite states (for example from `parallel_composition`) were displayed as
  `UltraDES.AbstractState[]`.
- `read_bin` failed with `FileNotFoundException` for `System.Formats.Nrbf` on
  UltraDES 2.x files.

### Migration notes
- Files written by `write_bin` can no longer be read by UltraDES 2.x. Use
  `write_bin_legacy` (needs .NET 8 and `allow_unsafe_binary_formatter(True)`;
  unavailable on .NET 9+) if you must exchange files with old versions.
- If opacity results changed after upgrading, the reason is the new default set of
  initial states; use `ultrades.opacity.<check>(..., initial_states="all")`.

## [0.0.7]
- Previous release.
