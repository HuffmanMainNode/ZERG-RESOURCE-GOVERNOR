# Admission Policy

Evaluate priority, deadline, dependency readiness, estimated work and uncertainty, active workers, provider limits, CPU/memory/disk/process headroom, remaining cost budget, duplicate-work risk, and recovery capacity.

Prefer bounded batches over unbounded spawning. Use exponential backoff with jitter for transient provider limits. Do not retry non-idempotent side effects without reconciliation. On breach, stop new admissions, request graceful cancellation, then apply documented hard-stop policy. Preserve checkpoints and record workers whose termination cannot be confirmed.