import unittest

from finance_api_regression import run_tests


class FinanceRegressionTests(unittest.TestCase):
    def test_complete_finance_workflow(self):
        run_tests()


if __name__ == "__main__":
    unittest.main()
