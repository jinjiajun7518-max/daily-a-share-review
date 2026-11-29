import unittest
from unittest.mock import patch
from datetime import date
from scripts.collect import pool

class Response:
    def __init__(self, rows, qdate, tc=None, rc=0):
        self.obj={"rc":rc,"data":{"qdate":qdate,"pool":rows,"tc":len(rows) if tc is None else tc}}
    def raise_for_status(self): pass
    def json(self): return self.obj

class DataValidationTests(unittest.TestCase):
    def test_pool_rejects_wrong_date(self):
        response=Response([{"c":"002242","lbc":2}], "20261127")
        with patch("requests.get",return_value=response):
            with self.assertRaisesRegex(ValueError,"日期"):
                pool(date(2026,11,26),"closed")

    def test_pool_rejects_duplicate_code(self):
        response=Response([{"c":"002242","lbc":2},{"c":"002242","lbc":3}],"20261127")
        with patch("requests.get",return_value=response):
            with self.assertRaisesRegex(ValueError,"代码"):
                pool(date(2026,11,27),"closed")

    def test_pool_rejects_missing_rows(self):
        response=Response([{"c":"002242","lbc":2}],"20261127",tc=2)
        with patch("requests.get",return_value=response):
            with self.assertRaisesRegex(ValueError,"数量"):
                pool(date(2026,11,27),"closed")

    def test_pool_happy_path(self):
        response=Response([{"c":"002242","n":"九阳股份","lbc":2,"fbt":"092500"}],"20261127")
        with patch("requests.get",return_value=response):
            rows=pool(date(2026,11,27),"closed")
        self.assertEqual(rows[0]["code"],"002242")
        self.assertEqual(rows[0]["boards"],2)

if __name__=="__main__":
    unittest.main()
