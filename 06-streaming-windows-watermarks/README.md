# 06 - Streaming windows, watermarks and late data

**Level: Advanced**

## Goal
Understand how a stream processor computes correct aggregates when events arrive **out of order**. This project implements, from scratch and in pure Python, the core of Flink / Beam / Spark Structured Streaming semantics: event-time windows (tumbling, sliding, session), watermarks, allowed lateness, refined (late-update) results, and a late-data side output. A batch "oracle" provides ground truth, so you can measure how much accuracy each configuration buys or loses.

## Architecture

```mermaid
flowchart LR
    G[Event generator<br/>seeded, out of order] -->|arrival order| E
    subgraph E[WindowEngine]
      W[PartitionedWatermark<br/>min over partitions] --> F{window end <= wm?}
      A[Window assigner<br/>tumbling / sliding / session] --> S[(keyed window state<br/>mergeable Acc)]
      F -->|yes| P1[ON_TIME pane]
      S --> F
      S -->|late event, within lateness| P2[LATE_UPDATE pane]
    end
    E -->|too late| D[side output: late_dropped]
    E --> R[results]
    G --> O[Batch oracle<br/>event-time truth]
    R --> C[compare: exact ratio]
    O --> C
```

## Tech stack
Python 3.10+, standard library only, pytest.

## How to run
```bash
cd 06-streaming-windows-watermarks
make install   # pip install -r requirements.txt (pytest only)
make test      # 24 tests
make demo      # compares 3 window types x 3 lateness configurations
```
Sample demo output (2000 events):
```
tumbling(10s)   bound=0 lateness=0   dropped=114 exact=70.6%
tumbling(10s)   bound=5 lateness=0   dropped=54  exact=83.2%
tumbling(10s)   bound=5 lateness=120 dropped=0   exact=100.0%   (54 late updates)
```

## How it works
| File | Role |
|------|------|
| `src/streamwin/events.py` | `Event(key, ts, value, partition)` and a seeded generator: each event gets a network delay; a few get an extra 60 s (stragglers). Output is sorted by **arrival** time. |
| `src/streamwin/windows.py` | Assigners returning half-open `[start, end)` windows. Sliding assigns an event to `size/slide` windows. Session is merging and handled by the engine. |
| `src/streamwin/watermark.py` | `BoundedOutOfOrderness`: `wm = max_ts - bound`. `PartitionedWatermark`: global wm = min across active partitions, with idle-partition support. |
| `src/streamwin/aggregate.py` | `Acc` (count/sum/min/max/mean) with `merge`, required to merge sessions. |
| `src/streamwin/engine.py` | The state machine: accumulate, fire on watermark, refine on late data within `allowed_lateness`, purge state, route too-late events to a side output. Watermark never regresses. |
| `src/streamwin/oracle.py` | Batch ground truth by event time, `final_view` (latest pane per window, like an upsert sink) and `compare`. |
| `src/streamwin/cli.py` | Runs the comparison matrix. |

Window lifecycle: `open -> (wm >= end) ON_TIME -> (late event, wm < end + lateness) LATE_UPDATE -> (wm >= end + lateness) purged`. Events for purged windows go to `late_dropped`.

## Key concepts to study
- Event time vs processing time; why arrival order is not truth.
- Watermark as a heuristic completeness promise, and its latency/accuracy trade-off.
- Allowed lateness: more accuracy, more state and more downstream updates.
- Panes / triggers: early, on-time, late firings; accumulating vs discarding mode (this engine is accumulating).
- Merging windows (sessions) and why accumulators must be mergeable (associative + commutative).
- Multi-partition watermarks and idle sources.
- Side outputs for late data and reconciling with a batch layer (lambda/kappa).

## Possible improvements
- Processing-time and count triggers; early (speculative) firings.
- Discarding mode and retractions (emit `-old, +new`) for non-upsert sinks.
- Idle detection based on processing time instead of a manual `mark_idle`.
- Checkpointing state to disk and exactly-once replay.
- Per-key watermarks, or a punctuated watermark generator.
- Compare against a real engine (Flink, Spark Structured Streaming) on the same data.

## Interview questions
1. **What is a watermark?** An estimate that event time has progressed to T, i.e. no events with ts <= T are expected. It drives window firing; it is a heuristic and can be wrong.
2. **Why use event time rather than processing time?** Processing time depends on network delays and replays, so results are non-deterministic. Event time gives reproducible results when you reprocess history.
3. **Trade-off of a larger out-of-orderness bound?** Fewer late events and higher accuracy, but windows fire later (higher latency) and more state is held.
4. **Allowed lateness vs watermark delay?** Delay postpones the first result; allowed lateness keeps state after the first result and emits corrected updates, so consumers must be idempotent/upsert-capable.
5. **Why is the global watermark the minimum over partitions?** Any partition might still deliver older events; using the max would declare windows complete too early. A stalled partition freezes the minimum, hence idle-source handling.
