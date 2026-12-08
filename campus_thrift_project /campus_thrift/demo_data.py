"""Demo data so the app has something to show. Safe to call more than once."""
from .domain.errors import ValidationError

ADMIN = ("Admin", "admin@sfbu.edu", "admin12345")
STUDENTS = [
    ("Ama Mensah", "ama@sfbu.edu", "password123"),
    ("Kofi Boateng", "kofi@sfbu.edu", "password123"),
    ("Lena Ortiz", "lena@sfbu.edu", "password123"),
    ("Raj Patel", "raj@sfbu.edu", "password123"),
]


def seed_demo(controller):
    """Create the demo accounts, posts, and requests. Does nothing if they already exist."""
    try:
        controller.create_admin(*ADMIN)
    except ValidationError:
        return False            # already seeded
    for name, email, password in STUDENTS:
        controller.register(name, email, password)

    def as_user(email, password="password123"):
        controller.logout()
        controller.login(email, password)

    as_user("kofi@sfbu.edu")
    controller.report_lost_item("Black leather wallet", "ID and cards",
                                "Black wallet with a student ID inside", "wallet, black, id",
                                "Library", "2026-11-18")
    as_user("lena@sfbu.edu")
    controller.report_lost_item("TI-84 calculator", "Electronics", "Graphing calculator, name on back",
                                "calculator, ti-84", "Science Building", "2026-11-17")
    as_user("ama@sfbu.edu")
    wallet = controller.post_found_item("Black wallet", "ID and cards", "Found near the front desk",
                                        "wallet, black", "Library", "2026-11-19")["item"]
    controller.post_found_item("Blue water bottle", "Bags and bottles", "Steel bottle with stickers",
                               "bottle, blue", "Gym", "2026-11-16")
    controller.create_listing("Mini fridge", "Furniture", "Good", 60, "Works well, 2 years old",
                              "fridge, dorm", "Dorm A", "2026-11-15")
    as_user("raj@sfbu.edu")
    textbook = controller.create_listing("Calculus textbook (9th ed.)", "Textbooks", "Like new", 25,
                                         "No highlighting", "calculus, math, textbook", "Library")
    controller.create_listing("Desk lamp", "Furniture", "Fair", 8, "", "lamp, desk", "Dorm B")
    controller.post_found_item("Calculator", "Electronics", "Graphing calculator on a bench",
                               "calculator, ti-84", "Science Building", "2026-11-19")
    as_user("kofi@sfbu.edu")
    controller.submit_claim(wallet["item_id"], "It has my student ID with my name")
    as_user("lena@sfbu.edu")
    purchase = controller.submit_purchase(textbook["item_id"])
    as_user("raj@sfbu.edu")
    controller.accept_request(purchase["request_id"], "Library entrance", "2026-11-24 14:00")
    controller.logout()
    return True
