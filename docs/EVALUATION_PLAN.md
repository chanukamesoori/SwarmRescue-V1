# Evaluation plan

The Phase 4 framework and initial paired pilots are implemented. See
[experimental methodology](EXPERIMENT_METHODOLOGY.md) for actual policies, metrics,
commands, outputs and results. The following original design remains a guide for
expanding the seed set and sensitivity analysis.

Run multiple paired seeds, with and without an assigned-drone failure. Record
accessible coverage over time, survivor detection rate, total movement, logical
messages, completion tick and reassignment delay. Report distributions and paired
differences, including failed/incomplete runs, not just the best demonstration.
Document whether broadcast fan-out counts once or per receiver. Add per-agent
observation histories before measuring overlap. Record scenario generation,
parameters and protocol versions alongside each exported result.
