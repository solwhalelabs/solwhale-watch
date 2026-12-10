#!/usr/bin/env python3
"""SolWhale Watch - open-source Solana whale-movement scanner.

Pulls REAL finalized blocks from a Solana JSON-RPC endpoint, extracts large
SOL and SPL-token balance movements, prices tokens with the Jupiter lite price
API, and writes events.jsonl + summary.md + report.html.

Python 3.9+ standard library only. No API key needed. No wallet, no signing, no
token approvals: strictly read-only.
"""
import argparse, html, json, os, sys, time, urllib.request, urllib.error

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
JUP_PRICE = "https://lite-api.jup.ag/price/v3?ids="
WSOL = "So11111111111111111111111111111111111111112"
LAMPORTS = 1_000_000_000
STABLES = {
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT",
    "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": "PYUSD",
}
# Program ids used only to label/skip transactions (labels are best-effort).
PROGRAMS = {
    "11111111111111111111111111111111": "System",
    "Stake11111111111111111111111111111111111111": "Stake",
    "Vote111111111111111111111111111111111111111": "Vote",
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4": "Jupiter v6",
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium AMM",
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM",
}
SKIP_PROGRAMS = {"Vote", "Stake"}


def rpc(url, method, params, retries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(retries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json", "user-agent": "solwhale-watch/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            if "error" in d:
                # -32009 / -32007: slot skipped or missing -> not retryable
                if d["error"].get("code") in (-32009, -32007, -32004):
                    return None
                raise RuntimeError(d["error"])
            return d["result"]
        except (urllib.error.URLError, RuntimeError, TimeoutError, json.JSONDecodeError) as e:
            time.sleep(1.5 * (i + 1))
            last = RuntimeError("invalid JSON from RPC") if isinstance(e, json.JSONDecodeError) else e
    print(f"[warn] {method} failed: {last}", file=sys.stderr)
    return None


def account_keys(tx):
    msg = tx["transaction"]["message"]
    keys = list(msg["accountKeys"])
    la = tx["meta"].get("loadedAddresses") or {}
    return keys + la.get("writable", []) + la.get("readonly", [])


def tx_programs(tx, keys):
    out = set()
    for ix in tx["transaction"]["message"]["instructions"]:
        out.add(PROGRAMS.get(keys[ix["programIdIndex"]], keys[ix["programIdIndex"]][:6] + ".."))
    return sorted(out)


def extract(tx, slot, block_time, min_sol, token_floor):
    """Return (sol_events, token_candidates) for one transaction."""
    meta = tx["meta"]
    if meta.get("err") is not None:
        return [], []
    keys = account_keys(tx)
    progs = tx_programs(tx, keys)
    if SKIP_PROGRAMS & set(progs):
        return [], []
    sig = tx["transaction"]["signatures"][0]
    base = {"slot": slot, "time": block_time, "signature": sig, "programs": progs}
    pre, post = meta["preBalances"], meta["postBalances"]
    deltas = [post[i] - pre[i] for i in range(len(keys))]
    deltas[0] += meta.get("fee", 0)  # ignore fee for the fee payer
    sol = []
    out_i = min(range(len(deltas)), key=lambda i: deltas[i])
    in_i = max(range(len(deltas)), key=lambda i: deltas[i])
    amt = min(-deltas[out_i], deltas[in_i]) / LAMPORTS
    if amt >= min_sol:
        sol.append({**base, "kind": "SOL", "mint": WSOL, "symbol": "SOL", "amount": round(amt, 4),
                    "from": keys[out_i], "to": keys[in_i]})
    # token movements: net change per (owner, mint)
    agg = {}
    for side, lst in (("pre", meta.get("preTokenBalances") or []), ("post", meta.get("postTokenBalances") or [])):
        for b in lst:
            owner = b.get("owner") or keys[b["accountIndex"]]
            v = float(b["uiTokenAmount"].get("uiAmountString") or 0)
            k = (owner, b["mint"])
            agg.setdefault(k, 0.0)
            agg[k] += v if side == "post" else -v
    by_mint = {}
    for (owner, mint), d in agg.items():
        by_mint.setdefault(mint, []).append((d, owner))
    toks = []
    for mint, lst in by_mint.items():
        neg = min(lst); pos = max(lst)
        amt = min(-neg[0], pos[0])
        if amt >= token_floor.get(mint, 1000.0) and mint != WSOL:
            toks.append({**base, "kind": "TOKEN", "mint": mint, "symbol": STABLES.get(mint, mint[:6] + ".."),
                         "amount": round(amt, 4), "from": neg[1], "to": pos[1]})
    return sol, toks


def prices(mints):
    out, mints = {}, [m for m in set(mints)]
    for i in range(0, len(mints), 50):
        chunk = mints[i:i + 50]
        try:
            with urllib.request.urlopen(urllib.request.Request(JUP_PRICE + ",".join(chunk), headers={"user-agent": "solwhale-watch/0.1"}), timeout=30) as r:
                d = json.load(r)
            for m, v in d.items():
                if v and v.get("usdPrice"):
                    out[m] = float(v["usdPrice"])
        except Exception as e:
            print(f"[warn] price lookup failed: {e}", file=sys.stderr)
    return out


def scan(url, slots, min_usd, min_sol_floor, sleep, start_slot=None, price_source="jupiter"):
    head = start_slot or rpc(url, "getSlot", [{"commitment": "finalized"}])
    if head is None:
        raise SystemExit("could not reach RPC")
    sol_ev, tok_ev, scanned = [], [], 0
    for slot in range(head, head - slots, -1):
        blk = rpc(url, "getBlock", [slot, {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                           "transactionDetails": "full", "rewards": False}])
        time.sleep(sleep)
        if not blk:
            continue
        scanned += 1
        for tx in blk["transactions"]:
            s, t = extract(tx, slot, blk.get("blockTime"), min_sol_floor, {})
            sol_ev += s
            tok_ev += t
    if price_source == "none":
        events = sol_ev + tok_ev
        events.sort(key=lambda e: -e["amount"])
        return {"head_slot": head, "slots_requested": slots, "blocks_scanned": scanned,
                "sol_usd": None, "events": events, "unpriced_candidates": 0,
                "price_source": "none"}
    px = prices([WSOL] + [e["mint"] for e in tok_ev if e["mint"] not in STABLES])
    for m in STABLES:
        px[m] = 1.0
    events = []
    for e in sol_ev + tok_ev:
        p = px.get(e["mint"])
        if p is None:
            continue  # unpriced token: not claimed as USD value
        e["usd"] = round(e["amount"] * p, 2)
        if e["usd"] >= min_usd:
            events.append(e)
    events.sort(key=lambda e: -e["usd"])
    return {"head_slot": head, "slots_requested": slots, "blocks_scanned": scanned,
            "sol_usd": px.get(WSOL), "events": events,
            "unpriced_candidates": len({e["mint"] for e in tok_ev if e["mint"] not in px}),
            "price_source": "jupiter"}


def short(a):
    return a[:4] + ".." + a[-4:]


OPERATOR_NOTICE = (
    "Operator-only if this report includes Jupiter-derived USD prices. "
    "Jupiter API licence 3.2(d) forbids sharing API content with third parties. "
    "Do not republish these prices. Use --price-source none for on-chain-only output."
)


def write_outputs(res, outdir, rpc_label):
    os.makedirs(outdir, exist_ok=True)
    ev = res["events"]
    priced = res.get("price_source") != "none"
    with open(os.path.join(outdir, "events.jsonl"), "w") as f:
        for e in ev:
            row = dict(e)
            if not priced:
                row.pop("usd", None)
            f.write(json.dumps(row) + "\n")
    tot = sum(e.get("usd") or 0 for e in ev) if priced else None
    lines = ["# SolWhale Watch summary", "",
             f"- Blocks scanned: {res['blocks_scanned']} of {res['slots_requested']} requested (head slot {res['head_slot']})",
             f"- Price source: {res.get('price_source', 'jupiter')}"]
    if priced:
        lines.append(f"- SOL price used (Jupiter lite): ${res['sol_usd']}")
        lines.append(f"- Whale events (>= threshold): {len(ev)}, total ${tot:,.0f}")
        lines.append(f"- Unpriced token candidates skipped (never valued): {res['unpriced_candidates']}")
        lines.append(f"- {OPERATOR_NOTICE}")
    else:
        lines.append(f"- Events (on-chain amounts only; no USD): {len(ev)}")
        lines.append("- USD columns omitted (--price-source none).")
    lines += ["", "Heuristic: largest net outflow vs largest net inflow per transaction; may include transfers between one entity's own accounts. Not financial advice.", ""]
    if priced:
        lines += ["| USD | Asset | Amount | From | To | Programs | Tx |", "|---|---|---|---|---|---|---|"]
        for e in ev[:25]:
            lines.append(f"| {e['usd']:,.0f} | {e['symbol']} | {e['amount']:,.2f} | {short(e['from'])} | {short(e['to'])} | {', '.join(e['programs'])} | {e['signature'][:12]}.. |")
    else:
        lines += ["| Asset | Amount | From | To | Programs | Tx |", "|---|---|---|---|---|---|"]
        for e in ev[:25]:
            lines.append(f"| {e['symbol']} | {e['amount']:,.2f} | {short(e['from'])} | {short(e['to'])} | {', '.join(e['programs'])} | {e['signature'][:12]}.. |")
    open(os.path.join(outdir, "summary.md"), "w").write("\n".join(lines) + "\n")
    if priced:
        rows = "".join(
            f"<tr><td>{e['usd']:,.0f}</td><td>{html.escape(e['symbol'])}</td><td>{e['amount']:,.2f}</td>"
            f"<td><a href='https://solscan.io/account/{e['from']}'>{short(e['from'])}</a></td>"
            f"<td><a href='https://solscan.io/account/{e['to']}'>{short(e['to'])}</a></td>"
            f"<td>{html.escape(', '.join(e['programs']))}</td>"
            f"<td><a href='https://solscan.io/tx/{e['signature']}'>{e['signature'][:10]}..</a></td></tr>" for e in ev)
        top = ev[:10]
        mx = max([e["usd"] for e in top] or [1])
        bars = "".join(f"<div class=b><span>{e['symbol']} {short(e['from'])}&rarr;{short(e['to'])}</span>"
                       f"<i style='width:{100*e['usd']/mx:.0f}%'></i><b>${e['usd']:,.0f}</b></div>" for e in top)
        intro = (f"{res['blocks_scanned']} finalized blocks (head slot {res['head_slot']}) from "
                 f"<code>{html.escape(rpc_label)}</code>. {len(ev)} events &ge; threshold, ${tot:,.0f} total. "
                 f"SOL=${res['sol_usd']}. {html.escape(OPERATOR_NOTICE)} Not financial advice.")
        headrow = "<tr><th>USD</th><th>Asset</th><th>Amount</th><th>From</th><th>To</th><th>Programs</th><th>Tx</th></tr>"
    else:
        rows = "".join(
            f"<tr><td>{html.escape(e['symbol'])}</td><td>{e['amount']:,.2f}</td>"
            f"<td><a href='https://solscan.io/account/{e['from']}'>{short(e['from'])}</a></td>"
            f"<td><a href='https://solscan.io/account/{e['to']}'>{short(e['to'])}</a></td>"
            f"<td>{html.escape(', '.join(e['programs']))}</td>"
            f"<td><a href='https://solscan.io/tx/{e['signature']}'>{e['signature'][:10]}..</a></td></tr>" for e in ev)
        top = ev[:10]
        mx = max([e["amount"] for e in top] or [1])
        bars = "".join(f"<div class=b><span>{e['symbol']} {short(e['from'])}&rarr;{short(e['to'])}</span>"
                       f"<i style='width:{100*e['amount']/mx:.0f}%'></i><b>{e['amount']:,.2f}</b></div>" for e in top)
        intro = (f"{res['blocks_scanned']} finalized blocks (head slot {res['head_slot']}) from "
                 f"<code>{html.escape(rpc_label)}</code>. {len(ev)} events, on-chain amounts only (no USD). "
                 f"Heuristic labels; not financial advice.")
        headrow = "<tr><th>Asset</th><th>Amount</th><th>From</th><th>To</th><th>Programs</th><th>Tx</th></tr>"
    page = f"""<!doctype html><meta charset=utf-8><title>SolWhale Watch</title>
<style>body{{font:14px system-ui;margin:2em;max-width:1000px}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:4px 8px;text-align:left}}
.b{{display:flex;gap:8px;align-items:center;margin:3px 0}}.b span{{width:260px;font-size:12px}}.b i{{background:#6c4ff5;height:14px;display:block}}</style>
<h1>SolWhale Watch</h1><p>{intro}</p>
<h2>Top movements</h2>{bars}<h2>All events</h2>
<table>{headrow}{rows}</table>"""
    open(os.path.join(outdir, "report.html"), "w").write(page)


def resolve_rpc(cli_rpc):
    """Return the RPC URL. Never print it: it may contain an API key."""
    return cli_rpc or os.environ.get("SOLANA_RPC_URL") or DEFAULT_RPC


def rpc_label(url):
    return "Solana RPC" if url == DEFAULT_RPC else "custom RPC"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rpc", default=None,
                    help="RPC URL. Defaults to env SOLANA_RPC_URL, else the default Solana RPC. Never commit a keyed URL.")
    ap.add_argument("--slots", type=int, default=20, help="number of recent finalized slots to scan")
    ap.add_argument("--min-usd", type=float, default=100_000,
                    help="USD threshold when --price-source jupiter (ignored for none)")
    ap.add_argument("--min-sol", type=float, default=100, help="pre-filter: smallest SOL move considered")
    ap.add_argument("--price-source", choices=("jupiter", "none"), default="jupiter",
                    help="jupiter: operator-only USD prices (do not republish). none: on-chain amounts only.")
    ap.add_argument("--sleep", type=float, default=0.4, help="seconds between block fetches (rate limits)")
    ap.add_argument("--out", default="out")
    ap.add_argument("--watch", action="store_true", help="repeat forever, appending alerts to out/alerts.log")
    a = ap.parse_args()
    url = resolve_rpc(a.rpc)
    seen = set()
    while True:
        res = scan(url, a.slots, a.min_usd, a.min_sol, a.sleep, price_source=a.price_source)
        write_outputs(res, a.out, rpc_label(url))
        print(f"scanned {res['blocks_scanned']} blocks, {len(res['events'])} whale events -> {a.out}/")
        if not a.watch:
            break
        with open(os.path.join(a.out, "alerts.log"), "a") as f:
            for e in res["events"]:
                key = (e["signature"], e["mint"])
                if key in seen:
                    continue
                seen.add(key)
                if "usd" in e:
                    f.write(f"{time.strftime('%F %T')} ${e['usd']:,.0f} {e['symbol']} {short(e['from'])}->{short(e['to'])} {e['signature']}\n")
                else:
                    f.write(f"{time.strftime('%F %T')} {e['amount']} {e['symbol']} {short(e['from'])}->{short(e['to'])} {e['signature']}\n")


if __name__ == "__main__":
    main()
