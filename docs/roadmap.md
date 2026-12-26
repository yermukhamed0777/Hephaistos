# Roadmap

## Released in v0.3.0

[v0.3.0](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.3.0) is
published on [PyPI](https://pypi.org/project/hephaistos-metron/0.3.0/). It adds
the load-envelope CLI (`metron.envelope`), installed-wheel portability checks,
deterministic catalog modulus/density resolution, and the standalone robotics
sensor-mount example. The published package and documentation are current;
physical validation remains pending under [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5).

## Released in v0.2.0

[Metron v0.2.0](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.2.0)
is available on [PyPI](https://pypi.org/project/hephaistos-metron/0.2.0/).
The [uncertainty quantification module](uncertainty.md) adds seeded Monte Carlo
analysis, Sobol sensitivity indices and reliability-based sizing for inline
cases. See the [release notes](release-notes/v0.2.0.md) and the
[pre-release checklist](release-checklist-v0.2.0.md). Physical validation
remains pending until equipment is available.

## Released in v0.1.0

[Metron v0.1.0](https://github.com/yermukhamed0777/Hephaistos/releases/tag/v0.1.0)
is available on [PyPI](https://pypi.org/project/hephaistos-metron/0.1.0/). The release includes
an offline solver for a static rectangular cantilever, a versioned JSON case format,
a public Python API, Markdown reports, and optional FreeCAD geometry and STEP export.
It includes synthetic material examples and a CalculiX mesh study. The physical
stiffness comparison remains open. [Release notes](release-notes/v0.1.0.md)

## Unreleased — v0.4.0 candidate

The `feat/envelope-diagnostics-v040` branch declares version `0.4.0` and adds
model-validity diagnostics to the JSON contract and Markdown report, plus
catalog-backed, fail-closed load-envelope evaluation. It is **not published**;
published availability remains at v0.3.0. Physical validation under
[issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5) remains
pending, so the diagnostics are model-validity guidance only, not
certification.

## Next milestones

1. **Onboarding and Robocon pilot.** Give one teammate the
   [pilot packet](pilot/README.md) and have them use the published package on a
   real, non-safety-critical arm or mount. Record a case and report or a
   reproducible blocker. Use the result to choose the first follow-up fix.
2. **Physical stiffness repeat.** Run the
   [bench procedure](../benchmarks/cantilever/bench-procedure.md) when equipment
   is available, in parallel with usability work. Publish the raw three-cycle
   load and unload readings, zero drift, hysteresis, and per-cycle slope
   comparison. [Issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)
3. **Pilot-driven follow-up release.** Fix the highest-impact onboarding or
   reporting issue, and test the update from an installed wheel. Keep the CLI,
   JSON and Python contracts compatible or document and test a migration.
4. **Traceable user-supplied material data.** Test the
   [catalog guide](material-catalog.md) with a user supplying records with
   an applicable grade, temper, product form, thickness interval and exact
   source locator. Bundle real values only when their provenance and
   redistribution rights are established.
5. **Repeat use and one downstream workflow.** Collect a second independent
   use case and look for a repeat user or a documented notebook or script that
   consumes the Python API or JSON. Use real model-fit failures to decide whether
   to extend the mechanics or improve case authoring.

Gears, bearings, general optimization, a frontend and Hermes integration stay
outside these milestones until observed use supports expanding the scope.
