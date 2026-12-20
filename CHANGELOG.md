# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

Add completed, notable implementation, documentation, build, and test changes
under Unreleased as they are made. Move them to a dated version section when
releasing. Changes solely to migration or finalization plans are not recorded.

## [Unreleased]

### Added

- Added a dedicated documentation page for runnable Python examples.

### Changed

- Configured Doxygen to display Python examples as example content rather than
  implementation source files.

### Fixed

- Fixed bus shutdown races that could retain subscriptions or start workers
  after terminal shutdown.
- Fixed custom queue creation on stopped buses and repeated shutdown results
  after a timed-out worker.
- Fixed delivery statistics for inactive subscriptions, removed empty
  event-type registry entries, and rejected subscribers with non-callable
  `on_event` attributes.

## [0.5.2] - 2026-12-19

### Changed

- Updated the project, Python package, and Doxygen version to 0.5.2.
- Added the changelog to the documentation site and its deployment workflow.

## [0.5.1] - 2026-11-05

### Changed

- Updated the project, Python package, and Doxygen version to 0.5.1.
- Corrected Python README documentation and example links and simplified the
  main README.

### Fixed

- Updated the documentation workflow to run when shared project metadata changes.

## [0.5.0] - 2026-11-04

This is the first tagged release in this repository. It includes the earlier
extraction and development work recorded in the repository history.

### Added

- Extracted Mercurius from Domus-AI into an independent project.
- Implemented the generic Python event bus, independent FIFO queues,
  subscriptions, subscribers, filtering, runtime management, and lifecycle
  controls.
- Added Python tests and runnable examples covering delivery, filtering,
  concurrency, failures, reentrancy, lifetime, and shutdown.
- Added concepts, architecture, semantics, and Python API documentation.
- Added contributor guidance, a code of conduct, and optional pre-commit hooks.
- Added shared project metadata, Python distribution packaging, and workflows
  for package verification, publishing, and documentation deployment.

### Changed

- Removed Domus-specific event-system knowledge from the Python core.
- Configured Doxygen documentation and examples for the standalone project.

### Fixed

- Corrected Doxygen example and documentation paths.

[Unreleased]: https://github.com/nomadiidamon/Mercurius/compare/v0.5.2...HEAD
[0.5.2]: https://github.com/nomadiidamon/Mercurius/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/nomadiidamon/Mercurius/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/nomadiidamon/Mercurius/tree/v0.5.0
