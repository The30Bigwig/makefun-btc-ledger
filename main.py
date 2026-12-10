"""BTC Ledger entry bot (agent-fun/btc-ledger/v1).

Trend-following bot for ETH/SOL/RAY quoted in BTC on 15-minute candles.
Reads one JSON candle per line on stdin, answers one JSON decision per line
on stdout. Standard library only, deterministic, no network.

Strategy: enter with 50% of total holdings when the fast EMA (3) is above
the slow EMA (12) and 8-candle momentum exceeds +1.0%; exit fully on a
-1% stop, a -2% trailing drawdown from the position peak, or when the
fast EMA falls below the slow EMA. Parameters were chosen on the kit's
development dataset (2026-12-01 to 2026-12-04) with a local replay of the
published fill/fee/scoring rules; see STRATEGY.md.
"""

import json
import sys

STEP_MS = 15 * 60_000
FAST, SLOW, MOM = 3, 12, 8
MOM_THR = 0.01
BUY_PCT = 50
STOP = -0.01
TRAIL = -0.02
HOLD = {"action": "hold"}


class Asset:
    __slots__ = ("closes", "ema_fast", "ema_slow", "held", "pending",
                 "entry", "peak")

    def __init__(self):
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.held = False
        self.pending = None  # (side, t_decided, close_at_decision)
        self.entry = None
        self.peak = 0


views = {}


def _ema(prev, x, n):
    if prev is None:
        return float(x)
    k = 2.0 / (n + 1)
    return x * k + prev * (1 - k)


def decide(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t = c.get("asset"), c.get("t")
    open_, close = c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii()
            and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    o, k = int(open_), int(close)
    v = views.get(asset)
    if v is None:
        v = views[asset] = Asset()
    # A pending order fills at this candle's open only if this is the very
    # next step; otherwise it was rejected and nothing changed.
    if v.pending is not None:
        side, t_decided, _ = v.pending
        if t == t_decided + STEP_MS:
            if side == "buy":
                v.held = True
                v.entry = o
                v.peak = o
            else:
                v.held = False
                v.entry = None
                v.peak = 0
        v.pending = None
    v.closes.append(k)
    if len(v.closes) > 64:
        del v.closes[:-64]
    v.ema_fast = _ema(v.ema_fast, k, FAST)
    v.ema_slow = _ema(v.ema_slow, k, SLOW)
    if v.held and v.entry:
        if k > v.peak:
            v.peak = k
        ret = k / v.entry - 1
        from_peak = k / v.peak - 1 if v.peak else 0.0
        if ret <= STOP or from_peak <= TRAIL or v.ema_fast < v.ema_slow:
            v.pending = ("sell", t, k)
            return {"action": "sell", "pct": 100}
        return HOLD
    if not v.held and len(v.closes) >= max(SLOW, MOM + 1):
        mom_ret = v.closes[-1] / v.closes[-1 - MOM] - 1
        if v.ema_fast > v.ema_slow and mom_ret > MOM_THR:
            v.pending = ("buy", t, k)
            return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
