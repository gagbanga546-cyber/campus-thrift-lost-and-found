"""Run with:  python -m campus_thrift [--demo] [--db campus.db]"""
import argparse

from . import config
from .controller import CampusController
from .demo_data import seed_demo
from .repositories.database import Database
from .ui.console import ConsoleApp


def main():
    parser = argparse.ArgumentParser(description="Campus Thrift & Lost-and-Found System")
    parser.add_argument("--db", default=config.DB_PATH, help="SQLite file (default: campus.db)")
    parser.add_argument("--demo", action="store_true", help="load demo accounts and posts first")
    args = parser.parse_args()
    controller = CampusController(Database(args.db))
    if args.demo and seed_demo(controller):
        print("Demo data loaded. Log in with ama@sfbu.edu / password123 or admin@sfbu.edu / admin12345.")
    ConsoleApp(controller).run()


if __name__ == "__main__":
    main()
