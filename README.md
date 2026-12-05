# SolWhale Watch

Open-source, read-only Solana whale-movement scanner. It reads **real finalized blocks**
from a Solana RPC endpoint, finds large SOL and SPL-token transfers, prices them with the
Jupiter lite price API, and writes a JSONL feed, a markdown summary and a
self-contained HTML report (`out/`).

## Licence

MIT License, Copyright (c) 2026 SolWhale Labs. See [LICENSE](LICENSE).

## Quick start
```bash
python3 whalewatch.py --slots 20 --min-usd 100000 --out out   # one scan (operator-only if priced)
python3 whalewatch.py --price-source none --slots 20 --out out  # on-chain fields only, no USD
python3 whalewatch.py --watch --slots 10 --min-usd 250000      # loop, appends out/alerts.log
python3 -m unittest discover -s tests                          # unit tests
```
Python 3.9+, standard library only. No API key required. Generated reports land in `out/`, which is gitignored; do not force-add it.

**Install:** there is nothing to install and the package is not on PyPI. Clone it and run the script (Python 3.9 or newer):

```bash
git clone https://github.com/solwhalelabs/solwhale-watch.git && cd solwhale-watch && python3 whalewatch.py --price-source none --slots 20 --out out
```

That scans the last 20 finalized blocks with on-chain amounts only (no USD prices, so the output can be shared) and writes `out/events.jsonl`, `out/summary.md` and `out/report.html`. A run takes about 15 seconds on the default RPC node.

![Terminal output of SolWhale Watch: 20 blocks scanned, and the top of the summary table with asset, amount, from, to, programs and transaction](docs/quickstart.png)

The screenshot is the real output of that run on 5 Dec 2026, cropped to the first lines of `summary.md`. Without a price there is no size threshold for tokens, so many small-token moves are listed. Contributing: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Data sources
| Source | Use | Key? |
|---|---|---|
| `https://api.mainnet-beta.solana.com` (Solana RPC) | `getSlot`, `getBlock` | none (rate-limited; heavy calls like `getTokenLargestAccounts` return 429) |
| Jupiter lite price API `lite-api.jup.ag/price/v3` (Jupiter also documents keyless `api.jup.ag`; lite host is being phased out) | USD prices for **operator-only** local reports | none |
| Optional: another Solana RPC, set in the `SOLANA_RPC_URL` environment variable only, never in the repo | higher request limits | key stays in the environment |

## Data terms and published prices

Local reports that price tokens with the Jupiter price API are **for the operator only**. Jupiter's [SDK & API License Agreement](https://developers.jup.ag/docs/legal/sdk-api-license-agreement) clause 3.2(d) forbids selling, leasing, sharing, transferring or sublicensing the API, SDK, or any content obtained through the API to a third party unless Jupiter authorises it in writing. Do not commit `out/` or republish Jupiter-derived USD prices as a shared feed or dashboard.

Committed examples in this repository are **synthetic fixtures**, not live Jupiter output.

A hosted dashboard (roadmap item 2) needs either written consent (Jupiter refers to `info@jup.ag` in clause 2.4) or a terms-compatible price source. Other price sources checked on 28 Nov 2026 (Asia/Nicosia):

- **DefiLlama** ([Terms of Use](https://defillama.com/terms), effective 24 June 2025, clause 8): you may not republish the data in any form without permission, and commercial exploitation needs prior written consent. This is not a redistribution licence.
- **GeckoTerminal / CoinGecko** keyless API ([API Terms](https://www.coingecko.com/en/api_terms), [keyless docs](https://docs.coingecko.com/docs/keyless-public-api)): you may build a product that *displays* data with the required attribution; selling, redistributing or syndicating API access needs a custom or Enterprise licence. Better suited to an attributed display than Jupiter, but not a blanket right to republish a price feed.
- **Pyth**: the basic plan is view-only and has no API access. Redistribution rights are described for paid Pyth Pro, not that plan ([products & pricing](https://app.pyth.com/products)). Site terms also restrict extracting price data from the Pyth website.

Until one of those is agreed in writing or a clearly permitted source is wired in, do not ship Jupiter-priced pages on the site. Use `--price-source none` for on-chain-only reports that can be shared.

## How events are detected
Per successful transaction (vote/stake txs skipped): the largest net SOL (or token) outflow
and largest net inflow are paired; the smaller of the two is the amount. Token amounts are
valued only when Jupiter returns a price; unpriced tokens are skipped and counted, never
valued. Stablecoins (USDC/USDT/PYUSD) are priced at $1 (a convention, not a Jupiter quote).

## Honest limitations
- Heuristic: swaps, transfers between one entity's own accounts, and DEX routing can appear as transfers.
- No wallet labels (exchange/fund names) are bundled; add your own mapping if you keep one.
- Scans a window of recent slots on a shared Solana RPC endpoint; throughput is ~1 block per 1-3 s, so it is a sampler, not a full indexer. A keyed RPC or a geyser feed is needed for complete coverage.
- No Telegram or Discord transport; new lines in watch mode are written to a local file (`out/alerts.log`).
- Read-only: no wallet, signing, approvals, or deposits anywhere in the code.

## Paid reports (separate from this scanner)

This repository is the local scanner. Separate, paid, one-off reports are sold on the [order page](https://solwhalelabs.com/solwhale-watch-pay/):

- **Wallet report**, 5 USDC: one wallet in plain English — balances, recent activity, large moves and who it deals with. Delivered by email after payment is confirmed on-chain. Wallet reports often arrive within 10 minutes; every report order is delivered within 24 hours of on-chain confirmation or credited.
- **Token report**, 3 USDC: one token — who can mint or freeze it, its top holders, its age and their recent large moves. Delivery can take longer than a wallet report, up to about 12 hours.

Daily email alert subscriptions are not offered now. The scanner's `--watch` mode only appends lines to a local `out/alerts.log` file. On the order page, connect only to pay; we never ask for approvals or your recovery phrase, and you approve every payment in your wallet.

## Roadmap (grant milestones)
1. Wallet profile view (balances and recent activity for an address)
2. Persistent store + hosted dashboard (static site) with daily whale stats (not with Jupiter prices; see Data terms)
3. Optional webhook notifications, labelled-entity list contributed by community

## Support / Tip jar

Tips are voluntary and support open-source tools; no perks or returns.

SOL (Solana): `EswD7FenHrwKLHpfNkEXZctd1Luz5yLKEsUjFv1TCA4H`

<img src="assets/tip-sol-qr.png" alt="QR code for the SOL tip address" width="160">

Optional EVM: `0x672791c02ff009e8ba37A4C59ed9E2e0F67D201d`

Tip page: https://solwhalelabs.com/solwhale-watch/tip/
