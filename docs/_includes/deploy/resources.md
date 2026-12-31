以这组 `slurmd -C` 输出为例。

```text
CPUs=32 Boards=1 SocketsPerBoard=1 CoresPerSocket=16 ThreadsPerCore=2 RealMemory=128000
```

前五项按输出填写。`slurm_real_memory` 填实际内存减去系统预留量，示例中为 `128000 − 2000 = 126000` MB。示例有一张显卡，拆成两份共享额度（shard），每份按半张卡计费。

```yaml
slurm_cpus: 32
slurm_boards: 1
slurm_sockets_per_board: 1
slurm_cores_per_socket: 16
slurm_threads_per_core: 2
slurm_real_memory: 126000
slurm_gpu_count: 1
slurm_gpu_shards_per_gpu: 2
slurm_select_type_parameters: CR_Core
slurm_oversubscribe: "NO"
slurm_tres_billing_weights: "CPU=0.1,GRES/gpu=1,GRES/shard=0.5"
ood_display_name: "Example GPU × 1 — Node 01 — Controlled"
```
