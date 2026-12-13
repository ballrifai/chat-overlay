# Windows benchmark

## 13 December 2026 · TikTok LIVE after the overlay fixes

The Windows x64 build with the replay, settings, preview, exit and rendering fixes ran for 70 seconds on `@aerostreet`. TikTok was the only source and the 50 MiB working-set limit was enabled. Chat appeared by second 5. Changing label and text pixel counts confirmed activity during the run.

**All 60 one-second samples from seconds 11–70 met the 40–50 MiB target** for total resident memory. CPU averaged **0.553% of one logical core** over seconds 5–70.

| Metric (MiB) | Minimum | Median | Highest sample |
| --- | ---: | ---: | ---: |
| Total working set | 49.80 | 49.87 | 49.98 |
| Private working set | 24.75 | 24.82 | 24.95 |
| Private committed memory | 28.12 | 28.32 | 28.37 |

The first sample during startup was 34.09 MiB. No one-second sample exceeded 50 MiB. Shorter spikes between samples, multi-hour sessions and simultaneous YouTube chat were not measured. The overlay ran off-screen at 380 × 420 with 12 messages, a 20-second fade, font size 11 and no outline.

## v1.0.1 language update · TikTok LIVE

The updated Windows x64 package ran for 60 seconds with English selected on the public channel `@aerostreet`. The total working set had a median of **49.91 MiB** and a highest one-second sample of **49.98 MiB** with the 50 MiB limit enabled. Median private working set was 24.58 MiB and median private committed memory was 27.78 MiB. CPU averaged 0.341% of one logical core after five seconds of warm-up.

This run included startup. Chat appeared by second five and changed during the test. The sampling window differs from the earlier run below, so the numbers do not establish a speedup.

## Original v1.0.1 · TikTok LIVE

On 12 December 2026, the Windows x64 release (commit `1d9735e`) ran twice against `@aerostreet`. **All 60 one-second samples in the second run's active chat window fell within the 40–50 MiB target** for total working set. Mean CPU usage during that minute was **0.521% of one logical core**.

| Metric (MiB) | Minimum | Median | Highest sample |
| --- | ---: | ---: | ---: |
| Total working set | 49.844 | 49.902 | 49.996 |
| Private working set | 25.801 | 26.004 | 26.145 |
| Private committed memory | 27.902 | 28.148 | 28.441 |

Windows confirmed that the TikTok-only **50 MiB working-set limit** was active. Its process-lifetime peak counter recorded **50.004 MiB** in both runs, 4 KiB above the nominal limit. This counter includes startup and can capture peaks between samples. The limit applies to resident pages and may cause Windows to reload pages later. Private committed memory measures a separate allocation.

### Test conditions

- The executable and bundled runtime matched the v1.0.1 release ZIP. Both runs used a 380 × 420 off-screen window with up to 12 messages and a 20-second fade.
- **Run 1 (120 seconds)** needed a reconnect. Chat first appeared at second 70. The 51 samples from then through second 120 had a median working set of 49.914 MiB.
- **Run 2 (65 seconds)** showed chat at second 5. The table covers seconds 6–65. Changing label and text pixel counts indicated activity without saving messages or screenshots.

These short runs do not establish performance over several hours or with YouTube enabled. For context, v1.0.0 measured 49.92 MiB median total working set and 0.682% CPU on one core. Its sampling window included startup, so small differences should not be interpreted as a speedup.

## Reproduce

Build the executable as described in the [README](../README.md). Close any other overlay first because the hotkeys are global. Run from the repository root.

```powershell
.\.venv\Scripts\python tools\benchmark.py test 10
.\.venv\Scripts\python tools\benchmark.py aerostreet 70
```

Replace `aerostreet` with a public username currently live. The tool copies the build into a temporary directory and uses isolated settings. Check for changing pink and white pixel counts and the absence of a persistent yellow error before treating a run as live. A blank or disconnected overlay can consume less memory. The pixel check is a heuristic.

The standard command summarizes the entire run, including connection time. For the 13 December table, we recorded each call to `memory(p)` and summarized the last 60 of 70 readings. For the original v1.0.1 table, an additional sampler started the 60-second measurement after chat appeared and read the Windows peak counter separately. The standard command alone does not report that peak.
