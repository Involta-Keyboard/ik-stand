"""Business flows of the speech benchmark (stapel_core.flows).

Views import these flows and annotate their methods with ``@flow_step``;
this module imports nothing from the views.
"""

from stapel_core.flows import Flow

BENCH_SAMPLES = Flow(
    "ik_bench.samples",
    title="Benchmark samples",
    description=(
        "A signed-in member adds a sample by uploading a file or dictating in the "
        "browser; the stand stores it as WAV 16 kHz mono and names it after the "
        "submission time when no title is given. The reference may come later; "
        "editing it re-scores the sample's cells without transcribing again."
    ),
    actors=["member"],
)

BENCH_CONFIGS = Flow(
    "ik_bench.configs",
    title="Benchmark configurations",
    description=(
        "Matrix columns: an engine model and its decode options. Each one shows "
        "whether the engine serves it now and under which licence."
    ),
    actors=["member"],
)

BENCH_MATRIX = Flow(
    "ik_bench.matrix",
    title="Benchmark matrix",
    description=(
        "A run freezes samples x runnable configurations as pending cells that "
        "the worker fills through the engine; configurations the engine cannot "
        "run are skipped with the reason. The matrix shows the latest cell of "
        "every pair (or one run), per-column summaries, and exports JSON/CSV."
    ),
    actors=["member", "bench worker"],
)
