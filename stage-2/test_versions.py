import unittest
from versions import parse


class VersionTests(unittest.TestCase):
    def test_orders_and_semantic_identity(self):
        ordered = {
            "plain": ["0.0.0", "1.9.0", "1.10.0", "999999999.0.0"],
            "wren": ["1.0.0-A", "1.0.0-a", "1.0.0-z", "1.0.0-0", "1.0.0-1", "1.0.0-1.a", "1.0.0"],
            "heron": ["2.dev0", "2a0", "2b0", "2rc0", "2", "2.post0", "2.post1", "1!0"],
            "crane": ["1~~", "1~", "1", "1A", "1Z", "1a", "1.", "1+", "2:0"]}
        for eco, values in ordered.items():
            for left, right in zip(values, values[1:]):
                self.assertLess(parse(eco, left), parse(eco, right), (eco, left, right))
        for eco, left, right in [("wren", "1.2.3-rc.2+001", "1.2.3-rc.2+different"),
                                 ("heron", "0!2", "2.0.0.0.0"),
                                 ("crane", "01.002", "0:1.2-000"),
                                 ("crane", "1a", "1a0-00")]:
            a, b = parse(eco, left), parse(eco, right)
            self.assertEqual(a, b)
            self.assertFalse(a < b or b < a)
            self.assertEqual(hash(a), hash(b))

    def test_invalid_text(self):
        invalid = {"plain": ["1.2", "01.2.3", "1.2.3\n"],
            "wren": ["1.0.0-01", "1.0.0-1000000000", "1.0.0+", "1.0.0-a..b", "1.0.0_1"],
            "heron": ["1.2.3.4.5.6", "01!2", "2rc01", "2a1.post1", "2.0RC1", "2."],
            "crane": ["a1", "01:2", "1-", "1-2-3", "1_2", "1000000000", "1-0000000000"]}
        for eco, texts in invalid.items():
            for text in texts + ["1" * 65]:
                with self.assertRaises(ValueError, msg=(eco, text)):
                    parse(eco, text)
