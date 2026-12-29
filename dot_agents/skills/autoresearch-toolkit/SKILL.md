---
name: autoresearch-toolkit
description: Design and review bounded hill-climbing experiments for benchmarks, prompts, pipelines, or hyperparameters. Use when iterating against a fixed metric with explicit budgets, keep/revert decisions, and independent validation.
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

Before starting, establish an authorized write set, fixed evaluation,
independent correctness checks, a reproducible baseline and explicit
iteration, wall-time and cost caps. Stop and resolve missing inputs before
running candidates. Work in an isolated checkout and retain one owner.
The toolkit grants no authority to change agent or provider defaults, weaken
checks, publish, merge, deploy or run a background worker.
