import os
import tempfile
import unittest

from campus_thrift import config
config.PBKDF2_ITERATIONS = 1000          # keep the tests fast

from campus_thrift.controller import CampusController
from campus_thrift.demo_data import seed_demo
from campus_thrift.domain.errors import ValidationError
from campus_thrift.repositories.database import Database
from campus_thrift.ui.console import ConsoleApp

PW = "password123"


def make():
    c = CampusController(Database())
    c.create_admin("Admin", "admin@sfbu.edu", "admin12345")
    for name in ("ama", "kofi", "lena"):
        c.register(name.title(), f"{name}@sfbu.edu", PW)
    return c


def as_user(c, name):
    c.logout()
    c.login(f"{name}@sfbu.edu", PW)


class AccountTests(unittest.TestCase):
    def test_registration_rules(self):
        c = CampusController(Database())
        with self.assertRaisesRegex(ValidationError, "campus email"):
            c.register("X", "x@gmail.com", PW)
        with self.assertRaisesRegex(ValidationError, "at least 8"):
            c.register("X", "x@sfbu.edu", "short")
        with self.assertRaisesRegex(ValidationError, "Name is required"):
            c.register("", "x@sfbu.edu", PW)
        c.register("X", "x@sfbu.edu", PW)
        with self.assertRaisesRegex(ValidationError, "already exists"):
            c.register("X2", "X@SFBU.EDU", PW)

    def test_login_and_deactivation(self):
        c = make()
        with self.assertRaisesRegex(ValidationError, "Invalid email or password"):
            c.login("ama@sfbu.edu", "wrong-password")
        with self.assertRaisesRegex(ValidationError, "Please log in first"):
            c.search("x")
        as_user(c, "ama")
        self.assertEqual(c.current_user()["name"], "Ama")
        c.logout()
        c.login("admin@sfbu.edu", "admin12345")
        ama_id = [u for u in c.admin_accounts() if u["email"] == "ama@sfbu.edu"][0]["user_id"]
        c.admin_deactivate(ama_id)
        with self.assertRaisesRegex(ValidationError, "deactivated"):
            c.login("ama@sfbu.edu", PW)

    def test_students_cannot_use_admin_functions(self):
        c = make()
        as_user(c, "ama")
        with self.assertRaisesRegex(ValidationError, "Admin access required"):
            c.admin_accounts()


class ItemTests(unittest.TestCase):
    def setUp(self):
        self.c = make()
        as_user(self.c, "ama")

    def test_validation(self):
        with self.assertRaisesRegex(ValidationError, "not in the future"):
            self.c.report_lost_item("Keys", "Keys", "", "", "Gym", "2999-01-01")
        with self.assertRaisesRegex(ValidationError, "category from the list"):
            self.c.post_found_item("Keys", "Nonsense", "", "", "Gym", None)
        with self.assertRaisesRegex(ValidationError, "Title is required"):
            self.c.post_found_item("", "Keys", "", "", "Gym", None)
        with self.assertRaisesRegex(ValidationError, "0 or more"):
            self.c.create_listing("Lamp", "Furniture", "Good", -5, location="Dorm")
        with self.assertRaisesRegex(ValidationError, "0 or more"):
            self.c.create_listing("Lamp", "Furniture", "Good", "abc", location="Dorm")

    def test_ids_are_only_used_by_saved_items(self):
        with self.assertRaises(ValidationError):
            self.c.post_found_item("", "Keys", "", "", "Gym", None)
        item = self.c.post_found_item("Keys", "Keys", "", "", "Gym", None)["item"]
        self.assertEqual(item["item_id"], "FND-0001")

    def test_lost_report_can_be_closed_and_removed(self):
        lost = self.c.report_lost_item("Scarf", "Clothing", "", "scarf", "Cafe", None)["item"]
        self.assertEqual(self.c.close_item(lost["item_id"])["status"], "Closed")
        self.assertEqual(self.c.remove_item(lost["item_id"])["status"], "Removed")
        with self.assertRaisesRegex(ValidationError, "cannot be changed"):
            self.c.remove_item(lost["item_id"])

    def test_only_owner_can_change_post(self):
        item = self.c.post_found_item("Keys", "Keys", "", "", "Gym", None)["item"]
        as_user(self.c, "kofi")
        with self.assertRaisesRegex(ValidationError, "only change your own"):
            self.c.remove_item(item["item_id"])

    def test_edit_item(self):
        item = self.c.create_listing("Lamp", "Furniture", "Good", 10, location="Dorm")
        updated = self.c.edit_item(item["item_id"], title="Desk lamp", price=12)
        self.assertEqual((updated["title"], updated["price"]), ("Desk lamp", 12.0))
        with self.assertRaises(ValidationError):
            self.c.edit_item(item["item_id"], title="Bad", price=-1)
        self.assertEqual(self.c.my_posts()[0]["title"], "Desk lamp")   # nothing half-changed


