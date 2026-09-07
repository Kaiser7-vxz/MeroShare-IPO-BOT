import unittest
from Bot.app.models import Account


class TestModels(unittest.TestCase):
    def test_account_masking(self):
        acc = Account.from_dict({
            "name": "John Doe",
            "dp": "GLOBAL IME CAPITAL LIMITED",
            "username": "12345678",
            "password": "secret_password",
            "crn": "98765432",
            "pin": "1234",
            "kitta": 10
        })

        self.assertEqual(acc.masked_crn(), "****5432")
        self.assertEqual(acc.masked_username(), "12******")
        repr_str = repr(acc)
        self.assertNotIn("secret_password", repr_str)
        self.assertNotIn("1234", repr_str)
        self.assertIn("John Doe", repr_str)


if __name__ == "__main__":
    unittest.main()
