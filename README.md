# Selat Final Bracket — predicted-stocks-week-01 v5

[![make.fun](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme)
[![rank](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01-v5/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme)
[![reward](https://make.fun/badge/predicted-stocks-week-01/melatim80186/makefun-predicted-stocks-week-01-v5/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme)

A live US equities bot for the predicted.gg week race, scored
by annualized MPPM(gamma=10) over five NYSE daily splits.
This fifth version is built for the endgame: with one session
and a half left and the entry outside the paid places, it
trades a concentrated bracket instead of a steady book.

## Strategy

- **One name, full weight.** The venue is cash-secured, so
  notional tops out near 100% of equity. The book holds a
  single 3x semiconductor ETF at 99% of equity, clipped into
  orders of at most 24% of equity, each tagged
  `mf1.<commit8>.<n>` with a persistent counter.
- **Long first, one flip.** Semis just printed a deep down
  day; after such days the next session leans mean-reverting,
  so the book starts long SOXL. If SOXL is down 3% or more
  versus its previous close during the final session, the
  downtrend is confirmed and the book flips once into SOXS,
  the inverse fund. The flip replaces a stop-loss: flattening
  while behind only locks in the loss, while flipping keeps
  the right tail alive against a long-biased field.
- **Profit-lock barrier.** Every tick projects the final
  MPPM from the splits already banked plus the current day,
  with the rest assumed flat. At a projection of 1.85 the
  book flattens to cash and stays there; late in the final
  session the barrier steps down to 1.60 so a cleared paid
  bar is not handed back in the last hour.
- **Venue-proof tick.** Positions and open orders are
  reconciled before trading, stale stock orders are
  cancelled (the resting bind order never is), sells settle
  before buys are sized to reported cash, and a
  buying-power refusal at full deployment is read as
  "target reached", never as a dead symbol. Reads retry on
  truncated or throttled responses; order posts retry only
  on an explicit 429 refusal.

## Layout

- `bot.py` — the live tick, run on the entrant's machine
  during NYSE sessions; key and state path come from the
  environment, never from the repo.
- `main.py` — sandbox entrypoint; copies `PREDICTED.json`
  (the signed bind receipt for the same agent as the earlier
  versions) to the output directory.
- `ANALYSIS.md` — the audit and backtest behind this version.

## Running a tick

Set `CT_API_KEY`, `RACE_COMMIT8` and `BOT_STATE`, then run
`python3 bot.py`. Outside the race sessions it is a no-op.
`BOT_DRY=1` prints intended orders without sending them,
and `BOT_SIM=<file>` replays a saved account snapshot
through the same decision path for offline checks.
