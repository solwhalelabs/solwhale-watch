# SolWhale Watch summary (synthetic fixture)

This file is a **synthetic fixture** for documentation. Amounts, USD figures,
addresses, program labels, signatures and the head slot are invented. They are
**not** live Jupiter prices and not a real chain snapshot.

A live check on 28 Nov 2026 used the command below (25 slots, $3,000 threshold,
not the README default of `--min-usd 100000`). That live, Jupiter-priced
output is intentionally not in this repository (see README, Data terms).

```bash
python3 whalewatch.py --slots 25 --min-usd 3000 --out out
```

- Blocks scanned: 25 of 25 requested (head slot 100000000)
- SOL price used (synthetic fixture): $100.00
- Whale events (>= $3,000 threshold): 4, total $92,500
- Unpriced token candidates skipped (never valued): 3

Heuristic: largest net outflow vs largest net inflow per transaction; may include transfers between one entity's own accounts. Not financial advice.

Operator-only when priced with Jupiter: do not republish those USD figures.

| USD | Asset | Amount | From | To | Programs | Tx |
|---|---|---|---|---|---|---|
| 45,000 | SOL | 450.00 | 1111..1111 | 2222..2222 | System, Tokenk.. | SynthTx0001.. |
| 25,000 | USDC | 25,000.00 | 3333..3333 | 4444..4444 | Tokenk.. | SynthTx0002.. |
| 14,500 | SOL | 145.00 | 5555..5555 | 6666..6666 | System, Tokenk.., JUP6.. | SynthTx0003.. |
| 8,000 | USDC | 8,000.00 | 7777..7777 | 8888..8888 | Tokenk.., routeU.. | SynthTx0004.. |