class SearchAndMatchingTests(unittest.TestCase):
    def setUp(self):
        self.c = make()
        as_user(self.c, "ama")
        self.found = self.c.post_found_item("Black wallet", "ID and cards", "near desk",
                                            "wallet, black", "Library", None)["item"]
        self.c.post_found_item("Water bottle", "Bags and bottles", "", "bottle", "Gym", None)
        self.c.create_listing("Calculus book", "Textbooks", "Good", 20, "like new", "math", "Library")

    def test_search_filters_and_removed_items_hidden(self):
        self.assertEqual(len(self.c.search("wallet")), 1)
        self.assertEqual(len(self.c.search(location="library")), 2)
        self.assertEqual(len(self.c.search(category="Textbooks")), 1)
        self.assertEqual(len(self.c.search(item_type="FOUND")), 2)
        self.assertEqual(self.c.search("zzz"), [])
        self.c.remove_item(self.found["item_id"])
        self.assertEqual(self.c.search("wallet"), [])

    def test_matching_scores_and_reverse_notification(self):
        as_user(self.c, "kofi")
        result = self.c.report_lost_item("My wallet", "ID and cards", "", "wallet, black",
                                         "Library", None)
        self.assertEqual(len(result["matches"]), 1)
        self.assertEqual(result["matches"][0]["score"], 1 + 2 * 2 + 3)    # category + 2 keywords + location
        as_user(self.c, "lena")
        self.c.post_found_item("Another wallet", "ID and cards", "", "wallet", "Cafe", None)
        as_user(self.c, "kofi")
        self.assertEqual(self.c.unread_count(), 1)

    def test_matching_returns_at_most_ten(self):
        for i in range(12):
            self.c.post_found_item(f"Phone {i}", "Electronics", "", "phone", "Hall", None)
        as_user(self.c, "kofi")
        result = self.c.report_lost_item("Phone", "Electronics", "", "phone", "Hall", None)
        self.assertEqual(len(result["matches"]), 10)


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.c = make()
        as_user(self.c, "ama")
        self.found = self.c.post_found_item("Black wallet", "ID and cards", "", "wallet", "Library", None)["item"]
        self.fid = self.found["item_id"]

    def status(self, item_id):
        return [i for i in self.c.my_posts() if i["item_id"] == item_id][0]["status"]

    def test_claim_rules(self):
        with self.assertRaisesRegex(ValidationError, "your own item"):
            self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "kofi")
        with self.assertRaisesRegex(ValidationError, "Proof of ownership is required"):
            self.c.submit_claim(self.fid, "  ")
        with self.assertRaisesRegex(ValidationError, "Item not found"):
            self.c.submit_claim("FND-9999", "proof")
        req = self.c.submit_claim(self.fid, "My ID is inside")
        self.assertEqual((req["status"], req["request_type"]), ("Pending", "CLAIM"))
        as_user(self.c, "ama")
        self.assertEqual(self.c.unread_count(), 1)

    def test_accept_reserves_item_and_rejects_others(self):
        as_user(self.c, "kofi")
        r1 = self.c.submit_claim(self.fid, "proof 1")
        as_user(self.c, "lena")
        r2 = self.c.submit_claim(self.fid, "proof 2")
        as_user(self.c, "ama")
        accepted = self.c.accept_request(r1["request_id"], "Library", "Nov 24 2pm")
        self.assertEqual(accepted["status"], "Accepted")
        self.assertEqual(self.status(self.fid), "Reserved")
        statuses = {r["request_id"]: r["status"] for r in self.c.requests_for_my_items()}
        self.assertEqual(statuses[r2["request_id"]], "Rejected")
        as_user(self.c, "lena")
        with self.assertRaisesRegex(ValidationError, "not available for requests"):
            self.c.submit_claim(self.fid, "late")
        self.assertEqual(self.c.unread_count(), 1)          # lena was told her claim was rejected

    def test_accept_needs_poster_and_meetup_and_rolls_back(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        with self.assertRaisesRegex(ValidationError, "Only the poster"):
            self.c.accept_request(req["request_id"], "Library", "2pm")
        as_user(self.c, "ama")
        with self.assertRaisesRegex(ValidationError, "Meetup place and time are required"):
            self.c.accept_request(req["request_id"], "", "")
        self.assertEqual(self.status(self.fid), "Available")
        self.assertEqual(self.c.requests_for_my_items()[0]["status"], "Pending")

    def test_complete_flow_and_final_states(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "ama")
        with self.assertRaisesRegex(ValidationError, "cannot change from Pending to Completed"):
            self.c.complete_request(req["request_id"])
        self.c.accept_request(req["request_id"], "Library", "2pm")
        self.assertEqual(self.c.complete_request(req["request_id"])["status"], "Completed")
        self.assertEqual(self.status(self.fid), "Claimed")
        with self.assertRaisesRegex(ValidationError, "only cancel an accepted"):
            self.c.cancel_request(req["request_id"])        # the poster cannot cancel a finished request
        as_user(self.c, "kofi")
        with self.assertRaisesRegex(ValidationError, "cannot change from Completed to Cancelled"):
            self.c.cancel_request(req["request_id"])        # completed is a final state
        self.assertEqual(self.c.unread_count(), 2)          # accepted + completed

    def test_cancel_accepted_returns_item_to_available(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "ama")
        self.c.accept_request(req["request_id"], "Library", "2pm")
        with self.assertRaisesRegex(ValidationError, "Cancel the accepted request first"):
            self.c.remove_item(self.fid)
        with self.assertRaisesRegex(ValidationError, "Cancel the accepted request first"):
            self.c.edit_item(self.fid, title="New")
        self.c.cancel_request(req["request_id"])
        self.assertEqual(self.status(self.fid), "Available")

    def test_requester_can_withdraw_pending_but_poster_cannot_cancel_pending(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "ama")
        with self.assertRaisesRegex(ValidationError, "only cancel an accepted"):
            self.c.cancel_request(req["request_id"])
        as_user(self.c, "kofi")
        self.assertEqual(self.c.cancel_request(req["request_id"])["status"], "Cancelled")

    def test_purchase_flow_marks_item_sold(self):
        item = self.c.create_listing("Fridge", "Furniture", "Good", 50, location="Dorm")
        as_user(self.c, "lena")
        with self.assertRaisesRegex(ValidationError, "not available for requests"):
            self.c.submit_purchase(self.fid)               # a found item cannot be bought
        req = self.c.submit_purchase(item["item_id"])
        as_user(self.c, "ama")
        self.c.accept_request(req["request_id"], "Dorm lobby", "5pm")
        self.c.complete_request(req["request_id"])
        self.assertEqual(self.status(item["item_id"]), "Sold")

    def test_lost_items_cannot_receive_requests(self):
        as_user(self.c, "kofi")
        lost = self.c.report_lost_item("Hat", "Clothing", "", "hat", "Cafe", None)["item"]
        as_user(self.c, "lena")
        with self.assertRaisesRegex(ValidationError, "not available for requests"):
            self.c.submit_claim(lost["item_id"], "mine")

    def test_removing_item_cancels_open_requests(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "ama")
        self.c.remove_item(self.fid)
        as_user(self.c, "kofi")
        self.assertEqual(self.c.my_requests()[0]["status"], "Cancelled")
        self.assertEqual(self.c.unread_count(), 1)

    def test_admin_can_remove_reserved_item(self):
        as_user(self.c, "kofi")
        req = self.c.submit_claim(self.fid, "proof")
        as_user(self.c, "ama")
        self.c.accept_request(req["request_id"], "Library", "2pm")
        self.c.logout()
        self.c.login("admin@sfbu.edu", "admin12345")
        self.assertEqual(self.c.admin_remove_item(self.fid)["status"], "Removed")
        as_user(self.c, "kofi")
        self.assertEqual(self.c.my_requests()[0]["status"], "Cancelled")


class ReportAndPersistenceTests(unittest.TestCase):
    def test_reports(self):
        c = CampusController(Database())
        seed_demo(c)
        c.login("admin@sfbu.edu", "admin12345")
        self.assertIn("Active lost items", c.report("lost"))
        self.assertIn("Total: 2", c.report("lost"))
        self.assertIn("Calculus textbook", c.report("listing"))

    def test_data_survives_restart(self):
        path = os.path.join(tempfile.mkdtemp(), "campus.db")
        first = Database(path)
        c = CampusController(first)
        c.register("Ama", "ama@sfbu.edu", PW)
        c.login("ama@sfbu.edu", PW)
        c.post_found_item("Keys", "Keys", "", "keys", "Gym", None)
        first.close()
        again = CampusController(Database(path))
        again.login("ama@sfbu.edu", PW)
        self.assertEqual(again.my_posts()[0]["title"], "Keys")
        self.assertEqual(again.post_found_item("Phone", "Electronics", "", "", "Gym", None)["item"]["item_id"],
                         "FND-0002")


class ConsoleSmokeTest(unittest.TestCase):
    def test_scripted_session(self):
        c = CampusController(Database())
        seed_demo(c)
        script = iter([
            "2", "kofi@sfbu.edu", "password123",        # log in
            "1", "Black wallet", "4", "", "wallet", "Library", "",   # report lost item (category 4 = ID and cards)
            "4", "wallet", "", "", "", "",               # search
            "8",                                         # notifications
            "0",                                         # log out
            "0",                                         # exit
        ])
        output = []
        ConsoleApp(c, input_fn=lambda prompt="": next(script), print_fn=output.append).run()
        text = "\n".join(output)
        self.assertIn("Lost report saved", text)
        self.assertIn("Possible matches", text)
        self.assertIn("Goodbye.", text)


if __name__ == "__main__":
    unittest.main()
