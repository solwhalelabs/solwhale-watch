# Contributing to SolWhale Watch

Thanks for helping. SolWhale Watch is a single-file, read-only scanner (`whalewatch.py`) with a small test file. Changes are easiest to review when they are small and come with a test.

## Ground rules

- Read-only. The script reads finalized blocks and writes local files. It has no wallet, no signing, no approvals and no deposits, and that stays true.
- Standard library only (Python 3.9 or newer). No third-party packages.
- No keys. An RPC URL with an API key goes in the `SOLANA_RPC_URL` environment variable and never into a commit, a test or an issue. The script never prints the URL.
- Price data terms matter. Jupiter-priced output is for the operator only; see "Data terms and published prices" in the README. Never commit real priced output. Examples and test data must be synthetic or on-chain amounts only (`--price-source none`).
- Be honest in the output and docs: events are heuristics (largest net outflow against largest net inflow per transaction) and can include moves between one owner's own accounts.

## Set up

```bash
git clone https://github.com/solwhalelabs/solwhale-watch.git
cd solwhale-watch
python3 whalewatch.py --help
```

## Run the tests

The tests build fake transactions and do not use the network:

```bash
python3 -m unittest discover -s tests
```

To try a live scan (it needs network access to a Solana RPC node and writes to the git-ignored `out/` directory):

```bash
python3 whalewatch.py --price-source none --slots 5 --out out
```

Use `--sleep` to go slower if the RPC node rate-limits you.

## Where things are

- `extract()` in `whalewatch.py` turns one transaction into SOL and token events. Its tests are in `tests/test_extract.py`; new cases usually go there, built with the `tx()` helper.
- `scan()` fetches blocks and applies thresholds, `write_outputs()` writes `events.jsonl`, `summary.md` and `report.html`, and `main()` holds the options.
- `index.html`, `tip/` and `assets/` are the project page and tip page.

## Pull request checklist

- [ ] The change is small and does one thing.
- [ ] `python3 -m unittest discover -s tests` passes.
- [ ] New behaviour has a test. Bug fixes have a test that failed before the fix.
- [ ] No keys, no RPC URLs with keys, no committed `out/` files, no real priced output.
- [ ] README is updated if an option or the output changed.

## Reporting a problem

Open an issue with the command you ran and the output. Remove any RPC URL that contains an API key. For a security concern, email hello@solwhalelabs.com instead of opening an issue.

Good first issues are labelled `good first issue`.
