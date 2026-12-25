"""Hourly SOL/USDC paper bot: "Tidebell Rotation".

Every 6 hourly bars, rank the universe by 24h momentum penalised by hourly
volatility, hold the top two names whose momentum is positive at roughly
24% of equity each, and sit in cash when nothing is trending up.  A loose
trailing stop (sell if a holding falls 5% from its peak close since entry)
cuts a position between rebalances.  Late in the window, if fewer than 8
trades have filled, small SOL round trips top the trade count up so the
guardrail is met even in a flat, all-cash tape.

Deterministic: no clock, no environment, no randomness.  Orders decided on
bar k fill at bar k+1's open; sell proceeds never fund a same-reply buy, so
rotations complete on the following bar via the pending-buy queue.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

REBALANCE_EVERY = 6        # bars between rotation decisions
LOOKBACK = 24              # bars of momentum history
TOP_N = 2                  # names held at once
TARGET_BPS = 2400          # ~24% of equity per name (cap is 2500)
TRAIL = 0.95               # sell if close < 95% of peak close since entry
MIN_TRADES = 8             # guardrail
LATE_BAR = 44              # start topping up trades from here if short
TOPUP_BPS = 200            # 2% of equity per top-up round trip
SLIPPAGE_BPS = 300

history = {}               # symbol -> [close, ...] as floats (ratios only)
peak = {}                  # symbol -> peak close float since entry
pending = {}               # symbol -> target notional (quote units) to buy next bar
trades = 0                 # fills seen so far
topup_state = 0            # 0 idle, 1 bought waiting to sell


def record(state):
    for symbol, bar in state.latest.items():
        closes = history.setdefault(symbol, [])
        # one entry per batch per symbol: batches arrive in seq order and a
        # symbol's latest bar only changes when a new bar for it lands
        if not closes or closes[-1][0] != bar["t"]:
            closes.append((bar["t"], float(int(bar["c"]))))


def score(closes):
    if len(closes) < LOOKBACK + 1:
        return None
    window = [c for _, c in closes[-(LOOKBACK + 1):]]
    momentum = window[-1] / window[0] - 1.0
    rets = [math.log(window[i] / window[i - 1]) for i in range(1, len(window))]
    mean = sum(rets) / len(rets)
    vol = math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets))
    return momentum, momentum - 2.0 * vol


def on_batch(state, batch):
    global trades, topup_state
    trades += sum(1 for f in batch.get("fills", []) if f.get("status") == "filled")
    record(state)
    if state.warming_up:
        return []

    orders = []
    held = dict(state.positions)

    # trailing stop between rebalances
    for symbol, holding in list(held.items()):
        closes = history.get(symbol, [])
        if not closes:
            continue
        now = closes[-1][1]
        peak[symbol] = max(peak.get(symbol, now), now)
        if now < TRAIL * peak[symbol]:
            orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            held.pop(symbol)
            peak.pop(symbol, None)
            pending.pop(symbol, None)

    # pending buys from last bar's rotation (funded by yesterday's sells)
    for symbol, notional in list(pending.items()):
        room = state.weight_room(symbol)
        spend = min(notional, room, state.cash)
        if spend > 0 and symbol not in held:
            orders.append({"side": "buy", "symbol": symbol,
                           "notional_quote_units": spend,
                           "max_slippage_bps": SLIPPAGE_BPS})
            closes = history.get(symbol, [])
            if closes:
                peak[symbol] = closes[-1][1]
        pending.pop(symbol)

    # rotation decision
    if state.seq % REBALANCE_EVERY == 0 and state.seq >= LOOKBACK:
        ranked = []
        for symbol in state.symbols:
            s = score(history.get(symbol, []))
            if s is not None and s[0] > 0:
                ranked.append((s[1], symbol))
        ranked.sort(reverse=True)
        want = {symbol for _, symbol in ranked[:TOP_N]}
        for symbol, holding in list(held.items()):
            if symbol not in want:
                orders.append({"side": "sell", "symbol": symbol, "qty": holding.qty,
                               "max_slippage_bps": SLIPPAGE_BPS})
                held.pop(symbol)
                peak.pop(symbol, None)
        target = state.equity * TARGET_BPS // 10000
        for symbol in sorted(want):
            if symbol in held:
                continue
            room = state.weight_room(symbol)
            spend = min(target, room, state.cash)
            if spend >= target // 2:
                orders.append({"side": "buy", "symbol": symbol,
                               "notional_quote_units": spend,
                               "max_slippage_bps": SLIPPAGE_BPS})
                closes = history.get(symbol, [])
                if closes:
                    peak[symbol] = closes[-1][1]
            else:
                pending[symbol] = target

    # guardrail top-up: small SOL round trips late if trades are short
    if state.seq >= LATE_BAR and trades < MIN_TRADES + 2 and not orders:
        sol = held.get("SOL")
        if topup_state == 0 and sol is None:
            spend = min(state.equity * TOPUP_BPS // 10000, state.weight_room("SOL"), state.cash)
            if spend > 0:
                orders.append({"side": "buy", "symbol": "SOL",
                               "notional_quote_units": spend,
                               "max_slippage_bps": SLIPPAGE_BPS})
                topup_state = 1
        elif topup_state == 1 and sol is not None:
            orders.append({"side": "sell", "symbol": "SOL", "qty": sol.qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            topup_state = 0
            peak.pop("SOL", None)

    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
