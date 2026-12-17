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

## Current status

Policy and interface proposal. No provider billing integration, OS-level resource controller, or live usage telemetry is claimed. Concrete enforcement requires runtime adapters and measured tests.
## Machine-readable resource assets

- [Resource policy schema](schemas/resource-policy.schema.json).
- [Admission decision schema](schemas/admission-decision.schema.json).
- [Resource policy example](examples/resource-policy.example.json).
- [Admission decision example](examples/admission-decision.example.json).
- [Architecture](docs/ARCHITECTURE.md), [repository descriptor](zerg-repository.json), [agent contract](AGENTS.md), and [LLM index](llms.txt).
