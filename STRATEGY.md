# Strategy — BTC Ledger trend follower

Trades ETH, SOL and RAY against BTC on 15-minute candles
(agent-fun/btc-ledger/v1), starting from 1 BTC of paper money.

## Rules

- Track per-asset close history, EMA(3), EMA(12) and 8-candle momentum.
- **Enter** (not holding the asset): EMA(3) > EMA(12) and 8-candle
  momentum > +1.0% → buy 50% of total holdings.
- **Exit** (holding): sell 100% when any of these triggers:
  - return from entry ≤ −1% (stop loss),
  - drawdown from the position's peak close ≤ −2% (trailing stop),
  - EMA(3) < EMA(12) (trend break).
- Orders decided on a candle fill at the next candle's open, per the
  harness rules; the bot mirrors that timing when tracking positions.
- Deterministic, standard library only, no network, one JSON decision
  per input line.

## Why

The score is final BTC × (1 − worst drawdown), with a 0.3% fee per
trade and a 20% minimum order size, so overtrading and deep drawdowns
are punished twice. The bot therefore trades rarely, only in confirmed
uptrends versus BTC, sizes at half of holdings, and exits quickly when
the trend or the position turns.

## Local validation

Parameters were selected with a local replay of the published
fill/fee/scoring rules on the kit development dataset
(2026-12-01 to 2026-12-04, 288 steps). On that window the bot finished
at about 1.054 BTC with a worst drawdown of about 2.5%, for a score of
about 1.028 (holding BTC scores 1.0 but is prize-ineligible without a
trade). Development performance does not guarantee the final window.
