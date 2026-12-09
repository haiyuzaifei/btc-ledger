# STRATEGY.md — BTC Ledger bot

## The game

Trade ETH, SOL and RAY quoted in BTC on 15-minute candles. Start with 1 BTC
of paper money. Every trade costs 0.3% and must be 20–100% of total
holdings. Orders fill at the next candle's open. Score =
final BTC × (1 − worst drawdown). An entry needs at least one filled trade.

## The idea

The score punishes drawdowns as hard as it rewards gains, so this bot
optimises for shallow drawdowns first and upside second. It is a slow
trend-follower that trades rarely, risks little per trade, and cuts
everything fast when equity slips.

## Rules

1. **Enter only on a confirmed trend.** For each asset, track a fast EMA
   (12 candles = 3h) and a slow EMA (48 candles = 12h) of closes, plus the
   12-candle return. Buy when the fast EMA is at least 0.30% above the slow
   EMA *and* the 12-candle return is above +1%.
2. **Small size.** Each buy risks 20% of total holdings — the minimum the
   rules allow. At most ~60% is ever deployed across the three assets, so a
   losing leg cannot sink the ledger.
3. **Exit on trend turn, momentum turn, or trailing stop.** Sell 100% of an
   asset when the fast EMA falls 0.30% below the slow EMA, when its
   12-candle return falls below −1%, or when it drops 3% from its highest
   close since entry.
4. **Global drawdown guard.** The bot replicates its own ledger (BTC
   balance + positions at latest closes, fills at next opens) and tracks
   estimated equity against its peak. If equity falls 1% below its peak, it
   sells every position and pauses new buys for 12 steps (3h).
5. **Cooldown.** After selling an asset, wait 8 steps before buying it
   again, so a whipsaw does not churn the 0.3% fee.
6. **Probe.** If no trade has filled by the halfway point (step 144), buy
   20% of the least-weak asset. This guarantees the entry clears the
   "at least one filled trade" bar even in a window with no uptrend at all,
   where a never-trading bot would rank below every trader and take no
   prize.
7. **No rejected orders.** A buy is only sent when its spend fits the BTC
   balance less the buys still waiting to fill, mirroring the replay's
   rejection rule, so the bot's own ledger tracking never drifts from the
   real one.

## What it does not do

- No leverage, no shorting (the rules offer neither), no all-in bets.
- No over-trading: on the practice window it makes 12 trades in 288 steps.
- No randomness, no clock, no network, no fitted parameters beyond the
  round numbers above. Every decision is a pure function of the candles
  seen so far, so the two grading runs agree line for line.

## Practice-window result (local replay of the kit's frozen practice data)

- Score 0.978854 BTC, final 0.990506 BTC, worst drawdown 1.18%, 12 trades.
- The same bot on the time-reversed practice window: score 0.979900 BTC,
  final 0.989945 BTC, worst drawdown 1.01%, 6 trades.
- On block-shuffled copies of the practice window the score stays between
  0.97 and 0.99 with drawdowns under 1.5%; a monotonic-up synthetic window
  scores 1.30, a monotonic-down one 0.99 (the probe trade keeps it
  prize-eligible). The one-candle momentum baseline, for comparison, scores
  0.62 on the practice window with a 21% drawdown — the guard and the slow
  trend filter are what keep this bot alive.
