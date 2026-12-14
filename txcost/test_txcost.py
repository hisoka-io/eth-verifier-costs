"""Known-answer tests for txcost. Run: python3 -m unittest discover -s txcost -v

Vectors:
  probe-*   the minimal probes in probes/ (empty call, 1,000 non-zero calldata bytes), MEASURED on mainnet and Sepolia
  zksync    era-contracts PR 2760 "Gas": 109,268 B, 3,569,921 execution + 1,739,156 calldata + 21,000; floor 4.37M (READ)
  receipts  saved mainnet, Sepolia and Hoodi transactions in fixtures/txcost/ (offline replay of saved responses)
"""
import json
import os
import unittest

import txcost as t

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "..", "fixtures", "txcost")


def call_shape(zero=0, nonzero=0, create=False, value=False):
    return t.TxShape(zero, nonzero, create, False, value, 0, 0, 0)


class Formulas(unittest.TestCase):
    def test_empty_call(self):
        s = call_shape()
        self.assertEqual(t.intrinsic_gas("prague", s), 21_000)
        self.assertEqual(t.floor_gas("prague", s), 21_000)
        self.assertEqual(t.intrinsic_gas("glamsterdam", s), 15_000)
        self.assertEqual(t.floor_gas("glamsterdam", s), 15_000)

    def test_1000_nonzero_bytes(self):
        s = call_shape(nonzero=1_000)
        self.assertEqual(t.intrinsic_gas("istanbul", s), 37_000)
        self.assertEqual(t.floor_gas("prague", s), 61_000)
        self.assertEqual(t.floor_gas("glamsterdam", s), 79_000)
        self.assertTrue(t.split("prague", s, 61_000).floor_binds)
        self.assertTrue(t.split("glamsterdam", s, 79_000).floor_binds)

    def test_zero_bytes_cost_the_same_as_nonzero_under_7976(self):
        self.assertEqual(t.floor_gas("glamsterdam", call_shape(zero=1_000)), 79_000)
        self.assertEqual(t.floor_gas("prague", call_shape(zero=1_000)), 31_000)

    def test_value_transfer_base(self):
        self.assertEqual(t.base_cost("glamsterdam", call_shape(value=True)), 21_000)

    def test_create_base(self):
        s = call_shape(nonzero=64, create=True)
        self.assertEqual(t.intrinsic_gas("prague", s), 21_000 + 16 * 64 + 32_000 + 2 * 2)
        self.assertEqual(t.intrinsic_gas("glamsterdam", s), 24_000 + 16 * 64 + 2 * 2)
        self.assertEqual(t.floor_gas("glamsterdam", s), 24_000 + 64 * 64)

    def test_access_list(self):
        s = t.TxShape(0, 0, False, False, False, 1, 2, 0)
        self.assertEqual(t.intrinsic_gas("prague", s), 21_000 + 2_400 + 2 * 1_900)
        self.assertEqual(t.intrinsic_gas("glamsterdam", s), 15_000 + 2_400 + 2 * 1_900 + 64 * (20 + 64))


class ZksyncAirbenderV3(unittest.TestCase):
    """era-contracts PR 2760: 109,268 B; calldata 1,739,156 fixes 108,507 non-zero and 761 zero bytes."""

    s = call_shape(zero=761, nonzero=108_507)

    def test_calldata_cost_matches_pr(self):
        self.assertEqual(t.STANDARD_TOKEN_COST * self.s.tokens, 1_739_156)

    def test_split_and_floor(self):
        sp = t.split("prague", self.s, 3_569_921 + 1_739_156 + 21_000)
        self.assertFalse(sp.floor_binds)
        self.assertEqual(sp.execution, 3_569_921)
        self.assertEqual(sp.floor, 4_368_890)

    def test_glamsterdam_projection_floor_binds(self):
        sp = t.split("prague", self.s, 5_330_077)
        p = t.project(sp, self.s, "glamsterdam")
        self.assertEqual(p.floor, 15_000 + 64 * 109_268)
        self.assertEqual(p.gas_used_min, 7_008_152)
        self.assertTrue(p.floor_binds)


class Consistency(unittest.TestCase):
    def test_receipt_below_floor_is_refused(self):
        with self.assertRaises(t.InconsistentReceipt):
            t.split("prague", call_shape(nonzero=1_000), 60_999)

    def test_rule_table(self):
        self.assertEqual(t.rule_at(11155111, 1791294816), "glamsterdam")
        self.assertEqual(t.rule_at(11155111, 1791294815), "prague")
        self.assertEqual(t.rule_at(560048, 1797361943), "prague")
        self.assertEqual(t.rule_at(1, 1746612310), "istanbul")


class SavedReceipts(unittest.TestCase):
    """Every saved receipt replays offline and matches the expected split pinned in expected.json."""

    def test_saved(self):
        path = os.path.join(FIXTURES, "expected.json")
        if not os.path.exists(path):
            self.skipTest("no saved receipts yet")
        with open(path) as f:
            expected = json.load(f)
        self.assertGreater(len(expected), 0)
        for row in expected:
            rpc = t.Rpc(None, None, os.path.join(FIXTURES, row["dir"]))
            got = t.analyse(rpc, row["hash"], "glamsterdam")
            for key, want in row["expect"].items():
                section, field = key.split(".") if "." in key else (None, key)
                value = got[section][field] if section else got[field]
                self.assertEqual(value, want, f"{row['hash']} {key}")


if __name__ == "__main__":
    unittest.main()
