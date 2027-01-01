# VIAISCORE methodology (v2)

VIAISCORE is a versioned composite benchmark score expressed in **VIAI parrots**. It is not a physical unit and is not the sum of all per-test values. It combines independent, normalized workload measurements while showing coverage so that a partial suite is not mistaken for a complete one.

## Per-test normalization

For a scoreable test with measured value `x`, fixed baseline `b` and weight `w`:

- Higher-is-better: `r = x / b`.
- Lower-is-better: `r = b / x`.
- Clamp `r` to `[0.1, 10]` to limit outlier impact.
- Individual per-test contribution: `100 * r` VIAI parrots.

A value of 100 VIAI parrots means the measurement equals its engineering reference baseline. A score of 200 means twice the baseline for a higher-is-better metric (or half the baseline for a lower-is-better metric).

## Overall index

The combined score is the weighted geometric mean of valid ratios:

`VIAISCORE = 100 * exp(sum(w * ln(r)) / sum(w))`

Only `PASS` results with valid positive measurements are eligible. `FAIL`, `SKIP` and not-run tests contribute neither a zero nor a fabricated value. Coverage is the share of the total scoreable weight represented by eligible measurements. The overall result and coverage are both shown.

## Comparability controls

- The current normalizer is `viaiscore-v2`; older `parrot-v1` runs are retained in the database but excluded from v2 aggregation and charts.
- The current scoreable LLM lane uses exactly `qwen3:4b` for AI CPU and AI GPU inference. Smaller auto-selected models remain in the detailed table but are not mixed into the 4B comparison.
- Embedding and semantic RAG scores use exactly `qwen3-embedding:0.6b`. The end-to-end RAG lane additionally requires `qwen3:4b`.
- An AI GPU inference result must report non-zero VRAM residency. CPU-only execution or silent CPU fallback cannot earn AI GPU points.
- ONNX accelerator rows are not scored in the generic VIAISCORE. The selected provider is reported; CPUExecutionProvider is never treated as an accelerator. NPU execution requires QNN or a configured OpenVINO NPU target, with CPU fallback disabled in the QNN test.
- Large models, context sweeps, LoRA/QLoRA, stress and telemetry remain separate specialist results unless a future normalizer defines comparable, validated baselines.
- Results are aggregated using the latest known result per test for the current local hardware profile UUID. When the detected hardware signature changes, a new UUID is created so old-device values cannot leak into the new device's index.

## Reference values

Baselines and weights are in `vitalbench/registry.py`; the normalization and index formula are in `vitalbench/scoring.py`. They are initial engineering reference values, not yet calibrated from a broad public hardware population. Benchmark comparisons should use matching benchmark version, normalizer version, test implementation, model version, quantization, runtime, context and measurement policy. Any change to a scoreable definition or baseline requires a normalizer version change.


## Server-side aggregation

The upload schema preserves `normalizer_version`, per-test score metadata, score groups and generic metric key/value rows. Do not compare VIAISCORE values from different normalizer versions or canonical model lanes. The PHP receiver initially marks submissions `STRUCTURE_VALIDATED`, `moderation_state='PENDING'`, and `is_public=0`; this validates the envelope/schema, not the truth of local performance claims. The public MySQL views expose only rows explicitly approved by an administrator.
