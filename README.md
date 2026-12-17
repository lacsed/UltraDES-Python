<picture>
  <source media="(prefers-color-scheme: dark)" srcset="imgs/ultrades_python_dark.png">
  <source media="(prefers-color-scheme: light)" srcset="imgs/ultrades_python_light.png">
  <img alt="UltraDES" src="img/ultrades_white.png">
</picture>

<h2 align="center">UltraDES Python</h2>

<p align="center">
  <b>UltraDES is a library for modeling, analysis and control of Discrete Event Systems. It has been developed at LACSED | <a href="http://www.lacsed.eng.ufmg.br">UFMG</a>.</b> 
</p>

## Before using UltraDES

Requirements: 
- Supported OS: Windows, MAC OS or Linux.
- A .NET runtime: .NET 8 or later is recommended (CoreCLR); Mono is used as a fallback.
- Network access on first use: the UltraDES assembly (version 3.1.2 by default, plus UltraDES.MaxPlus when
  `ultrades.maxplus` is imported) and
  its dependencies are downloaded from nuget.org into a per-user cache.

## First steps

Install using pip

### On Windows

- Install python 3.7 (we recommend anaconda distribution)
- Run 'pip install https://github.com/lacsed/UltraDES-Python/releases/download/0.0.5/ultrades_python-0.0.5-py3-none-any.whl'

### On Ubuntu

