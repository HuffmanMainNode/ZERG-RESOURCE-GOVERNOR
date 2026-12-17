# Resource Governor Architecture

## Purpose
Control swarm scale and resource use through admission, measurement, backpressure, and graceful shutdown.

## Components
Measurement adapters; policy evaluator; budget ledger; concurrency scheduler; provider rate-limit adapter; OS resource controller; retry/backoff manager; cancellation and checkpoint coordinator; usage reconciliation.

## Admission sequence
Collect source-attributed measurements -> mark missing metrics -> evaluate hard ceilings -> evaluate budget and priority -> return ALLOW/DEFER/REDUCE/ROUTE/DENY -> enforce at runtime boundary -> reconcile actual use.

## Resource dimensions
Worker count and depth, tokens, provider cost, CPU, memory, disk, process count, runtime, network egress, tool calls, retries, deadlines, and shutdown grace period.

## Policy principles
Hard ceilings are not overridden by worker estimates. Unavailable data remains unavailable. Estimates are labeled with source and confidence. Backoff must be bounded and jittered. Admission decisions record policy version and reason.

## Graceful degradation
Stop new dispatch, defer low priority work, reduce concurrency, request checkpoints, propagate cancellation, and preserve unfinished work. Avoid retry storms.

## Status
Policy and interface architecture. Provider billing integrations and OS-level enforcement are not claimed.