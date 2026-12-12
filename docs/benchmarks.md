# Windows benchmark

On 12 December 2026, a Windows x64 build packaged with Python 3.12.10 ran for 60 seconds on one public TikTok LIVE channel. The test sampled the process once per second, using a 380 × 420 window, 12 visible messages at most and a 20-second fade. The label and text colors appeared in the off-screen window during the run. No comments or screenshots are stored by the benchmark.

| Metric | Median | Highest sample |
| --- | ---: | ---: |
| Total working set | 49.92 MiB | 49.96 MiB |
| Private working set | 26.01 MiB | 26.12 MiB |
| Private committed memory | 28.27 MiB | 28.42 MiB |

Mean CPU usage was 0.682% of one logical core after five seconds of warm-up. These results describe one short run. They do not establish long-session performance or combined TikTok and YouTube usage.

The TikTok-only mode asks Windows to limit resident pages to 50 MiB. This can cause pages to be reloaded. Private committed memory is a separate measure. A 10-second simulated run without live providers had a median working set of 33.39 MiB. The two modes have different workloads.

## Reproduce

Build the executable as described in the [README](../README.md). Close any other overlay first because the hotkeys are global. Run from the repository root.

```powershell
.\.venv\Scripts\python tools\benchmark.py test 10
.\.venv\Scripts\python tools\benchmark.py aerostreet 60
```

Replace `aerostreet` with a public username currently live. The tool copies the build into a temporary directory and uses isolated settings. Check for changing pink and white pixel counts and the absence of a persistent yellow error before treating a run as live. A blank or disconnected overlay can consume less memory. The pixel check is a heuristic.
