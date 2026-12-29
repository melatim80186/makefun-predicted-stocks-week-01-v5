"""Selat Final Bracket - predicted-stocks-week-01 v5 live tick.

One NYSE session and a half remain, and this entry sits well
outside the paid places, so the design is a tournament bracket,
not a steady book:

* 100% of equity (the venue is cash-secured, so notional cannot
  pass roughly 100% of equity) in a single 3x semiconductor ETF.
  Long SOXL first: semis just printed a deep down day, and the
  conditional history after such days leans mean-reverting.
* One flip: if SOXL is down 3% or more versus its previous
  close during the final session, the downtrend is confirmed
  and the whole book flips once into SOXS, the inverse fund.
  The flip is the stop; there is no flatten-on-loss rule,
  because flattening while behind only locks in the loss.
* A profit-lock barrier: whenever the projected final
  MPPM(gamma=10), computed from the splits already banked plus
  the current day with the rest assumed flat, reaches the
  barrier, the book flattens to cash and stays there. Variance
  is an asset only until the paid bar is cleared.
* Late in the final session the barrier steps down, so a
  cleared bar is not handed back in the last hour.

Orders are market, stock class, clipped to at most 24% of
equity each, tagged mf1.<commit8>.<n> with a persistent
counter that is saved before every send. Sells go first; the
bot then waits for proceeds to settle and sizes buys to the
cash the venue actually reports. An insufficient-buying-power
refusal at full deployment means the target is reached, never
that a symbol is dead. State lives outside the repo; the API
key arrives only through the environment.
"""

import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("CT_API_URL", "https://api.predicted.gg")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "deadbeef")
STATE_PATH = os.environ.get("BOT_STATE", "bot-state.json")
DRY = os.environ.get("BOT_DRY") == "1"
SIM_PATH = os.environ.get("BOT_SIM", "")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

LONG_SYM = "SOXL"
INVERSE_SYM = "SOXS"
TARGET_WEIGHT = 0.99
CLIP_FRACTION = 0.24
MIN_ORDER_USD = 500.0
FLIP_DROP = -0.03
BARRIER = 1.85
LATE_BARRIER = 1.60
LATE_FROM_HOUR_UTC = 20
# Splits already banked for this agent: two flat days before it
# joined the race, then the first traded session.
BANKED_SPLITS = [0.0, 0.0, 0.03268]
SESSION_DAYS = {"2026-12-29", "2026-12-30"}
FINAL_DAY = "2026-12-30"


def log(msg):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{stamp}] {msg}", flush=True)


def http_json(method, path, body=None, timeout=30):
    """One JSON call with retry on truncated or throttled reads.

    GETs retry on connection resets, HTTP 429 and 5xx with
    backoff. POSTs retry only on 429, where the venue has
    plainly refused the order and a resend cannot duplicate a
    fill; any other POST failure is reported, not retried.
    """
    url = API + path
    data = json.dumps(body).encode() if body is not None else None
    last_err = None
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", "Bearer " + KEY)
        req.add_header("User-Agent", UA)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as err:
            payload = err.read().decode(errors="replace")
            if err.code == 429 and attempt < 3:
                time.sleep(2 ** attempt * 2)
                continue
            return err.code, payload
        except Exception as err:  # reset, truncated body, timeout
            last_err = err
            if method != "GET" or attempt == 3:
                return 599, str(err)
            time.sleep(2 ** attempt)
    return 599, str(last_err)


