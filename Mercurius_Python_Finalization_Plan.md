# Mercurius Python Finalization Plan

## Scope and baseline

This plan reflects the repository as reviewed on 2026-12-19. Only small fixes,
tests, documentation, packaging, and release refinements belong in the 0.5.x
Python finalization work. This includes the small Mercurius convenience object,
project-specific errors, and Livy integration specified below. Preserve the
existing public API and behavior except for explicitly documented, narrowly
scoped changes needed for these items or a focused bug fix.
Defer new capabilities and architectural redesign until after 1.0.0, when the
C++ implementation is complete. Do not treat this plan as authorization to
change the project version.

The shared metadata and Python package report 0.5.1; C++ and bindings have no tracked implementation.
On the review machine (Windows), `python -m pytest -q` from `python/` passed **167 tests**
on Python 3.14.7. This is one local run, not proof for every supported Python,
operating system, or installation method.

## Repository status

| Objective | Repository evidence and status |
|---|---|
| Extract a generic Python core and independent buses | Implemented in [`python/src/Mercurius`](python/src/Mercurius); no Domus references were found in the Python tree. The broader downstream migration has not been verified here. |
| Default/custom FIFO queues, subscriptions, subscribers, filtering, lifecycle, reentrancy, and exception isolation | Implemented with focused tests and documented in [Semantics](docs/Semantics.md) and the [Python API](docs/Mercurius.md). Callable subscribers are supported in addition to objects. |
| Document and validate observable semantics | Largely documented and tested; targeted concurrency, lifecycle, and packaging checks remain below. |
| Install Python independently and verify the external Domus migration | Packaging exists, but clean wheel/sdist installation and the separate Domus migration/removal of its old implementation have not been verified in this review. Repository tests alone cannot establish downstream completion. |
| C++ implementation and integration; optional bindings | Not implemented. These are separate from Python finalization; see [CPP_Implementation_Plan.md](CPP_Implementation_Plan.md). |

The Python implementation defines these behaviors: callbacks run on
queue workers; subscribers are strongly retained; normal publishes to stopped
queues are dropped; and a queue's own callback may publish during a draining
stop. Preserve the documented contract, including its limitations.

## Implementation review findings

The 2026-12-19 review inspected the Python core, relevant tests, and public
documentation. Coordinated local reproductions confirmed the findings below;
the existing suite still passed **167 tests** on Windows/Python 3.14.7. The
reproductions are review evidence, not committed regression tests. No fixes
have been made yet.

### High priority: lifecycle and delivery

