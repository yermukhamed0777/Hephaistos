# Roadmap

Where Hephaistos is now: Metron evaluates a static rectangular cantilever from a
unit-explicit JSON case, selects the lightest feasible material/thickness pair, and withholds
selection when yield evidence does not apply to the requested stock. The bundled catalog is
synthetic: it includes product-form-specific records that demonstrate a supported selection
and a withheld candidate. The 4 mm arm has a CAD model and a converging CalculiX mesh study.
A synthetic comparison workflow exists. No in-house measurement has been made.

The next milestones are ordered by dependency:

1. **Bench test.** When equipment is available, run the cantilever stiffness repeat
   ([procedure](../benchmarks/cantilever/bench-procedure.md), tracked in
   [issue #5](https://github.com/yermukhamed0777/Hephaistos/issues/5)) and publish the raw
   three-cycle loading/unloading readings, zero drift, hysteresis and per-cycle slope
   comparison. This must come first: it is the only open check of the physical model, and
   its data informs the exchange format below.
2. **Load-case exchange format and public API.** Use the cantilever case to define a
   versioned load-case exchange format (the proposed Hermes module) and a small public
   Python API for Metron. The existing CLI and JSON result contract stay stable.
3. **Geometry and report generation.** Generate editable FreeCAD geometry, STEP exports and
   reproducible reports from the same input case. Start with Markdown and add PDF when the
   report content is stable.
4. **Release readiness.** Check licensing and materials-data redistribution rights, prepare
   an installable release, and have one student or robotics teammate try it on a real task.
5. **Pilot-driven direction.** Use pilot feedback to choose the first mechanism calculation
   and decide whether cost or manufacturability should enter the optimization.

Out of scope until a later milestone: gears, bearings, general optimization and a broad API
rewrite.