def yahoo_quote(symbol):
    """Latest price and previous close from Yahoo, or (None, None)."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{symbol}?range=5d&interval=1d")
    req = urllib.request.Request(url)
    req.add_header("User-Agent", UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            chart = json.loads(resp.read().decode())
        result = chart["chart"]["result"][0]
        closes = [c for c in result["indicators"]["quote"][0]["close"]
                  if c]
        if len(closes) >= 2:
            return closes[-1], closes[-2]
        if closes:
            return closes[-1], closes[-1]
    except Exception as err:
        log(f"yahoo {symbol} failed: {err}")
    return None, None


def load_state():
    try:
        with open(STATE_PATH) as fh:
            return json.load(fh)
    except Exception:
        return {"counter": 0, "orders_sent": 0}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh, indent=2, sort_keys=True)
    os.replace(tmp, STATE_PATH)


def projected_mppm(day_return, is_final_day):
    """Final MPPM if the book went flat right now.

    Banked splits plus the current day; on the penultimate day
    the last split is assumed flat, on the final day the
    current return is the last split.
    """
    splits = BANKED_SPLITS + [day_return]
    if not is_final_day:
        splits.append(0.0)
    mean_g = sum((1.0 + r) ** -9 for r in splits) / len(splits)
    return -28.0 * math.log(mean_g)


class Venue:
    """Account, positions and order placement, sim-aware."""

    def __init__(self, state):
        self.state = state
        self.sim = None
        if SIM_PATH:
            with open(SIM_PATH) as fh:
                self.sim = json.load(fh)

    def account(self):
        if self.sim:
            return self.sim["account"]
        status, body = http_json("GET", "/v1/account")
        if status != 200:
            raise RuntimeError(f"account HTTP {status}: {body}")
        return body

    def positions(self):
        if self.sim:
            return self.sim["positions"]
        status, body = http_json("GET", "/v1/positions")
        if status != 200:
            raise RuntimeError(f"positions HTTP {status}: {body}")
        return body.get("items", [])

    def open_orders(self):
        if self.sim:
            return self.sim.get("open_orders", [])
        status, body = http_json("GET", "/v1/orders?status=open&limit=100")
        if status != 200:
            log(f"open orders HTTP {status}; continuing without them")
            return []
        return body.get("items", [])

    def cancel(self, order_id):
        if DRY or self.sim:
            log(f"dry cancel {order_id}")
            return
        status, body = http_json("DELETE", f"/v1/orders/{order_id}")
        log(f"cancel {order_id} -> HTTP {status}")

    def place(self, side, symbol, qty, equity):
        """Send one clipped market order with a persisted tag."""
        self.state["counter"] = int(self.state.get("counter", 0)) + 1
        self.state["orders_sent"] = int(
            self.state.get("orders_sent", 0)) + 1
        tag = f"mf1.{COMMIT8}.{self.state['counter']}"
        save_state(self.state)
        notional = qty * self.price_hint.get(symbol, 0.0)
        log(f"{side} {symbol} qty={qty:.4f} (~${notional:,.0f}, "
            f"{notional / equity:.1%} equity) id={tag}")
        if DRY or self.sim:
            log("dry-run: order not sent")
            return True
        body = {
            "client_order_id": tag,
            "symbol": symbol,
            "asset_class": "stock",
            "side": side,
            "type": "market",
            "time_in_force": "day",
            "qty": f"{qty:.6f}",
        }
        status, resp = http_json("POST", "/v1/orders", body)
        if status in (200, 201, 202):
            log(f"{side} {symbol} accepted")
            return True
        # A buying-power refusal while fully deployed means the
        # cash-secured target is already reached. It is never a
        # reason to mark the symbol dead or to retry blindly.
        log(f"{side} {symbol} refused HTTP {status}: {str(resp)[:220]}")
        return False


def clip_qtys(notional, price, equity):
    """Split a notional into clips of at most 24% of equity."""
    qtys = []
    remaining = notional
    cap = CLIP_FRACTION * equity
    while remaining > MIN_ORDER_USD:
        piece = min(remaining, cap)
        qtys.append(piece / price)
        remaining -= piece
    return qtys


def main():
    now = datetime.now(timezone.utc)
    if SIM_PATH:
        with open(SIM_PATH) as fh:
            sim_now = json.load(fh).get("now")
        if sim_now:
            now = datetime.fromisoformat(sim_now.replace("Z", "+00:00"))
    day = now.strftime("%Y-%m-%d")
    in_session = day in SESSION_DAYS and (
        (now.hour == 14 and now.minute >= 30) or 15 <= now.hour < 21)
    state = load_state()
    if not in_session and not SIM_PATH:
        log(f"outside race sessions ({day} {now:%H:%M}Z); no-op")
        return 0

    venue = Venue(state)
    account = venue.account()
    equity = float(account["equity"])
    cash = float(account["cash"])
    positions = {}
    for pos in venue.positions():
        qty = float(pos["qty"])
        if abs(qty) > 1e-9:
            positions[pos["symbol"]] = {
                "qty": qty,
                "value": float(pos["market_value"]),
                "mark": float(pos["mark_price"]),
            }

    # Day-start equity: yesterday's last seen equity, so the
    # split return is close-to-close even across the open gap.
    if state.get("day") != day:
        state["day_start_equity"] = float(
            state.get("last_equity", equity))
        state["day"] = day
    day_start = float(state.get("day_start_equity", equity))
    day_return = equity / day_start - 1.0
    is_final = day == FINAL_DAY
    proj = projected_mppm(day_return, is_final)
    barrier = (LATE_BARRIER if is_final
               and now.hour >= LATE_FROM_HOUR_UTC else BARRIER)
    log(f"equity={equity:,.2f} cash={cash:,.2f} day={day_return:+.2%} "
        f"proj_mppm={proj:.3f} barrier={barrier:.2f} "
        f"positions={ {s: round(p['value']) for s, p in positions.items()} }")

    # Reconcile: cancel stale open stock orders from earlier
    # ticks. The resting crypto bind order is never touched.
    for order in venue.open_orders():
        if order.get("asset_class") != "stock":
            continue
        accepted = order.get("accepted_at", "")
        try:
            age = (now - datetime.fromisoformat(
                accepted.replace("Z", "+00:00"))).total_seconds()
        except Exception:
            age = 0
        if age > 12 * 60:
            venue.cancel(order["id"])

    # Prices: Yahoo first, position marks as fallback.
    prices = {}
    prev_closes = {}
    for sym in {LONG_SYM, INVERSE_SYM} | set(positions):
        price, prev = yahoo_quote(sym)
        if price is None and sym in positions:
            price = positions[sym]["mark"]
            prev = price
        if price:
            prices[sym] = price
            prev_closes[sym] = prev
    venue.price_hint = prices

    locked = bool(state.get("v5_locked"))
    if not locked and proj >= barrier:
        locked = True
        state["v5_locked"] = True
        log(f"barrier cleared (proj {proj:.3f} >= {barrier:.2f}); "
            "flattening to cash for good")

    flipped = bool(state.get("v5_flipped"))
    if is_final and not flipped and not locked:
        price = prices.get(LONG_SYM)
        prev = prev_closes.get(LONG_SYM)
        if price and prev and price / prev - 1.0 <= FLIP_DROP:
            flipped = True
            state["v5_flipped"] = True
            log(f"{LONG_SYM} {price / prev - 1:+.2%} vs prev close; "
                f"flipping the book into {INVERSE_SYM}")

    target = None if locked else (INVERSE_SYM if flipped else LONG_SYM)

    # Sells first: everything that is not the target, plus any
    # target weight above the cap.
    sold_any = False
    for sym, pos in sorted(positions.items()):
        want_value = TARGET_WEIGHT * equity if sym == target else 0.0
        excess = pos["value"] - want_value
        if excess <= MIN_ORDER_USD:
            continue
        price = prices.get(sym, pos["mark"])
        for qty in clip_qtys(excess, price, equity):
            qty = min(qty, pos["qty"])
            if venue.place("sell", sym, qty, equity):
                sold_any = True
            pos["qty"] -= qty

    # Buys sized to reported cash after sell proceeds settle.
    if target and target in prices:
        for round_no in range(2):
            if sold_any and not (DRY or SIM_PATH):
                time.sleep(6)
            account = venue.account()
            equity = float(account["equity"])
            cash = float(account["cash"])
            # Always re-read the target weight: the snapshot
            # from tick start is stale once sells have filled.
            held = 0.0
            for pos in venue.positions():
                if pos["symbol"] == target:
                    held += float(pos["market_value"])
            gap = TARGET_WEIGHT * equity - held
            spendable = min(gap, cash * 0.995)
            if spendable <= MIN_ORDER_USD:
                log(f"target reached or cash-bound: gap=${gap:,.0f} "
                    f"cash=${cash:,.0f}")
                break
            for qty in clip_qtys(spendable, prices[target], equity):
                if not venue.place("buy", target, qty, equity):
                    break
            sold_any = False

    state["last_equity"] = equity
    state["last_day"] = day
    save_state(state)
    log("tick done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
