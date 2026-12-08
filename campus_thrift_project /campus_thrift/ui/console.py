"""Console menus (presentation layer). Talks only to CampusController and shows plain dicts."""
from ..domain.enums import Category, ItemStatus, ItemType
from ..domain.errors import ValidationError


class ConsoleApp:
    def __init__(self, controller, input_fn=input, print_fn=print):
        self._c = controller
        self._input = input_fn
        self._print = print_fn

    # ---- small helpers -------------------------------------------------------
    def _say(self, text=""):
        self._print(text)

    def _ask(self, label, required=True):
        while True:
            value = self._input(f"{label}: ").strip()
            if value or not required:
                return value
            self._say(f"{label} is required.")

    def _ask_category(self, allow_any=False):
        categories = list(Category)
        for number, category in enumerate(categories, 1):
            self._say(f"  {number}. {category.value}")
        while True:
            choice = self._input("Category number" + (" (Enter for any)" if allow_any else "") + ": ").strip()
            if allow_any and not choice:
                return None
            if choice.isdigit() and 1 <= int(choice) <= len(categories):
                return categories[int(choice) - 1].value
            self._say("Choose a category from the list.")

    def _safe(self, action):
        try:
            action()
        except ValidationError as error:
            self._say(f"! {error}")

    def _show_items(self, items, empty="Nothing to show."):
        if not items:
            self._say(empty)
        for item in items:
            self._say(f"  {item['item_id']}  {item['details']}")

    def _show_requests(self, requests, empty="Nothing to show."):
        if not requests:
            self._say(empty)
        for r in requests:
            meetup = f" | meet {r['meetup_place']} {r['meetup_time']}" if r["meetup_place"] else ""
            self._say(f"  {r['request_id']}  {r['request_type']} for '{r['item_title']}' "
                      f"[{r['status']}]{meetup}")

    # ---- top level -------------------------------------------------------------
    def run(self):
        self._say("Campus Thrift & Lost-and-Found")
        while True:
            self._say("\nStart menu: 1. Register   2. Log in   0. Exit")
            choice = self._input("> ").strip()
            if choice == "1":
                self._safe(self._register)
            elif choice == "2":
                self._safe(self._login)
            elif choice == "0":
                self._say("Goodbye.")
                return

    def _register(self):
        name = self._ask("Name")
        email = self._ask("Campus email")
        password = self._ask("Password (8+ characters)")
        self._c.register(name, email, password)
        self._say("Account created. Please log in.")

    def _login(self):
        user = self._c.login(self._ask("Email"), self._ask("Password"))
        if user["role"] == "ADMIN":
            self._admin_menu()
        else:
            self._student_menu(user)

    # ---- student menu ------------------------------------------------------------
    def _student_menu(self, user):
        actions = {
            "1": self._report_lost, "2": self._post_found, "3": self._create_listing,
            "4": self._search, "5": self._my_posts, "6": self._my_requests,
            "7": self._requests_for_my_items, "8": self._notifications,
        }
        while True:
            unread = self._c.unread_count()
            self._say(f"\nStudent menu - {user['name']}")
            self._say("1. Report lost item        5. My posts (edit, close, remove)")
            self._say("2. Post found item         6. My requests (view, cancel)")
            self._say("3. Create secondhand listing   7. Requests for my items")
            self._say(f"4. Search items           8. Notifications ({unread} unread)")
            self._say("0. Log out")
            choice = self._input("> ").strip()
            if choice == "0":
                self._c.logout()
                return
            if choice in actions:
                self._safe(actions[choice])

    def _item_fields(self, found_or_lost):
        title = self._ask("Title")
        category = self._ask_category()
        description = self._ask("Description", required=False)
        keywords = self._ask("Keywords (comma-separated)", required=False)
        location = self._ask(f"Location where it was {found_or_lost}")
        event_date = self._ask("Date (YYYY-MM-DD)", required=False) or None
        return title, category, description, keywords, location, event_date

    def _report_lost(self):
        result = self._c.report_lost_item(*self._item_fields("lost"))
        self._say(f"Lost report saved: {result['item']['item_id']}")
        if result["matches"]:
            self._say("Possible matches:")
            for match in result["matches"]:
                self._say(f"  {match['item_id']} (score {match['score']})  {match['details']}")
        else:
            self._say("No matches found.")

    def _post_found(self):
        result = self._c.post_found_item(*self._item_fields("found"))
        self._say(f"Found item posted: {result['item']['item_id']}")
        if result["owners_notified"]:
            self._say(f"{result['owners_notified']} owner(s) of similar lost reports were notified.")

    def _create_listing(self):
        title = self._ask("Title")
        category = self._ask_category()
        condition = self._ask("Condition (e.g. New, Good, Fair)")
        price = self._ask("Price")
        description = self._ask("Description", required=False)
        keywords = self._ask("Keywords (comma-separated)", required=False)
        location = self._ask("Pickup location")
        item = self._c.create_listing(title, category, condition, price, description, keywords, location)
        self._say(f"Listing created: {item['item_id']}")

    def _search(self):
        keyword = self._ask("Keyword (Enter to skip)", required=False)
        category = self._ask_category(allow_any=True)
        location = self._ask("Location (Enter to skip)", required=False)
        item_type = self._ask("Type: LOST, FOUND, SECONDHAND (Enter for all)", required=False)
        status = self._ask("Status filter (Enter for all)", required=False)
        results = self._c.search(keyword, category, location, item_type or None, status or None)
        self._show_items(results, "No items match your search.")

    def _my_posts(self):
        self._show_items(self._c.my_posts(), "You have no posts.")
        action = self._input("(e)dit title, (c)lose lost report, (r)emove, Enter to go back: ").strip().lower()
        if action == "e":
            item_id = self._ask("Item id")
            self._c.edit_item(item_id, title=self._ask("New title"))
            self._say("Updated.")
        elif action == "c":
            self._c.close_item(self._ask("Item id"))
            self._say("Closed.")
        elif action == "r":
            self._c.remove_item(self._ask("Item id"))
            self._say("Removed.")

    def _my_requests(self):
        self._show_requests(self._c.my_requests(), "You have no requests.")
        if self._input("Cancel a request? (y/N): ").strip().lower() == "y":
            self._c.cancel_request(self._ask("Request id"))
            self._say("Cancelled.")

    def _requests_for_my_items(self):
        self._show_requests(self._c.requests_for_my_items(), "No requests for your items.")
        action = self._input("(a)ccept, (r)eject, (m)ark completed, (c)ancel, Enter to go back: ").strip().lower()
        if action == "a":
            request_id = self._ask("Request id")
            self._c.accept_request(request_id, self._ask("Meetup place"), self._ask("Meetup time"))
            self._say("Accepted. Other pending requests for the item were rejected.")
        elif action == "r":
            self._c.reject_request(self._ask("Request id"))
            self._say("Rejected.")
        elif action == "m":
            self._c.complete_request(self._ask("Request id"))
            self._say("Marked as completed.")
        elif action == "c":
            self._c.cancel_request(self._ask("Request id"))
            self._say("Cancelled.")

    def _notifications(self):
        notes = self._c.notifications()
        if not notes:
            self._say("No notifications.")
        for note in notes:
            mark = " " if note["is_read"] else "*"
            self._say(f" {mark} {note['created_at'][:16]}  {note['message']}")
            if not note["is_read"]:
                self._c.mark_notification_read(note["notification_id"])

    # ---- admin menu ----------------------------------------------------------------
    def _admin_menu(self):
        while True:
            self._say("\nAdmin menu")
            self._say("1. View accounts and deactivate   4. Active found items report")
            self._say("2. View posts and remove          5. Active for-sale items report")
            self._say("3. Active lost items report       0. Log out")
            choice = self._input("> ").strip()
            if choice == "0":
                self._c.logout()
                return
            if choice == "1":
                self._safe(self._admin_accounts)
            elif choice == "2":
                self._safe(self._admin_posts)
            elif choice in ("3", "4", "5"):
                self._safe(lambda: self._say(self._c.report({"3": "lost", "4": "found", "5": "listing"}[choice])))

    def _admin_accounts(self):
        for user in self._c.admin_accounts():
            self._say(f"  {user['user_id']}  {user['name']} <{user['email']}> {user['role']} {user['status']}")
        user_id = self._input("User id to deactivate (Enter to go back): ").strip()
        if user_id:
            self._c.admin_deactivate(user_id)
            self._say("Account deactivated.")

    def _admin_posts(self):
        self._show_items(self._c.admin_posts(), "No posts.")
        item_id = self._input("Item id to remove (Enter to go back): ").strip()
        if item_id:
            self._c.admin_remove_item(item_id)
            self._say("Post removed.")
