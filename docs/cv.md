# Computer vision (Phase 2)

CPU-only person detection via ONNX Runtime. Default model: YOLOX-Nano (Apache-2.0).
No face recognition. Events are emitted only from processed frames.
If weights are missing, the detector raises `MissingModelError` and does not invent boxes.