1. **Subscribe can race shutdown.** `EventBus.subscribe()` checks the bus under
   its lock but adds the subscription after releasing it. If shutdown finishes
   in between, subscribe can return an active subscription on a closed bus's
   detached queue, retaining the subscriber. See
   [`event_bus.py`](python/src/Mercurius/event_bus.py#L84).
2. **Workers can start after shutdown.** `EventBus.start()` snapshots queues
   before starting them, and construction registers a bus before starting its
   default queue. In coordinated reproductions, shutdown completed between
   those steps and a worker subsequently started on a closed, untracked bus.
   See [`event_bus.py`](python/src/Mercurius/event_bus.py#L30) and
   [`runtime.py`](python/src/Mercurius/runtime.py#L29).
3. **Creating a queue on a stopped bus starts it.** After `stop()`, creating a
   custom queue and publishing returned one accepted queue and delivered the
   event even though `bus.is_running` was false. This conflicts with the bus
   documentation's statement that publishing while stopped drops events.
   See [`event_bus.py`](python/src/Mercurius/event_bus.py#L65).
4. **Timed-out shutdown misreports subsequent completion.** A blocked callback
   made `shutdown(timeout=0)` return `False`, but a second call returned
   `True` while its worker was still alive. The same reproduction showed that
   `shutdown(drain=True)` releases subscriptions after the timeout, so a
   pending event was not delivered when the worker resumed. Resolve and
   document the intended drain/cleanup contract rather than treating a
   timeout as a completed drain. See
   [`event_bus.py`](python/src/Mercurius/event_bus.py#L137) and
   [`event_queue.py`](python/src/Mercurius/event_queue.py#L180).

### Medium priority: correctness and resource use

5. **Skipped deliveries inflate statistics.** If an earlier callback blocks
   after a subscription snapshot and a later subscriber is unsubscribed, the
   later callback is skipped but the queue's `delivered` counter still
   increases. A reproduction recorded two deliveries for one actual callback.
   See [`event_queue.py`](python/src/Mercurius/event_queue.py#L225) and
   [`subscription.py`](python/src/Mercurius/subscription.py#L110).
6. **Unused event-type registry entries accumulate.** Unsubscribing removes
   subscriptions from lists but leaves empty type keys behind. After 1,000
   unique subscribe/unsubscribe operations, the queue had zero active
   subscriptions and 1,000 retained type keys. See
   [`event_queue.py`](python/src/Mercurius/event_queue.py#L202).
7. **Malformed subscriber objects are accepted.** An object whose `on_event`
   attribute is `None` is accepted at subscription time and later causes a
   logged callback failure. Validate the callable interface at registration
   without rejecting valid callable or object subscribers. See
   [`event_queue.py`](python/src/Mercurius/event_queue.py#L96).

### Documentation gaps

- The [Python API quick start](docs/Mercurius.md#quick-start) unsubscribes
  immediately after asynchronous `publish()`, so its callback may never run.
  The [basic example](examples/python/basic.py) has the same issue for its
  object subscriber. Synchronize before unsubscribing or allow a draining
  shutdown to complete first; test the intended observable output.
- The [API reference](docs/Mercurius.md#eventbus) calls `publish()` non-blocking,
  but predicates run synchronously on the publishing thread and can block it.
  Clarify that publishing does not wait for subscriber callbacks, while
  filters run inline. Also specify the timeout scope across multiple queues
  and the outcome of an incomplete shutdown after its behavior is settled.

## Project error handling and diagnostics

Implement a consistent Mercurius-specific exception taxonomy for synchronous
errors. Define a common project exception and specific errors for invalid
inputs and lifecycle operations; use appropriate built-in exception base
classes where practical so existing `TypeError`, `ValueError`, and
`RuntimeError` handlers remain compatible. Document the hierarchy, operation,
and relevant bus or queue context. Do not silently convert failures into
success-shaped results.

| Situation | Planned handling |
|---|---|
| Invalid event, event type, subscriber, or foreign queue | Raise an appropriate project exception compatible with the existing built-in exception contract where practical. |
| Start, subscribe, or create a queue after shutdown; restart while a worker remains alive | Raise a project lifecycle exception with actionable context; no worker or subscription may be left behind. |
| Publish to an already shut-down bus | Prefer raising a project-specific invalid-bus exception compatible with `ValueError`. This intentionally changes the current return value of `0`; document the compatibility impact. If this cannot be implemented safely, retain `0`, log the lifecycle failure with Livy when logging is enabled, and document the limitation below. |
| Publish to stopped queues or an event rejected by filters | Preserve the existing acceptance count and filtered/dropped counters; zero accepted queues is not necessarily an error. Reentrant publishes during drain retain the documented behavior. |
| Publish or subscribe racing with stop/shutdown | Synchronize the lifecycle transition and define its ordering: an operation that loses to terminal shutdown must report the applicable lifecycle failure, without orphan workers or subscriptions. Document any already-accepted partial fan-out and never imply that reported failure reverses delivery. |
| Stop or shutdown times out, or is called by its own worker | Preserve an explicit incomplete result; never report completion while workers remain alive. Record actionable diagnostic context through Livy when enabled, and document drain and cleanup consequences. Repeated shutdown and unsubscribe remain safe. |
| Predicate or subscriber callback raises | Preserve isolation: log the exception through Livy with queue and event context, maintain the appropriate counters, and continue other deliveries. Do not throw a worker-thread callback exception into the publishing thread. |
| Unexpected internal failure | Report it explicitly with operation/context and preserve exception chaining when raising; do not silently suppress it or claim completion. |

If the closed-bus fallback is needed, users can inspect Livy's last failure
directly or through the Mercurius object when logging is enabled. A zero return
can also mean stopped or filtered queues, and last-failure state may be stale
or reflect another operation, so it must not be presented as a reliable
per-publish result. With logging disabled there is no Livy last-failure
facility; document this limitation explicitly. Do not manufacture a failure
for an ordinary filter rejection.

### Livy integration

- [ ] Add [`auctor-utils`](https://pypi.org/project/auctor-utils/) as a runtime
  dependency and use only its
  [Livy](https://nomadiidamon.github.io/Auctor/livy.html) logging component.
  Select a tested compatible dependency range, retain Python 3.10 support,
  and update packaging, installation documentation, and clean-artifact checks.
- [ ] Allow the Mercurius object and runtime construction/configuration to
  accept an optional Livy instance or Livy category and a logging-disabled
  option. The current runtime is module-based: define a backward-compatible
  configuration or construction path rather than assuming it is already an
  object. Propagate the configured logger to buses and queues consistently.
- [ ] When logging is enabled and no logger is supplied, create a default Livy
  instance; when disabled, do not log or provide last-failure access.
  Document Livy's file and implicit-initialization behavior, initialization
  failures, and explicit ownership and shutdown rules. Never close a
  caller-supplied logger. Avoid creating files merely by importing Mercurius.
- [ ] Define how process-wide runtime logging configuration interacts with
  multiple Mercurius objects and injected categories, without silently
  overwriting another caller's logger. Ensure logging failures are surfaced
  according to the documented contract, without masking the primary error.
- [ ] Test injected Livy instances and categories, default creation, disabled
  logging, last-failure access, caller-owned logger lifetime, initialization
  failure, and asynchronous exception isolation. Verify logs contain useful
  context without relying on or logging event payload contents.

## Mercurius convenience object

- [ ] Add a small `Mercurius` object that accepts an optional bus at
  construction and defaults to the existing process-wide default bus when
  none is supplied. Delegate publish, subscribe, queue creation, relevant
  lifecycle and runtime operations, and last-failure access to existing
  components; do not create a second event-delivery implementation.
- [ ] Accept the optional Livy instance or category and logging-disabled
  configuration described above. Specify how the object's diagnostics relate
  to the process-wide runtime and existing bus, including shared versus
  conflicting configurations. Make bus and runtime shutdown effects explicit:
  the default bus and runtime can be shared by other callers.
- [ ] Preserve existing module-level helpers, direct bus APIs, and their
  documented behavior except for the explicit closed-bus decision above.
  Document usage, ownership, shutdown, error propagation, and the distinction
  between `import Mercurius` and the new object.
- [ ] Test an injected bus and the default bus, method delegation, lifecycle
  and exception behavior, shared-bus ownership, logging on/off, and
  last-failure access. Ensure the object does not unintentionally close a
  caller-owned bus or logger.

## Work items

### 1. Establish the release baseline

- [ ] Keep release status accurate without implying that C++, bindings, or
  downstream integration are finished. Keep `project.ini`, `Doxyfile`, and
  `python/src/Mercurius/__init__.py` synchronized on an actual release.
- [ ] Map each Python finalization criterion to an implementation, test, or
  document; explicitly label external or unverified criteria.
- [ ] Check the API reference and examples against the actual exports and
  documented behavior; update only discrepancies. Avoid changing a published
  semantic guarantee merely to make a test pass.

### 2. Close targeted behavior and test gaps

- [ ] Fix the confirmed lifecycle races and stopped-bus queue inconsistency
  above. Add deterministic tests that pause subscribe or start at the relevant
  boundary while shutdown completes, including construction versus runtime
  shutdown. Verify no active detached subscriptions or orphan workers remain;
  cover create-queue/stop/start combinations. Avoid joining worker threads
  while holding a lock their callbacks need. Apply the lifecycle error and
  diagnostics contract above to rejected operations.
- [ ] Resolve timed-out and callback-initiated shutdown behavior, including
  pending events and repeated calls. Ensure completion results accurately
  report whether workers have finished, then test and document the chosen
  drain, subscriber-release, timeout, and incomplete-result diagnostics.
- [ ] Correct delivery counts for inactive subscriptions, remove empty
  event-type registry entries, and reject non-callable `on_event` attributes.
  Add focused regression tests for each, preserving valid subscriber forms.
- [ ] Correct the quick start and basic example and clarify synchronous filter
  execution and multi-queue timeout behavior. Test observable example output,
  not just successful process exit.
- [ ] Add deterministic, event/barrier-coordinated tests for subscribe and
  unsubscribe racing with dispatch. Assert the existing guarantee: a callback
  whose subscriber reference was already captured may still run; later
  deliveries skip inactive subscriptions. Avoid sleep-based timing assertions.
- [ ] Exercise publish racing with stop and shutdown, including a queue
  snapshot taken before closure. Verify the lifecycle error/diagnostics
  contract, safety, and documented guarantees; document partial fan-out and
  any outcome that is intentionally nondeterministic rather than inventing a
  delivery guarantee.
- [ ] Exercise callback-initiated stop/shutdown, timeout with a blocked
  callback, restart while the old worker is alive, drain versus discard, and
  reentrant publish during drain where existing tests leave a gap. Verify
  eventual worker cleanup and subscription lifetime without hanging tests.
- [ ] Test partial `BaseSubscriber.unsubscribe_from()` on a multi-type
  subscription using an allow-list and a predicate-filtered custom queue.
  The replacement uses the same queue and its allow-list; a bypass has not
  been established. Check remaining types and subsequent event delivery.
- [ ] Clarify and test only meaningful metadata/payload edge cases: local ISO
  timestamp behavior, separate default payload dictionaries, and the shared,
  mutable event object delivered to subscribers. Do not promise immutability,
  deep copies, UTC, or timezone awareness without a deliberate API decision.
- [ ] Check filter exceptions, callback failures, project exceptions, Livy
  diagnostics, counters, and unsubscribe idempotence at lifecycle boundaries.
  Add focused tests for missing behavior or uncovered races, not duplicates
  of existing cases. Fix verified defects narrowly and document observable
  corrections.

### 3. Verify packaging and supported environments

- [ ] Run the full test suite on Windows, macOS, and Linux, using Python 3.10
  and at least one current supported interpreter on each platform. Require all
  combinations to pass and record the results. Run the examples as well.
  Existing package verification runs on Python 3.10 but only on `v*` tags.
  Consider a small pull-request test matrix if it can be added without
  expanding the project's dependency or support policy.
- [ ] Build both wheel and sdist using the existing release tooling, run
  `twine check`, and install each artifact into separate clean environments
  outside the repository. Import `Mercurius` and perform a minimal
  publish/delivery/shutdown smoke test. Verify sdist metadata works without
  the parent repository's `project.ini`, the declared `auctor-utils`
  dependency is installed, and no unintended runtime dependency is introduced.
- [ ] Verify the documented example runner and documentation build where their
  existing tools are available. Record failures or unavailable tools rather
  than treating a local pytest pass as proof that publishing or docs work.

### 4. Reconcile integration and release readiness

- [ ] In the separate Domus project, verify the external package import,
  application-level event adapters, tests, and removal of the old internal
  implementation; link the evidence or leave this integration criterion open.
  Do not modify the downstream repository as part of this plan without
  separate authorization.
- [ ] Record completed, notable work under Unreleased in
  [CHANGELOG.md](CHANGELOG.md), excluding plan-only changes. At an actual
  release, transfer those entries to a dated 0.5.x section, update comparison
  links and version metadata, and run the existing version checks.

## Exit criteria

Python finalization is ready when the applicable criteria above have evidence,
the Mercurius object and error/diagnostics contract are implemented and
documented, the confirmed findings are fixed or explicitly resolved, the targeted
race/lifecycle gaps are resolved or explicitly documented, the
test suite passes on Windows, macOS, and Linux, clean artifact smoke checks
pass in the selected environments, examples
and public documentation agree, and any downstream-only requirement is
verified or clearly left open. This does not certify C++, bindings, or a
1.0.0 release.

## Deferred until after 1.0.0

Persistence, replay, retries, priorities, bounded queues, cross-process
delivery, worker pools, and other new capabilities or broad redesigns are not
Python finalization work. Bindings are a separate decision after C++/Python
parity and benchmarking, not an assumed dependency of the Python package.
