import unittest
from validators import department_payload, worker_payload


def valid_form():
    return {
        "factory_id": "1", "worker_code": " w001 ", "full_name": " Demo Worker ",
        "phone": "01700000000", "email": "demo@example.com", "joining_date": "2026-11-15",
        "department_id": "2", "designation_id": "3", "employment_status": "ACTIVE",
    }


class FormValidationTests(unittest.TestCase):
    def test_valid_worker(self):
        data, errors = worker_payload(valid_form())
        self.assertEqual(errors, [])
        self.assertEqual(data["worker_code"], "W001")
        self.assertEqual(data["full_name"], "Demo Worker")
        self.assertEqual(data["factory_id"], 1)

    def test_missing_name(self):
        form = valid_form()
        form["full_name"] = ""
        self.assertTrue(worker_payload(form)[1])

    def test_invalid_date(self):
        form = valid_form()
        form["joining_date"] = "2026-02-31"
        self.assertTrue(worker_payload(form)[1])

    def test_invalid_key(self):
        form = valid_form()
        form["department_id"] = "ABC"
        self.assertTrue(worker_payload(form)[1])

    def test_invalid_status(self):
        form = valid_form()
        form["employment_status"] = "UNAUTHORIZED"
        self.assertTrue(worker_payload(form)[1])

    def test_department_form(self):
        data, errors = department_payload({"factory_id": "1", "department_name": " Finishing "})
        self.assertEqual(errors, [])
        self.assertEqual(data["department_name"], "Finishing")


if __name__ == "__main__":
    unittest.main()
