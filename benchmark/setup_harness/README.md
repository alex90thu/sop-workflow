# Reviewed SOP nodes to work orders

This is the reproducible, single-worker scheduling example used in Figure 4. It schedules the same 3 A, 1 B and 7 C setups as Figure 3b. Figure 3b has a fixed 8 h shift maximum. Here the worker supplies 7–9 h of labor per day, with at most 9 elapsed hours per shift and 40 h of labor per week. The example requires at least one overnight split.

## Replay the published decisions

From the repository root, use Python 3.10+ with the standard library:

    python benchmark/setup_harness/run.py deepseek-chat --replay
    python benchmark/setup_harness/run.py deepseek-reasoner --replay
    python benchmark/setup_harness/run.py qwen3.8-27b --replay

Run python benchmark/setup_harness/test_replay.py for an offline check of all three recorded schedules. The replay reads integer decisions from decisions.json. Every decision passes through the same feasibility and coverage checks as a live response. Outputs default to results/ under this directory. Set SATO_OUTPUT to use another directory. Use separate output directories for new experiments to preserve earlier runs.

## Live run

Set SATO_BASE_URL to your OpenAI-compatible endpoint base URL and SATO_API_KEY in the process environment. Run one of the commands above without --replay. Use --mix 3 1 7 to specify counts. Each endpoint chooses one admissible pattern per shift. A live run can produce a different schedule. The reasoning endpoint requested low reasoning effort and a 16,000-token completion limit after exhausting the initial 3,500-token cap. selections.csv records each accepted choice, its menu size and the usage reported for that response. Local live traces may contain provider metadata and reasoning; the public replay uses only the selected IDs.

## Input and output

registry.csv contains the reviewed setup positions and source task and unit identifiers. Within this example, A/B/C are fixed SOP families and one reviewed C checkpoint is enabled. H covers positions 1–14 and T covers 15–19. Within each pattern, segments are enumerated in tail, A, B, whole C, head order. This restriction defines the menu used for this demonstration. The host enumerates individually legal shift patterns, filters them by whether the outstanding work admits a feasible continuation, and presents the remaining IDs to the model together with the number of new overnight splits, hands-on minutes and elapsed minutes. Tails resume in order on the next working day. The worker cannot overlap or merge nodes. An infeasible mix raises an error.

The node CSV has one row per execution, including zero-duration positions. start_min and end_min are measured from 08:00 in each shift. The plan JSON records daily labor and elapsed minutes. The collection CSV assigns follow-up clocks to a separate worker. The public comparison is one workload and one realized schedule per model configuration. The host supplies the feasibility search.

## Draw Figure 4

After replaying all three models, install the packages in requirements-plot.txt and make Poppler pdftoppm available on PATH. Use Arial for the manuscript typography.

    python benchmark/setup_harness/plot.py

The script combines the archived SOP lineage panel, three node-derived Gantt charts and daily labor from reference.csv (the Figure 3b schedule). It writes PDF, SVG and PNG to the output directory. See [the draft extraction example](SOP_TO_NODE.md) for a worker-reviewed handoff from prose to nodes.

![Published case, three model schedules and the deterministic reference](Figure_4.png)
