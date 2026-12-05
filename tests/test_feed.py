import os
import sys
import unittest

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from feed import (  # noqa: E402
    escape_sexpr,
    parse_attributes,
    parse_base_price,
    row_description,
    synthesize_description,
    validate_feed,
)


class PriceTests(unittest.TestCase):
    def test_current_tiered_price(self):
        self.assertEqual(parse_base_price("1-49:0.0887,50-149:0.0707,6000-:0.0451"), 0.0887)

    def test_legacy_json_price(self):
        self.assertEqual(parse_base_price('[{"qFrom": 1, "qTo": 9, "price": 0.0042}]'), 0.0042)

    def test_unparseable_price(self):
        for value in (None, float("nan"), "", "[]", "n/a", "1-49:"):
            self.assertIsNone(parse_base_price(value), value)


class AttributeTests(unittest.TestCase):
    def test_current_attributes_column(self):
        self.assertEqual(parse_attributes('{"Resistance":"2kΩ","Type":"-"}'), {"Resistance": "2kΩ"})

    def test_legacy_extra_column(self):
        self.assertEqual(parse_attributes('{"attributes":{"Voltage Rated":"50V"},"x":1}'), {"Voltage Rated": "50V"})

    def test_garbage(self):
        self.assertEqual(parse_attributes("not json"), {})
        self.assertEqual(parse_attributes(float("nan")), {})


class DescriptionTests(unittest.TestCase):
    def test_synthesized_like_jlcpcb(self):
        attributes = {"Number": "1 NPN", "Collector - Emitter Voltage VCEO": "45V"}
        self.assertEqual(
            synthesize_description(attributes, "SOT-223", "Bipolar (BJT)", 1), "1 NPN 45V SOT-223 Bipolar (BJT) ROHS"
        )

    def test_existing_description_wins(self):
        row = {"description": "Zener 5.1V", "attributes": '{"a":"b"}', "package": "SOD-123"}
        self.assertEqual(row_description(row), "Zener 5.1V")

    def test_empty_description_is_rebuilt_with_classifier_keywords(self):
        row = {
            "description": float("nan"),
            "attributes": '{"Polarity":"Bidirectional","Type":"ESD"}',
            "package": "DFN1006-2L",
            "subcategory": "ESD And Surge Protection (TVS/ESD)",
            "rohs": 1,
        }
        self.assertIn("Bidirectional", row_description(row))
        self.assertIn("TVS", row_description(row))


class FeedValidationTests(unittest.TestCase):
    def frame(self, rows, **overrides):
        base = {
            "lcsc": 1,
            "category": "Resistors",
            "subcategory": "Chip Resistor - Surface Mount",
            "package": "0402",
            "joints": 2,
            "stock": 100,
            "price": "1-9:0.001",
            "attributes": "{}",
        }
        base.update(overrides)
        return pd.DataFrame([dict(base, lcsc=i) for i in range(rows)])

    def test_rejects_tiny_feed(self):
        self.assertTrue(any("rows" in p for p in validate_feed(self.frame(10))))

    def test_rejects_unparseable_prices(self):
        df = pd.concat(
            [self.frame(300), self.frame(300, category="Capacitors"), self.frame(300, category="Diodes", price="??")]
        )
        self.assertTrue(any("price" in p for p in validate_feed(df)))

    def test_accepts_healthy_feed(self):
        df = pd.concat(
            [self.frame(300), self.frame(300, category="Capacitors"), self.frame(300, category="Diodes")]
        )
        self.assertEqual(validate_feed(df), [])


class EscapeTests(unittest.TestCase):
    def test_quotes_and_backslashes(self):
        self.assertEqual(escape_sexpr('1/4" \\ x'), '1/4\\" \\\\ x')
        self.assertEqual(escape_sexpr(12), "12")


if __name__ == "__main__":
    unittest.main()
