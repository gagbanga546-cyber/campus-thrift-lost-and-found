Campus Thrift & Lost-and-Found System

A single campus platform where students can report lost items, post found items, and buy or sell secondhand goods. Built as a menu-driven Python console application with SQLite storage for the Object Oriented Design and Analysis course.

Overview

On most campuses, lost-item reports are scattered across group chats, and students selling textbooks or furniture have no trusted place to post them. This project brings both needs into one system:

Lost and found: students report lost items, post found items, and receive suggested matches.
Secondhand marketplace: students list items for sale (or for free) and receive purchase requests.
Request tracking: claims and purchases move through a clear lifecycle from Pending to Completed.
Administration: admins manage accounts, remove inappropriate posts, and view active-item reports.
Features
Student registration and login, with salted PBKDF2-HMAC-SHA256 password hashing
Lost reports, found posts, and secondhand listings (category, description, keywords, location, date; listings add condition and price)
Case-insensitive search by keyword, category, or location, with filters by item type and status
Automatic match suggestions for lost items, ranked by a scoring strategy
Claim requests (with proof of ownership) and purchase requests
Accept, reject, complete, or cancel requests, with meetup place and time
In-app notifications
Admin moderation and active-item reports
All records persist across restarts
Tech Stack
Language: Python 3
Database: SQLite, through Python's built-in sqlite3 module
Interface: console (menu-driven)
External dependencies: none
Getting Started
Clone the repository:
bash
git clone https://github.com/YOUR-USERNAME/campus-thrift-lost-and-found.git
cd campus-thrift-lost-and-found
Run the application:
bash
python main.py

The database file campus.db is created automatically on first run.

Project Structure
ui/              Console menus: forms, results, and error messages
domain/          Entity classes (User, Item, ExchangeRequest, and subclasses)
services/        Business rules, status changes, search, matching, notifications
repositories/    Data access over SQLite, behind repository interfaces
Architecture

The system uses a three-layer architecture. Each layer depends only on the layer below it.

Layer	Responsibility
Presentation (ui/)	Shows menus, forms, results, and errors. Never changes data directly.
Business logic (domain/, services/)	Enforces business rules, status transitions, search, matching, and notifications.
Data storage (repositories/)	Reads and writes SQLite through repository interfaces, so storage can be swapped without changing the services.
Object-Oriented Design

Class hierarchies

User → Student, Admin
Item → LostItem, RequestableItem → FoundItem, SecondHandItem
ExchangeRequest → ClaimRequest, PurchaseRequest

LostItem is kept separate from RequestableItem because a lost report cannot receive requests (Liskov substitution).

Design patterns

Pattern	Use
Facade	CampusController provides a single entry point for the UI
Factory	ItemFactory creates the correct item subclass
Strategy	MatchingStrategy allows interchangeable scoring rules
Repository	Repositories hide database access
State	Status changes follow explicit transition tables
Observer	NotificationService responds to request events
Match Scoring

When a lost item is reported, only Available found items in the same category are considered. Each candidate is scored:

Signal	Points
Same category	+1
Each shared keyword (case-insensitive)	+2
Same location	+3

Results are sorted by score, then by most recent, and the top 10 are shown.

Item and Request Lifecycles
Requests: Pending → Accepted → Completed, or Rejected / Cancelled
Found items and listings: Available → Reserved → Claimed / Sold (or Removed)
Lost reports: Open → Closed

Accepting a request reserves the item and rejects other pending requests. Completing it marks the item Claimed or Sold.

Scope

This is a single-campus prototype. It does not include real payments, image matching, a mobile app, email or SMS notifications, in-app chat, or multi-campus support. Handovers happen in person.

Team
Gideon Agbanga
Fatoumata Dumbuya
Rati Dhungana
Pengfei Chen


Developed for Object Oriented Design and Analysis, San Francisco Bay University, 2026.
