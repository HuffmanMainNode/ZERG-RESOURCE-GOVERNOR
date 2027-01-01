# Zerg Resource Governor

**Resource admission, scheduling, budgets, and backpressure for Zerg Coding.**  
Role: decide whether work should be admitted, delayed, reduced, rerouted, or stopped.

## Purpose

Parallel workers can amplify throughput and resource consumption simultaneously. The Governor defines explicit limits and admission decisions across model usage, local compute, processes, network, retries, and time. Its objective is sustainable execution, predictable cost, and graceful degradation.

## Controlled dimensions

- Maximum active workers and child-worker depth.
- Provider token budgets and request limits where measurable.
- Cost ceilings, attribution, and per-task/project budgets.
- CPU, memory, disk, process count, and runtime duration.
- Network egress, tool-call count, and download limits.
- Provider rate limits, retry ceilings, and exponential backoff.
- Deadlines, priority, fairness, and reserved capacity.
- Shutdown grace period and checkpoint opportunity.

## Admission outcomes

| Decision | Meaning |
|---|---|
| ALLOW | Admit under current policy |
| DEFER | Wait for capacity or dependency |
| REDUCE | Lower concurrency or task scope |
| ROUTE | Select another compatible runtime |
| DENY | Reject because policy cannot be satisfied |

Each decision records policy version, inputs, measured values, unavailable metrics, reason, and expiry.

## Control loop

Collect measurements -> normalize units and source confidence -> evaluate hard limits -> estimate marginal load -> apply priority/fairness -> admit or throttle -> observe actual use -> reconcile estimates -> checkpoint or stop safely.

A worker's own usage estimate is not authoritative. Enforce limits at provider, orchestrator, OS, container, and billing boundaries wherever possible.

## Missing data and uncertainty

Unavailable metrics must remain unavailable. Estimates must be labeled as estimates and include source and confidence. Do not fabricate token usage, cost, CPU, or memory. Fail closed for hard safety ceilings when enforcement cannot be confirmed.

## Backpressure and graceful shutdown

When capacity is constrained, stop dispatching new work, defer low-priority tasks, reduce parallelism, request checkpoints, propagate cancellation, and preserve unfinished work. Avoid retry storms and synchronized retry loops.

## Interfaces

Define adapters for resource discovery, budget evaluation, admission decision, usage reconciliation, limit enforcement, cancellation, and shutdown. Every adapter declares which dimensions it can actually enforce.

## Working process supervisor

A local `zerg-gov run` command is implemented for externally supervised child processes. Captured stdout and stderr are drained concurrently and bounded independently (1 MiB per stream by default; configurable up to 64 MiB) so a noisy child cannot grow the supervisor's capture buffers without limit.

```bash
python -m pip install .
zerg-gov run --max-wall-seconds 120 --max-cpu-seconds 90 --max-memory-mb 768 --report .zerg/last-run.json -- python -m pytest -q
```

The supervisor starts a separate process group, enforces a wall-clock deadline, terminates the process tree on timeout, and records a structured run report without storing raw command arguments or environment values. Child processes receive a minimal environment allowlist by default, excluding API-key variables.

POSIX applies requested CPU and address-space ceilings with `setrlimit`. Windows currently supports wall-clock process-tree termination only; hard CPU/memory requests are rejected before launch. Captured output digests cover the retained bytes; the report explicitly records when either stream was truncated. This does not cap output written directly to inherited host streams when capture is disabled. The current unit suite is being expanded to verify the output cap on Linux and Windows.

This component does not enforce network egress, provider token/cost accounting, or filesystem isolation. Those capabilities remain separate work and must not be represented as enforced by this CLI.
## Machine-readable resource assets

- [Resource policy schema](schemas/resource-policy.schema.json).
- [Admission decision schema](schemas/admission-decision.schema.json).
- [Resource policy example](examples/resource-policy.example.json).
- [Admission decision example](examples/admission-decision.example.json).
- [Architecture](docs/ARCHITECTURE.md), [repository descriptor](zerg-repository.json), [agent contract](AGENTS.md), and [LLM index](llms.txt).
