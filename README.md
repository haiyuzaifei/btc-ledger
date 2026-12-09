# BTC Ledger bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/haiyuzaifei/btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/haiyuzaifei/btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for [BTC Ledger: Trade 3 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
on [make.fun](https://make.fun): a trading program that reads 15-minute
candles of ETH, SOL and RAY quoted in BTC on stdin and answers one decision
per line (`hold` / `buy` / `sell`, 20–100% of holdings), starting from 1 BTC
of paper money. Scored on final BTC × (1 − worst drawdown).

## Run it

```sh
python3 main.py < candles.jsonl
```

Python 3.13 standard library only, no dependencies, no network, no
randomness. Reads JSON candle lines until EOF, writes one JSON decision per
line, then exits.

## Strategy

Slow trend-following with a tight drawdown guard — see
[STRATEGY.md](STRATEGY.md). In short: buy 20% of holdings when the 12-candle
EMA is clearly above the 48-candle EMA and 3h momentum is positive; exit on
trend turn, momentum turn, or a 3% trailing stop; sell everything if equity
falls 1% below its peak; take one small probe trade halfway through if
nothing has filled yet, so the entry clears the one-trade bar.

## Local results (practice window, kit's frozen data)

| Window | Score | Final BTC | Worst drawdown | Trades |
| --- | --- | --- | --- | --- |
| Practice (2026-12-01 → 12-04) | 0.978854 | 0.990506 | 1.18% | 12 |
| Practice, time-reversed | 0.979900 | 0.989945 | 1.01% | 6 |

The kit's one-candle momentum baseline scores 0.62 on the same window with
a 21% drawdown. Verified deterministic: two runs over the practice feed
produce byte-identical decisions.

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?ref=pp96jxkt&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
