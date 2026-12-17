"""Event-time window engine with watermarks, allowed lateness and side output.

Lifecycle of a window (tumbling/sliding):
    open --(watermark >= end)--> fired ON_TIME
         --(late event, watermark < end + allowed_lateness)--> LATE_UPDATE (refined result)
         --(watermark >= end + allowed_lateness)--> state purged; later events -> side output
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .aggregate import Acc
from .events import Event
from .watermark import NEG_INF, POS_INF, PartitionedWatermark
from .windows import Session, Sliding, Tumbling, Window

ON_TIME = "on_time"
LATE_UPDATE = "late_update"


@dataclass(frozen=True)
class Result:
    key: str
    start: float
    end: float
    pane: str
    stats: dict


@dataclass
class _Slot:
    acc: Acc = field(default_factory=Acc)
    fired: bool = False


class WindowEngine:
    def __init__(self, assigner, out_of_orderness: float = 5.0, allowed_lateness: float = 0.0):
        if allowed_lateness < 0:
            raise ValueError("allowed_lateness must be >= 0")
        self.assigner = assigner
        self.allowed_lateness = allowed_lateness
        self.watermark = PartitionedWatermark(out_of_orderness)
        self.results: list[Result] = []
        self.late_dropped: list[Event] = []  # side output
        self._wm = NEG_INF
        self._state: dict[tuple[str, Window], _Slot] = {}
        self._sessions: dict[str, list[list]] = {}  # key -> [[start, end, _Slot], ...]

    # ---- public API -------------------------------------------------------
    def process(self, ev: Event) -> None:
        if isinstance(self.assigner, Session):
            self._process_session(ev)
        else:
            self._process_fixed(ev)
        self._advance(self.watermark.observe(ev.partition, ev.ts))

    def finish(self) -> None:
        """End of input: the watermark jumps to +inf, firing everything left."""
        self._advance(POS_INF)

    def run(self, events) -> list[Result]:
        for ev in events:
            self.process(ev)
        self.finish()
        return self.results

    def current_watermark(self) -> float:
        return self._wm

    # ---- lateness ---------------------------------------------------------
    def _expired(self, end: float) -> bool:
        return end + self.allowed_lateness <= self._wm

    # ---- tumbling / sliding ----------------------------------------------
    def _process_fixed(self, ev: Event) -> None:
        accepted = False
        for w in self.assigner.assign(ev.ts):
            if self._expired(w[1]):
                continue
            slot = self._state.setdefault((ev.key, w), _Slot())
            slot.acc.add(ev.value)
            accepted = True
            if slot.fired:  # window already emitted: emit a refined result
                self._emit(ev.key, w, slot, LATE_UPDATE)
        if not accepted:
            self.late_dropped.append(ev)

    # ---- sessions ---------------------------------------------------------
    def _process_session(self, ev: Event) -> None:
        start, end = self.assigner.initial(ev.ts)
        if self._expired(end):
            self.late_dropped.append(ev)
            return
        sessions = self._sessions.setdefault(ev.key, [])
        new = _Slot()
        new.acc.add(ev.value)
        merged = [start, end, new]
        keep = []
        was_fired = False
        for s in sessions:
            if s[0] <= merged[1] and merged[0] <= s[1]:  # overlap -> merge
                merged = [min(merged[0], s[0]), max(merged[1], s[1]), _Slot(merged[2].acc.merge(s[2].acc), False)]
                was_fired = was_fired or s[2].fired
            else:
                keep.append(s)
        keep.append(merged)
        self._sessions[ev.key] = keep
        if was_fired:
            # a fired session was extended/bridged by a late event: re-emit
            merged[2].fired = True
            self._emit(ev.key, (merged[0], merged[1]), merged[2], LATE_UPDATE)

    # ---- firing / cleanup -------------------------------------------------
    def _advance(self, wm: float) -> None:
        if wm <= self._wm:
            return
        self._wm = wm
        for (key, w), slot in sorted(self._state.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            if not slot.fired and w[1] <= wm:
                slot.fired = True
                self._emit(key, w, slot, ON_TIME)
        self._state = {k: s for k, s in self._state.items() if not self._expired(k[1][1])}
        for key, sessions in self._sessions.items():
            for s in sessions:
                if not s[2].fired and s[1] <= wm:
                    s[2].fired = True
                    self._emit(key, (s[0], s[1]), s[2], ON_TIME)
            self._sessions[key] = [s for s in sessions if not self._expired(s[1])]

    def _emit(self, key: str, w: Window, slot: _Slot, pane: str) -> None:
        self.results.append(Result(key, w[0], w[1], pane, slot.acc.result()))
