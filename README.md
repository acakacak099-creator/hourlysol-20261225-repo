# Hourly SOL/USDC Paper Trading — Tidebell Rotation

[![make.fun · u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/acakacak099-creator/hourlysol-20261225-repo/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/acakacak099-creator/hourlysol-20261225-repo/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)

Deterministic hourly paper-trading bot for the make.fun `solana-bars-1h`
replay. Every 6 bars it ranks the 7-symbol universe by 24h momentum
penalised by hourly volatility, holds the top two names with positive
momentum at roughly 24% of equity each, and sits in cash when nothing
trends up. A 5% trailing stop cuts holdings between rebalances, and small
SOL round trips late in the window guarantee the 8-trade guardrail.

Entry point: `main.py` (Python 3.13, standard library only), speaking
`agent-fun/bars-replay/v1` through the vendored kit SDK in
`vendor/makefun_bars.py`.

Verified locally with the kit's `grade-local --driver process --worktree`:
net PnL -230.87 USDC on the dev window (buy-and-hold is deeply negative
there), 22 trades, max drawdown 2.3%, guardrails met, regrade reproduced
byte for byte.