- Install [mono](https://www.mono-project.com/download/stable/#download-lin)
- Install python 3.7 or 3.8 and pip ([tutorial](https://phoenixnap.com/kb/how-to-install-python-3-ubuntu))
- Run 'sudo apt-get install clang libglib2.0-dev python3-dev'
- Run 'pip install https://github.com/lacsed/UltraDES-Python/releases/download/0.0.5/ultrades_python-0.0.5-py3-none-any.whl'


### import UltraDES

```py
import sys, ultrades, os
sys.path.append(os.path.dirname(ultrades.__file__))
from ultrades.automata import *
```

### Create States

```py
s1 = state("s1", marked = True)
s2 = state("s2", marked = False)
```

### Create Events

```py
e1 = event("e1", controllable = True)
e2 = event("e2", controllable = False)
e3 = event("e3", controllable = True)
e4 = event("e4", controllable = False)
```

### Create Automata

```py
G1 = dfa(
[
    (s1, e1, s2), 
    (s2, e2, s1)
], s1, "G1")
  
G2 = dfa(
[
    (s1, e3, s2), 
    (s2, e4, s1)
], s1, "G2")
```

## Operations with Automata

### Making a Parallel composition

```py
Gp = parallel_composition(G1, G2); 
```

### Showing automata in notebooks

In Colab, JupyterLab, classic Notebook and VS Code, an automaton (or Petri net, EFA or EFA
system) written as the last expression of a cell is drawn as a diagram. The diagram is static
SVG, so it is saved in the notebook and also shows on GitHub. The initial state has an entering
arrow, marked states are double circles, controllable events are solid blue edges and
uncontrollable events are dashed red edges.

```py
Gp                     # draws the diagram
show_automaton(Gp)     # same, as before
```

Graphviz (`dot`) is used when it is installed (Colab has it); otherwise a built-in Python layout
draws the diagram, with no extra software and no network access. Models with more than 30
states show a summary instead (`ultrades.notebook.options.max_states`), which points to
`ultrades.notebook.interactive_graph`.

Disablement stubs can be added with `nb.render(S, disabled=True)`: from each state, a short red dashed
arrow points up and is labelled with the events of the alphabet that have no transition in that state.
They are off by default (`nb.options.show_disabled`). For a supervisor, `nb.render(S, plant=G)` keeps only
the events that the plant enables in the corresponding state, that is, the events disabled by the supervisor.

### Notebook tools (`ultrades.notebook`)

```bash
pip install "ultrades-python[notebook]"   # adds ipywidgets, matplotlib and graphviz
```

```py
import ultrades.notebook as nb

nb.render(G, engine="python")             # Diagram object; .svg, .save("G.svg")
nb.render(S, plant=G)                    # supervisor with disablement stubs (events disabled by S)
nb.simulate(G, supervisor=S)              # widget: buttons for the enabled events, word, back, reset
nb.play(G, ["a1", "b1", "a2"])            # animation of a run (works in the saved notebook)
nb.Simulator(G, S).enabled_events()       # the same engine, driven from code
nb.interactive_graph(Big)                 # pan, zoom, drag and search; for thousands of states
nb.plot_gantt(heap, word)                 # UltraDES.MaxPlus heap of pieces as a Gantt chart
nb.plot_makespan(heap, {"w1": w1, "w2": w2})
nb.plot_worst_case_heights(mp.heap_automaton(heap), G, 10)
```

In the simulator, events that the supervisor disables in the current state are shown in red and
cannot be clicked. Diagrams, `play`, `Simulator` and `interactive_graph` need none of the
optional packages; `simulate` needs ipywidgets and the plots need matplotlib.

 ## What's new in 3.1.0

UltraDES-Python 3.1.0 follows [UltraDES 3.1.1](https://www.nuget.org/packages/UltraDES/3.1.1) and
[UltraDES.MaxPlus 3.1.1](https://www.nuget.org/packages/UltraDES.MaxPlus/3.1.1); since UltraDES-Python 3.1.1 it uses
[UltraDES 3.1.2](https://www.nuget.org/packages/UltraDES/3.1.2) and
[UltraDES.MaxPlus 3.1.2](https://www.nuget.org/packages/UltraDES.MaxPlus/3.1.2). The changes are additive:
existing functions keep their signatures.

### Pipes and common interfaces

```py
from ultrades import automata as ua, pipes, systems

run = pipes.start(G) | "a" | "b"          # lenient: stops on the first undefined event
run.is_defined, run.is_marked, run.trace
pipes.start(G) >> "a" >> "b"              # strict: raises on an undefined event
systems.interfaces(G)                     # ['IDiscreteEventSystem', ...]
systems.is_nonblocking(G); systems.reachable(G); systems.traces(G, 3)
```

### Petri nets

```py
from ultrades import petrinets as pn

net = pn.build("mutex", [("idle1", "enter1"), ("free", "enter1"), ...], places=[...])
m0 = pn.marking_of({"idle1": 1, "idle2": 1, "free": 1}, net)
pn.place_invariants(net); pn.minimal_siphons(net); pn.classify(net)
pn.is_live(net, m0); pn.liveness_levels(net, m0); pn.bound(net, m0)
pn.add_monitors(net, m0, pn.gmec({"cs1": 1, "cs2": 1}, 1, net))   # GMEC supervision
pn.prevent_deadlocks(pn.s3pr_net(...))                             # S3PR siphon control
pn.diagnose(pn.basis_marking_diagnoser(labelled, {"F1": ["f"]}), [b])
pn.solve_gspn(pn.gspn(net, timed={"fail": 1.0, "repair": 3.0}), {"up": 1})
```

Also: extended nets (inhibitor/reset arcs, capacities), labelled nets, state equation,
coverability graphs, timed event graphs.

### Conversions, EFAs and timed DES

```py
from ultrades import conversions, efa, timed

conversions.to_dfa(labelled_net); conversions.regex_from_dfa(G); conversions.dfa_to_petri_net(G)
count = efa.variable("count", 0, 2, 0)
efa.add_transition(buffer, "b", f1, "b", count < 2, [count.increment()])
efa.guards(efa.symbolic_supervisor(system))        # {'s1': 'count <= 1', ...}
ttg = timed.to_timed_transition_graph(atg)         # Brandin-Wonham timed DES
timed.supremal_controllable_sublanguage(plant, spec, forcible=[j])
```

### Max-plus algebra

```py
from ultrades import maxplus as mp

A = mp.matrix([[3, 7], [2, 4]])
mp.eigenvalue(A)                 # 4.5 (Karp)
mp.howard(A); mp.cyclicity(A); mp.star(A)
mp.cycle_time(mp.timed_event_graph(...))
mp.worst_case_growth_rate(mp.heap_automaton(model), G)
```

The .NET assemblies are still downloaded from nuget.org on first use (`net8.0` build on
.NET 8+, `netstandard2.1` elsewhere); `runtime_info()` reports which one was loaded.

 ## What's new in 3.0.0

UltraDES-Python 3.0.0 follows [UltraDES 3.0.0](https://www.nuget.org/packages/UltraDES/3.0.0).
All earlier functions keep their signatures. See [CHANGELOG.md](CHANGELOG.md) for details.

### Compositional and symbolic synthesis

```py
from ultrades import automata as ua, symbolic

sups = ua.compositional_modular_supervisors(plants, specs)      # nonconflicting modules
ua.is_conflicting_compositional(sups + plants)                  # False

S = symbolic.monolithic_supervisor(plants, specs,               # BDD-based synthesis
                                   variable_order="dcsh",
                                   reachability_algorithm="saturation")
symbolic.reachable_state_count(S)          # Python int, works for huge state spaces
x0 = symbolic.initial_state(S)             # one state per plant/specification
symbolic.enabled_events(S, x0)
symbolic.statistics(S)                     # BDD sizes, Weighted Event Span, ...
G = symbolic.to_automaton(S)               # explicit automaton when small enough
```

### Eclipse ESCET CIF models

```py
from ultrades import cif

model = cif.read_cif("factory.cif")        # finite-domain CIF 0.9 subset
sup = cif.synthesize(model)                # data-based symbolic synthesis
cif.reachable_state_count(sup)
v = cif.valuation(model, M="idle", R="a")
cif.enabled_events(sup, v)
```

### Opacity, detectability and bisimulation

```py
from ultrades import opacity, detectability, bisimulation

opacity.current_state_opacity(G, ["u"], ["secret"], initial_states="all")
detectability.is_strongly_detectable(G, ["u"])
bisimulation.is_observationally_equivalent(G1, G2, ["tau"])
```

### Behavior changes

- `write_bin` now writes the compact ULDS v1 format; `read_bin` reads both ULDS and
  UltraDES 2.x files. Use `write_bin_legacy` only for tools still on UltraDES 2.x.
- The opacity checks now use the automaton's initial state as the set of possible
  initial states (before, every state). Pass `initial_states="all"` to the functions in
  `ultrades.opacity` for the old setting.
- The UltraDES version was pinned to 3.0.0 (3.1.1 since UltraDES-Python 3.1.0, 3.1.2 since UltraDES-Python 3.1.1). Set `ULTRADES_NUGET_VERSION=latest` (or a
  specific version) to override it. `ultrades.runtime_info()` shows what was loaded.

 ## More Functions 
 
 See the [Wiki](https://github.com/lacsed/UltraDES-Python/wiki) for more implemented functions.
 
 ## Try UltraDES-Python
 
<a href="https://colab.research.google.com/github/lacsed/UltraDES-Python/blob/master/examples/UltraDES_Python_3_1_0_Examples.ipynb"><img src="https://img.shields.io/static/v1?label=Go%20to&message=Examples%203.1.0&color=blue&style=for-the-badge"></a>
<a href="https://colab.research.google.com/github/lacsed/UltraDES-Python/blob/master/examples/UltraDES_Python_Notebook_Visuals.ipynb"><img src="https://img.shields.io/static/v1?label=Go%20to&message=Notebook%20visuals&color=green&style=for-the-badge"></a>

The notebook covers the classic functions, the 3.0.0 features (compositional and symbolic synthesis, CIF, opacity, detectability, bisimulation, ULDS) and the new 3.1.0 features (pipe operators, common transition-system interfaces, Petri net analysis, supervision, diagnosis, GSPNs and TEGs, model conversions, EFAs, Brandin–Wonham timed DES and max-plus algebra). Earlier notebooks for UltraDES-Python 3.0.0 and 0.0.7 are kept for reference:

<a href="https://colab.research.google.com/github/lacsed/UltraDES-Python/blob/master/examples/UltraDES_Python_3_0_0_Examples.ipynb"><img src="https://img.shields.io/static/v1?label=Legacy&message=Examples%203.0.0&color=informational&style=for-the-badge"></a>
<a href="https://colab.research.google.com/drive/1g4vS4Yppzk8nzfzyO8Kna93LkOqxXYNc?usp=sharing"><img src="https://img.shields.io/static/v1?label=Legacy&message=Colab%20NB&color=purple&style=for-the-badge"></a>
<a href="https://colab.research.google.com/drive/1W3pWzNkyg1MMmAing3wZjBERyUJLpXN1?usp=sharing"><img src="https://img.shields.io/static/v1?label=Legacy&message=Examples&color=pink&style=for-the-badge"></a>

## Flexible Python inputs

Existing function names, positional calls and return types remain supported.
The wrapper also accepts these forms:

```python
from pathlib import Path
from ultrades import automata as ua, petrinets as pn

q0, q1 = ua.state('q0', marked=True), ua.state('q1')
a = ua.event('a', controllable=False)
G = ua.dfa([[q0, a, q1]], q0, 'G')  # tuples and Transition objects also work
H = ua.projection(G, 'a')          # one event/name or an iterable
C = ua.parallel_composition(g for g in [G, G])
S = ua.monolithic_supervisor(G, G) # individual automata or iterables
ua.write_xml(G, Path('G.xml'))

p = pn.place('p')
m = pn.marking({p: 2})            # also accepts (place, count) pairs
```

Event names are resolved against the supplied automaton. Unknown names raise
`ValueError`; creating a new event for inverse projection requires an event object
so that its controllability is explicit. Observer and opacity inputs also accept
individual events and states where collections were previously required.
`observer_property_verify` uses the relevant events; `create_observer` and opacity
functions use the unobservable events. Their existing tuple returns are preserved;
unpack the boolean explicitly instead of testing the tuple itself.

Petri net arcs accept `Arc` objects or `(origin, destination, weight)` triples.
Markings accept mappings or iterables of pairs. Counts retain support for numeric
strings and must fit a nonnegative `UInt32`. Input errors identify the offending
transition, arc or marking entry before passing it to .NET.
