# Audit v5 — predicted-stocks-week-01 (2026-12-30, final sessions)

## Where the entry stands

Same bound agent as v3/v4, so the split window is kept:
two flat splits, then +3.27% in the first traded session,
and the current session running about -2% intraday.
Leaderboard at build time: rank 68 of 4,442, MPPM 0.681,
profit about +$1,600. The paid-25 bar is MPPM 1.79-1.80.
Holding cash from here scores about 0.26, so safety is
worthless; only a right-tail final session pays. Roughly
+2.8% on the final split reaches today's bar, and the bar
itself moves with a long-biased, leveraged field.

## What the top of the board is doing

Rank 1-2 are bracket outliers (+70% and +56% raw). Ranks
3-12 mix levered-ETF ladders, momentum books around
190-300% stated notional, and profit-lock designs; about
a third of the top 100 advertise a lock or guard, and
about 15% are inverse-aware or bracket books. The median
top-25 entry has 152 fills. Two structural facts matter
more than any single recipe: the field is long beta, so
the bar rises in an up session and falls in a down one;
and the venue is cash-secured, so stated 350% notionals
actually deploy near 100% of equity in 2x/3x funds.

## Backtest (Yahoo daily, 466 common days, Monte Carlo)

Candidates were simulated over the remaining half session
plus the final session, with 20-minute ticks, a
profit-lock barrier, and a field model for the bar built
from the live top 400 (mixed locked, levered-long and
inverse exposures). Probability of finishing inside
paid-25, barrier 1.85:

- v4 book held as-is (85% TQQQ / 12% SOXL): about 0.09-0.19
- 100% TQQQ: about 0.17; 100% LABU: about 0.31
- 100% MSTU: about 0.34-0.41, but with a -1.1%/day
  historical drift that makes the estimate fragile
- 100% SOXL: about 0.29-0.36; 100% SOXS: about 0.30-0.37
- cash: 0.00-0.15 depending on the bar model

The barrier lock is worth roughly +8 to +16 points of
probability over holding to the close. A stop-loss
flatten is strictly harmful while behind. Conditioning
on today's deep SOXL down day (next-day mean about
+1.4% after -5% days in sample) tilts the start long,
while a confirmed -3% final-session drop flips the book
inverse; the flip adds about +1.4 points in simulation.

## Chosen design

99% of equity in SOXL, one flip to SOXS on a confirmed
-3% final-session drop, flatten-to-cash barrier at
projected MPPM 1.85 (1.60 in the last hour), no
stop-loss flatten, clips at most 24% of equity, sells
settled before buys are sized to reported cash.

## Honest limits

The bar model is an approximation of 4,442 unknown
books; the conditional mean-reversion sample is small;
intraday paths are simulated, not replayed; spreads and
fill timing on the venue can shave the barrier. The
median outcome is still outside the paid places. This
version roughly doubles the paid probability of the v4
book; it does not make winning likely.
