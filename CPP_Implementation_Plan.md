# Mercurius C++ Implementation Plan

## Goal and boundaries

Build a standalone C++ implementation of the existing Mercurius event-transport
contract, with recognizable language-appropriate parity with Python. The
current repository has no tracked C++ implementation or bindings. Python
remains independently usable; C++ is not a Python rewrite.

- Use C++17 as specified in [project.ini](project.ini), Premake as the build
  system, and Google Test for tests. The initial distribution is a source
  build, targeting Windows, Linux, and macOS.
- No other dependencies have been selected. Do not assume a JSON library,
  package manager, bindings generator, logging framework, or benchmark
  framework. Choose how Premake and Google Test are obtained and pinned during
  setup; document license and offline/reproducibility implications.
- Treat the phases below as development milestones, not automatic version
  bumps. Keep Python refinements within 0.5.x; do not introduce unrelated
  capabilities or conceptual scope beyond 0.5.x during this work. Completion
  of C++ is necessary for 1.0.0, not by itself permission to release it.
- New features and broad redesigns wait until after 1.0.0. Bindings remain
  undecided: establish parity first, benchmark, and then decide whether they
  are necessary and worthwhile. Do not select a binding technology now.

[Semantics](docs/Semantics.md) describes the current Python behavior. This plan
is not evidence that downstream Domus integration has been completed.

## Phase 0: Freeze parity and resolve design decisions

1. Inventory each Python public concept, behavior, edge case, and test against
   the semantic reference. Create a parity checklist mapping each applicable
   rule to a future C++ API and Google Test. Record intentional, approved
   language-specific differences rather than assuming identical signatures.
2. Decide and document the C++17 event payload representation, type and
   timestamp/source representations, and ownership/mutability of events
   shared between queues. Preserve generic application-defined event meaning
   without requiring an unchosen serialization dependency.
3. Decide subscription handle and subscriber ownership, destruction and
   explicit unsubscribe, callback representation, error reporting, and
   exception boundaries. Match observable lifetime and isolation semantics
   where applicable; specify any unavoidable differences explicitly.
4. Specify worker and bus ownership, RAII/destruction, self-stop/self-shutdown,
   drain and discard, timeouts, and how worker state remains alive until a
   timed-out or self-stopping callback exits. Never self-join, destroy a
   joinable thread, or access destroyed objects.
5. Decide supported compiler/toolchain versions for Windows, Linux, and macOS,
   Premake generators/configurations, Google Test acquisition, and the
   source-consumer interface. Identify how shared metadata is read from
   `project.ini` without assuming an additional INI dependency.

**Exit:** Decisions and parity matrix are reviewed against Python and
documented before implementation; unresolved choices are not treated as
implemented behavior.

## Phase 1: Build and test foundation

1. Create a minimal `cpp/` source, public-header, and test layout, with a
   Premake workspace and distinct library and Google Test targets. Provide
   Debug and Release configurations using C++17.
2. Generate, build, and run a minimal Google Test executable on each supported
   platform using the selected native toolchain. Document exact setup,
   generation, build, and test commands, including dependency acquisition.
3. Consume applicable shared project metadata consistently and make missing
   or invalid required metadata fail clearly. Avoid committing generated build
   output. Add a minimal source-consumer build check.

**Exit:** Clean source checkouts can build and run the smoke test on Windows,
Linux, and macOS; commands and prerequisites are reproducible.

## Phase 2: Events, subscriptions, and queues

1. Implement event types and payload/metadata handling per the approved design;
   verify validity, lifetime, and application-defined types.
2. Implement subscriber/callback and subscription handles, exact type
   matching, deduplication, idempotent unsubscribe, ownership, and counters.
3. Implement independent FIFO queues, one worker per queue, subscription
   snapshots, callback execution without registry locks, and callback
   exception isolation. Add allow-list and predicate filtering, preserving
   filter order and reporting rejected/failed events as specified.
4. Test FIFO, independent workers, no callbacks on the publisher thread,
   reentrant operations, subscriber retention/release, predicate and callback
   failures, and counters. Use synchronization primitives rather than sleeps.

**Exit:** Focused Google Tests pass, and the parity matrix identifies both
covered behavior and any remaining differences.

## Phase 3: Bus, lifecycle, and runtime

1. Implement independent buses with default/custom queues, queue ownership
   checks, fan-out and accepted-queue counts, plus the agreed runtime and
   default-bus conveniences where they map meaningfully to C++.
2. Implement stop/restart and terminal shutdown, drain/discard, timeouts,
   callback-initiated lifecycle calls, and safe destruction. Apply the
   documented rule for callback publishes during drain; do not promise
   delivery for races beyond the shared contract.
3. Add deterministic tests for in-flight unsubscribe, simultaneous
   publish/subscribe/unsubscribe, shutdown races, blocked callbacks, restart
   before worker exit, multiple buses, and cleanup. Bound waits and ensure
   failed tests still release worker threads.
4. Validate statistics and error reporting, and update the parity matrix with
   evidence and any explicitly approved language-specific differences.

**Exit:** The core contract and lifecycle edge cases pass Google Tests without
deadlocks, leaks, or reliance on timing luck in the supported configurations.

## Phase 4: Integration, parity, and source release readiness

1. Add a small standalone C++ consumer and examples for ordinary publishing,
   filtering, lifecycle, and failure handling. Document public API, ownership,
   threading, shutdown, and source-build instructions.
2. Run the parity matrix against Python tests and shared semantics. Test
   Windows, Linux, and macOS in Debug and Release using the selected
   toolchains; add platform-appropriate sanitizers or diagnostics where
   available. Record untested combinations and resolve release blockers.
3. Build from a clean checkout and compile/run the consumer against the public
   headers and library without private source includes. Add CI for generation,
   builds, and Google Tests on the supported platforms.
4. Update shared architecture/semantics and the changelog for completed work.
   Verify version metadata and document known limitations. Separately track
   downstream Domus integration rather than assuming it from library tests.

**Exit:** The parity checklist, supported platform builds, tests, consumer
example, and documentation are complete, with release-blocking issues closed.

## Phase 5: Benchmark and decide on bindings

After parity, measure representative equivalent Python and C++ workloads,
including enqueue/dispatch throughput, latency, and shutdown behavior. State
hardware, OS, compiler/interpreter, build mode, workload, methodology, and
variance; distinguish language-runtime costs from library behavior. Avoid
claims based only on microbenchmarks.

Use the results and actual integration needs to decide whether bindings are
worth pursuing and when. If selected, make a separate design and release-scope
decision covering ownership, callback threading/GIL, exceptions, packaging,
and cross-language tests; no bindings dependency or implementation is assumed
here. The 1.0.0 release decision must explicitly account for that outcome,
remaining integration evidence, and project-wide release readiness.

## Out of scope

Persistence, replay, retries, priorities, bounded queues, cross-process
delivery, worker pools, extra frameworks, and other capabilities beyond
existing semantics wait until after 1.0.0. Do not expand the C++ API merely
because a library or implementation technique makes it convenient.
