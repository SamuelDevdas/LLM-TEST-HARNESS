# Local MSRF LoRA checkpoints

Adapter weights are local artifacts and are excluded from Git. The small configs and manifest are retained for reference.

**Shared base:** `/Users/samue/.omlx/models/unsloth/Qwen3.5-4B`

Each adapter directory contains `adapters.safetensors`, `adapter_config.json`, and the model `config.json`; base weights/tokenizer are shared and not duplicated. Verify hashes in `manifest.json`. Original scratch copies remain under `/tmp/pi/msrf-build/`.

## Inference

From the repository root, the MSRF batch runner accepts an adapter directory as its second positional argument:

```bash
export HF_HOME=/tmp/pi/hf-cache HF_HUB_CACHE=/tmp/pi/hf-cache/hub
export MSRF_EVAL_SET=/path/to/eval-set.json
export MSRF_TMPL=/path/to/prompt.txt
python msrf/eval/eval_batch.py sft-v41 msrf/checkpoints/sft-v41
```

These checkpoints showed parity/no gain on prior MSRF screens; they are candidates for exploratory transfer benchmarking, not proven improvements.
