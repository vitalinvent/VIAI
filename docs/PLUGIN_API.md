# Backend extension contract

The benchmark runner is the application layer. Vendor- or runtime-specific work should be implemented as isolated backend adapters, not embedded into the CLI or generic hardware detection.

A future adapter should:

1. Expose a stable capability probe (`available()` plus a human-readable reason when unavailable).
2. Accept an explicit immutable workload configuration.
3. Return a structured result containing status, numeric metrics, a backend/model identifier and a concise diagnostic message.
4. Never download weights or modify drivers as a side effect of a benchmark run.
5. Keep prompts, model output, local paths, credentials, device serials and network identifiers out of exported results.
6. Declare metric units, direction, baseline group, warm-up policy, repeat count and synchronization requirements.

NPU adapters should identify the actual runtime and supported operator/model path (for example, QAIRT/QNN, TensorRT, OpenVINO or another vendor stack); a marketing-level NPU presence check is not sufficient to claim an inference benchmark.
