# Zerg Resource Governor

Resource admission, scheduling, and backpressure for Zerg Coding.

The Governor decides whether work should be admitted, delayed, reduced, rerouted, or stopped.

## Controlled dimensions

- Active workers and child-worker limits
- Token budgets where provider data is available
- Cost ceilings and attribution
- CPU, memory, disk, and process ceilings
- Provider rate limits and retry budgets
- Network and tool-call budgets
- Deadlines, priorities, and graceful shutdown

A worker's estimate of its own usage is not authoritative. Enforce limits at orchestration, provider, OS, or billing boundaries wherever possible. Unavailable metrics must be marked unavailable, never fabricated.

Admission outcomes: ALLOW, DEFER, REDUCE, ROUTE, DENY. Each decision records policy version, measured inputs, uncertainty, and reason.

**Status:** policy and interface proposal; concrete enforcement requires adapters and tests.