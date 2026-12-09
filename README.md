# Campus Thrift & Lost-and-Found System

A Python implementation of the system design: lost and found reports, secondhand listings,
match suggestions, and claim/purchase requests with status tracking.

## Run it

```
pip install -r requirements.txt        # only needed for the web interface and benchmarks

python -m campus_thrift --demo         # console app (loads demo accounts the first time)
streamlit run streamlit_app.py         # web interface for the demo
python -m unittest discover -s tests   # 24 tests
python -m benchmarks.benchmark         # time-complexity experiments (about 1-2 minutes)
```

Demo accounts: `ama@sfbu.edu`, `kofi@sfbu.edu`, `lena@sfbu.edu`, `raj@sfbu.edu` (password `password123`)
and `admin@sfbu.edu` (password `admin12345`). Change the campus email domain in `campus_thrift/config.py`.

## Structure (three layers, as in the design document)

| Folder | Layer | Contents |
| --- | --- | --- |
| `campus_thrift/ui/`, `streamlit_app.py` | Presentation | Console menus and the Streamlit web interface. They call only `CampusController` and receive plain dicts. |
| `campus_thrift/controller.py` | Facade | `CampusController`: one entry point to all operations; checks the login session. |
| `campus_thrift/domain/` | Business logic | `User`/`Student`/`Admin`, `Item`/`LostItem`/`RequestableItem`/`FoundItem`/`SecondHandItem`, `ItemFactory`, `ExchangeRequest`/`ClaimRequest`/`PurchaseRequest`, `Notification`, `SearchCriteria`, `Searchable`, `MatchingStrategy`, `Report` classes. |
| `campus_thrift/services/` | Business logic | `AuthService`, `ItemService`, `SearchService`, `MatchingService`, `RequestService`, `NotificationService`, `AdminService`, `ReportManager`. |
| `campus_thrift/repositories/` | Data storage | Repository interfaces plus SQLite implementations (`campus.db`). |

OO principles and patterns used: encapsulation (private fields, status changes only through methods), abstraction,
inheritance for genuine is-a relationships, polymorphism (`get_details`, `complete_exchange`, `validate`,
`Report.generate`, `Searchable.matches`), Facade, Factory, Strategy, Repository, Observer, and table-driven State.

## Notes

- Implements business rules BR-01 to BR-10 and the status tables in sections 9.1 and 9.2 of the system design.
- Multi-record changes (for example accepting a request) run in one database transaction and roll back on error.
- `config.ENABLE_REVERSE_MATCHING` adds one feature that is not in the design document yet: when a found item is
  posted, owners of matching open lost reports are notified. Set it to `False` to match the document exactly.
- The category list and campus email domain are placeholders in `config.py` / `domain/enums.py`.
