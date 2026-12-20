import unittest
from nuclear_value_chain import aggregate

DATA = b"MSN,YYYYMM,Value,Unit\nNUETPUS,202401,60000,Million Kilowatthours\nNUETPUS,202501,72000,Million Kilowatthours\nELETPUS,202501,360000,Million Kilowatthours\nNUETPUS,202513,999999,Million Kilowatthours\n"

class EiaTest(unittest.TestCase):
    def test_units_and_year_over_year(self):
        self.assertEqual(aggregate(DATA, 12), [{"month":"2025-01","nuclear_twh":72.0,
                          "total_twh":360.0,"nuclear_share_pct":20.0,"nuclear_yoy_pct":20.0}])

    def test_reject_schema(self):
        with self.assertRaisesRegex(ValueError,"expected columns"):
            aggregate(b"other\nrow",12)

    def test_reject_unjoinable(self):
        with self.assertRaisesRegex(ValueError,"No joined"):
            aggregate(DATA.replace(b"ELETPUS",b"OTHER"),12)
