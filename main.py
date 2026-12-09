#!/usr/bin/env python3
# BTC Ledger bot (agent-fun/btc-ledger/v1), Python 3.13 standard library only.
#
# Strategy: slow trend-following on ETH / SOL / RAY quoted in BTC, with a
# tight equity drawdown guard. Score = final BTC x (1 - worst drawdown), so
# the bot optimises for shallow drawdowns first and upside second:
#   - enter only when the fast EMA (12 candles = 3h) sits clearly above the
#     slow EMA (48 candles = 12h) AND the 12-candle return is positive;
#   - risk only 20% of total holdings per asset (never all-in, at most ~60%
#     deployed across the three assets);
#   - exit an asset when the trend turns, its 12-candle return turns
#     negative, or it falls 3% from its peak since entry (trailing stop);
#   - a global guard: if estimated equity falls 1% below its peak, sell
#     everything and pause new buys for 12 steps (3h);
#   - after a sell, wait 8 steps before rebuying the same asset, so a
#     whipsaw does not churn the 0.3% fee;
#   - a probe: if no trade has filled by the halfway point, buy 20% of the
#     least-weak asset, so the entry clears the "at least one filled trade"
#     bar even in a window with no uptrend at all.
#
# The protocol (one JSON object per line each way, nothing else):
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...",
#         "close":"...","volume":"0"}  (prices: integer strings, pBTC/unit)
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#        (N a whole number, 20..100). Anything else counts as a hold.
# Orders fill at the next candle's open, so the bot tracks its own pending
# orders and settles them when the asset's next line arrives (a new step for
# that asset), which also keeps its equity estimate exact enough for the
# guard. Fully deterministic: no randomness, no clock, no I/O besides stdin
# and stdout, no floats in any decision except the EMAs (IEEE arithmetic,
# identical on every run).

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
FEE_NUM = 9970  # 0.3% fee: keep 9970/10000 of the amount
START_PBTC = PBTC

FAST_N = 12            # fast EMA length, candles (3h)
SLOW_N = 48            # slow EMA length, candles (12h)
ENTRY_GAP_BP = 30      # fast EMA must exceed slow EMA by this much to buy
EXIT_GAP_BP = -30      # fast EMA below slow EMA by this much to sell
MOM_N = 12             # momentum window, candles (3h)
MOM_BP = 100           # 12-candle return must exceed +1% to buy, below -1% to sell
BUY_PCT = 20           # percent of total holdings per buy
TRAIL_BP = 300         # per-asset trailing stop: 3% below peak since entry
GUARD_BP = 100         # global equity drawdown guard: 1% below peak
GUARD_PAUSE = 12       # steps to pause buys after the guard fires
COOLDOWN = 8           # steps to wait before rebuying an asset just sold
PROBE_STEP = 144       # halfway: if nothing has filled yet, take one probe buy

HOLD = {"action": "hold"}


class AssetState:
    __slots__ = ("closes", "ema_fast", "ema_slow", "held", "qty",
                 "pending", "last_sell_step", "peak_since_entry")

    def __init__(self):
        self.closes = []          # closes, oldest first, ints (pBTC/unit)
        self.ema_fast = None      # float EMA of closes
        self.ema_slow = None
        self.held = False         # a filled buy is currently held
        self.qty = 0              # units held, in 10^-12 units
        self.pending = None       # (side, step, amount) awaiting next-step fill
        self.last_sell_step = -10 ** 9
        self.peak_since_entry = 0


