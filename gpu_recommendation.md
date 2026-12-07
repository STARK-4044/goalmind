# GPU recommendation

The audited workstation has no CUDA GPU and 7.38 GiB RAM. Do not attempt local QLoRA training or a 3B baseline inference run on it.

For a 3B model with 4-bit QLoRA and 2,048-token sequences, target a Linux NVIDIA GPU with at least 16 GiB VRAM; 24 GiB is the practical recommendation for headroom during training/evaluation. Actual memory needs depend on batch size, optimizer, and implementation, so use a small GPU preflight and tune batch size/gradient accumulation from measured peak memory. A GPU under 16 GiB may work with reduced micro-batches or optimized kernels but is not assumed here.

Budget: ₹0 spent. No rental/provider selected or launched. Cloud execution remains blocked pending explicit user authorization and a budget decision. Checkpoint/model storage also needs several times the model weight size available on the training volume.
