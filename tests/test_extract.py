import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import whalewatch as w

A, B, C = "A"*44, "B"*44, "C"*44
def tx(pre, post, programs=("11111111111111111111111111111111",), err=None, tpre=(), tpost=()):
    keys = [A, B, C] + list(programs)
    return {"transaction": {"signatures": ["sig1"], "message": {"accountKeys": keys,
            "instructions": [{"programIdIndex": 3}]}},
            "meta": {"err": err, "fee": 5000, "preBalances": pre + [1]*len(programs), "postBalances": post + [1]*len(programs),
                     "preTokenBalances": list(tpre), "postTokenBalances": list(tpost)}}

class T(unittest.TestCase):
    def test_sol_transfer(self):
        t = tx([500*w.LAMPORTS, 0, 0], [100*w.LAMPORTS - 5000, 400*w.LAMPORTS, 0])
        sol, _ = w.extract(t, 1, 0, 100, {})
        self.assertEqual(len(sol), 1); self.assertEqual(sol[0]["amount"], 400.0)
        self.assertEqual((sol[0]["from"], sol[0]["to"]), (A, B))
    def test_failed_tx_ignored(self):
        t = tx([500*w.LAMPORTS, 0, 0], [100*w.LAMPORTS, 400*w.LAMPORTS, 0], err={"x": 1})
        self.assertEqual(w.extract(t, 1, 0, 1, {}), ([], []))
    def test_stake_skipped(self):
        t = tx([500*w.LAMPORTS, 0, 0], [100*w.LAMPORTS, 400*w.LAMPORTS, 0], programs=("Stake11111111111111111111111111111111111111",))
        self.assertEqual(w.extract(t, 1, 0, 1, {}), ([], []))
    def test_token_transfer(self):
        m = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        b = lambda i, o, v: {"accountIndex": i, "mint": m, "owner": o, "uiTokenAmount": {"uiAmountString": str(v)}}
        t = tx([10**9]*3, [10**9]*3, tpre=[b(0, A, 5000), b(1, B, 0)], tpost=[b(0, A, 1000), b(1, B, 4000)])
        _, tok = w.extract(t, 1, 0, 1e9, {})
        self.assertEqual(tok[0]["amount"], 4000.0); self.assertEqual(tok[0]["symbol"], "USDC")

if __name__ == "__main__": unittest.main()
