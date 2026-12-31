---
name: autoresearch-toolkit
description: Design and review bounded hill-climbing experiments for benchmarks, prompts, pipelines, or hyperparameters. Use a fixed metric, capped or explicitly uncapped spend, keep/revert decisions, and independent validation.
---

# Autoresearch toolkit

Select this toolkit for repeated, measurable experiments. Use ordinary
implementation for a bugfix and `python-performance-optimization` for one-shot
profiling. A mixed task can use profiling to choose a hypothesis and this
toolkit to evaluate it.

| Task | Read |
|---|---|
| Set up or run a bounded hill-climbing loop | [Experiment loop protocol](references/experiment-loop-protocol.md) and [evaluation integrity](references/anti-reward-hacking.md) |
| Review a candidate, investigate metric gaming, or qualify promotion | [Evaluation integrity](references/anti-reward-hacking.md) |

Before running, establish an authorized write set and execution target, a fixed
evaluation, independent correctness checks and a reproducible baseline. Set
iteration and wall-time limits in every case. Record a monetary cap or explicit
operator authorization for uncapped spend within the experiment's scope.
Resolve missing authority before dispatch. Keep the selected environment in
the plan even when execution is blocked. CI experiments run on actual CI
infrastructure throughout, with no fallback to a development VM or simulator.

Work in an isolated checkout and retain one owner.
The toolkit grants no authority to change agent or provider defaults, weaken
checks, publish, merge, deploy or run a background worker.
