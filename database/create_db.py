"""Creates database/deliveries.db and fills it with fictional data.

The random seed is fixed, so everybody gets exactly the same database.
"""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

FOLDER = Path(__file__).parent
DB_PATH = FOLDER / "deliveries.db"

CUSTOMERS = [
    ("Atlas Electronics", "Tunis", "Tunisia", "business"),
    ("Carthage Crafts", "Sfax", "Tunisia", "business"),
    ("Medina Books", "Sousse", "Tunisia", "business"),
    ("Lumiere Optics", "Lyon", "France", "business"),
    ("Nordwind Parts", "Hamburg", "Germany", "business"),
    ("Iberia Ceramics", "Valencia", "Spain", "business"),
    ("Client A", "Bizerte", "Tunisia", "individual"),
    ("Client B", "Paris", "France", "individual"),
    ("Client C", "Milan", "Italy", "individual"),
    ("Client D", "Brussels", "Belgium", "individual"),
]
CITIES = [("Paris", "France"), ("Berlin", "Germany"), ("Madrid", "Spain"),
          ("Rome", "Italy"), ("Brussels", "Belgium"), ("Tunis", "Tunisia")]
CARRIERS = ["DHL", "UPS", "FedEx"]

# Hand-written rows used by the tests: their answers are known in advance
FIXED_SHIPMENTS = [
    ("TRK-1001", 1, "DHL", "air", "Paris", "France", 4.5, 900.0, 62.0,
     "2026-11-10", "2026-11-13", "2026-11-14", "delivered"),
    ("TRK-1002", 2, "DHL", "air", "Berlin", "Germany", 6.0, 1200.0, 78.0,
     "2026-11-05", "2026-11-08", "2026-11-08", "delivered"),
    ("TRK-1003", 4, "DHL", "road", "Brussels", "Belgium", 12.0, 450.0, 41.0,
     "2026-12-15", "2026-12-18", None, "lost"),
]
FIXED_CLAIMS = [
    (1, "2026-12-18", "damaged", 900.0, "open"),     # 38 days after acceptance
    (2, "2026-11-20", "damaged", 1200.0, "open"),    # 15 days after acceptance
    (3, "2026-12-28", "lost", 450.0, "open"),
]


def random_shipment(rng, number):
    carrier = rng.choice(CARRIERS)
    mode = rng.choice(["air", "air", "road"])
    city, country = rng.choice(CITIES)
    weight = round(rng.uniform(0.5, 25), 1)
    value = float(rng.randrange(30, 1500, 10))
    price = round(12 + weight * (6.5 if mode == "air" else 2.4), 2)
    accepted = date(2026, 7, 1) + timedelta(days=rng.randrange(0, 180))
    promised = accepted + timedelta(days=3 if mode == "air" else 6)
    delivered, status = promised + timedelta(days=rng.choice([-1, 0, 0, 0, 1, 2, 5])), "delivered"
    if delivered > date(2026, 12, 30):
        delivered, status = None, "in_transit"
    elif rng.random() < 0.05:
        delivered, status = None, "lost"
    return (f"TRK-{number}", rng.randint(1, len(CUSTOMERS)), carrier, mode, city,
            country, weight, value, price, accepted.isoformat(),
            promised.isoformat(), delivered and delivered.isoformat(), status)


def random_claim(rng, shipment_id, shipment):
    value, accepted, promised, delivered, status = shipment[7], *shipment[9:13]
    if status == "lost":
        reason = "lost"
    elif delivered and delivered > promised and rng.random() < 0.6:
        reason = "late"
    elif delivered and rng.random() < 0.12:
        reason = "damaged"
    else:
        return None
    start = date.fromisoformat(delivered or promised)
    filed = min(start + timedelta(days=rng.randrange(1, 40)), date(2026, 12, 30))
    amount = value if reason != "late" else round(value * 0.1, 2)
    return (shipment_id, filed.isoformat(), reason, amount,
            rng.choice(["open", "accepted", "rejected"]))


def create(path=DB_PATH):
    rng = random.Random(42)
    shipments = FIXED_SHIPMENTS + [random_shipment(rng, n) for n in range(1004, 1081)]
    claims = FIXED_CLAIMS + [
        c for i, s in enumerate(shipments[3:], start=4) if (c := random_claim(rng, i, s))
    ]
    db = sqlite3.connect(path)
    db.executescript((FOLDER / "schema.sql").read_text(encoding="utf-8"))
    db.execute("PRAGMA foreign_keys = ON")
    db.executemany("INSERT INTO customers (name, city, country, segment) VALUES (?,?,?,?)", CUSTOMERS)
    marks = ",".join("?" * 13)
    db.executemany(
        "INSERT INTO shipments (tracking_number, customer_id, carrier, transport_mode, "
        "destination_city, destination_country, weight_kg, declared_value_eur, price_eur, "
        f"accepted_date, promised_date, delivered_date, status) VALUES ({marks})", shipments)
    db.executemany("INSERT INTO claims (shipment_id, filed_date, reason, amount_eur, status) "
                   "VALUES (?,?,?,?,?)", claims)
    db.commit()
    for table in ("customers", "shipments", "claims"):
        print(table, "-", db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], "rows")
    db.close()


if __name__ == "__main__":
    create()