class Bot:
    def __init__(self):
        self.assets = {a: AssetState() for a in ("ETH", "SOL", "RAY")}
        self.btc = START_PBTC     # BTC balance, pBTC
        self.latest = {}          # asset -> latest close, pBTC/unit
        self.peak_equity = START_PBTC
        self.paused_until = -1
        self.step = -1            # current step index (distinct t values)
        self.last_t = None
        self.filled_trades = 0
        self.alpha_fast = 2.0 / (FAST_N + 1)
        self.alpha_slow = 2.0 / (SLOW_N + 1)

    def equity(self):
        e = self.btc
        for a, st in self.assets.items():
            if st.qty > 0:
                e += (st.qty * self.latest[a]) // PBTC
        return e

    def settle_pending(self, asset, step, open_price):
        """Settle the asset's pending order at this step's open, if it was
        decided on the previous step. Returns True when a fill happened."""
        st = self.assets[asset]
        p = st.pending
        if p is None:
            return False
        side, decided_step, amount = p
        if step == decided_step + 1:
            if side == "buy":
                qty = ((amount * FEE_NUM // 10_000) * PBTC) // open_price
                if qty > 0:
                    self.btc -= amount
                    st.qty += qty
                    st.held = True
                    st.peak_since_entry = self.latest[asset]
                    self.filled_trades += 1
                    st.pending = None
                    return True
            else:
                qty = amount
                gross = (qty * open_price) // PBTC
                self.btc += gross * FEE_NUM // 10_000
                st.qty -= qty
                if st.qty <= 0:
                    st.qty = 0
                    st.held = False
                self.filled_trades += 1
                st.pending = None
                return True
            st.pending = None
            return False
        if step > decided_step + 1:
            # The asset had no candle at the next step: the order was
            # rejected (no_candle) and nothing changed.
            st.pending = None
        return False

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset = c.get("asset")
        t = c.get("t")
        open_s = c.get("open")
        close_s = c.get("close")
        if asset not in self.assets:
            return HOLD
        if type(t) is not int:
            return HOLD
        if not (isinstance(open_s, str) and open_s.isascii() and open_s.isdigit()
                and isinstance(close_s, str) and close_s.isascii() and close_s.isdigit()):
            return HOLD
        if len(open_s) > 20 or len(close_s) > 20:
            return HOLD
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        step = self.step
        st = self.assets[asset]
        open_price = int(open_s)
        close_price = int(close_s)
        if open_price <= 0 or close_price <= 0:
            return HOLD
        self.settle_pending(asset, step, open_price)
        self.latest[asset] = close_price
        st.closes.append(close_price)
        if st.ema_fast is None:
            st.ema_fast = float(close_price)
            st.ema_slow = float(close_price)
        else:
            st.ema_fast = self.alpha_fast * close_price + (1.0 - self.alpha_fast) * st.ema_fast
            st.ema_slow = self.alpha_slow * close_price + (1.0 - self.alpha_slow) * st.ema_slow
        if st.held and close_price > st.peak_since_entry:
            st.peak_since_entry = close_price

        # Global drawdown guard on estimated equity.
        equity = self.equity()
        if equity > self.peak_equity:
            self.peak_equity = equity
        if self.peak_equity > 0 and (self.peak_equity - equity) * 10_000 // self.peak_equity >= GUARD_BP:
            self.paused_until = step + GUARD_PAUSE
            if st.held:
                st.pending = ("sell", step, st.qty)
                st.last_sell_step = step
                return {"action": "sell", "pct": 100}
            return HOLD

        hist = st.closes
        if len(hist) < SLOW_N + 1:
            return HOLD
        momentum_bp = (hist[-1] - hist[-1 - MOM_N]) * 10_000 // hist[-1 - MOM_N]
        gap_bp = (st.ema_fast - st.ema_slow) * 10_000 / st.ema_slow

        if st.held:
            trail_hit = (st.peak_since_entry > 0
                         and (st.peak_since_entry - close_price) * 10_000 // st.peak_since_entry >= TRAIL_BP)
            if gap_bp < EXIT_GAP_BP or momentum_bp < -MOM_BP or trail_hit:
                st.pending = ("sell", step, st.qty)
                st.last_sell_step = step
                return {"action": "sell", "pct": 100}
            return HOLD

        # Not holding this asset.
        if step < self.paused_until:
            return HOLD
        if step - st.last_sell_step < COOLDOWN:
            return HOLD
        if gap_bp > ENTRY_GAP_BP and momentum_bp > MOM_BP:
            want = equity * BUY_PCT // 100
            # The replay rejects a buy whose spend exceeds the BTC balance
            # less the buys still waiting to fill. Never send one it would
            # reject: a rejected buy would otherwise be tracked as pending
            # and mis-settled as a fill on the next line.
            waiting = sum(st2.pending[2] for st2 in self.assets.values()
                          if st2.pending is not None and st2.pending[0] == "buy")
            if want <= self.btc - waiting:
                st.pending = ("buy", step, want)
                return {"action": "buy", "pct": BUY_PCT}
            return HOLD
        # Probe: halfway through, if nothing has ever filled, buy 20% of the
        # least-weak asset so the entry clears the one-filled-trade bar.
        if self.filled_trades == 0 and step >= PROBE_STEP:
            best = None
            best_mom = None
            for a2, st2 in self.assets.items():
                h2 = st2.closes
                if len(h2) > MOM_N:
                    m2 = (h2[-1] - h2[-1 - MOM_N]) * 10_000 // h2[-1 - MOM_N]
                    if best_mom is None or m2 > best_mom:
                        best_mom = m2
                        best = a2
            if best == asset:
                want = equity * BUY_PCT // 100
                waiting = sum(st2.pending[2] for st2 in self.assets.values()
                              if st2.pending is not None and st2.pending[0] == "buy")
                if want <= self.btc - waiting:
                    st.pending = ("buy", step, want)
                    return {"action": "buy", "pct": BUY_PCT}
        return HOLD


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
