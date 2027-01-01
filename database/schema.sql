-- Three related tables: a customer sends shipments, a shipment can have one claim.
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS shipments;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    city        TEXT NOT NULL,
    country     TEXT NOT NULL,
    segment     TEXT NOT NULL CHECK (segment IN ('business', 'individual'))
);

CREATE TABLE shipments (
    shipment_id         INTEGER PRIMARY KEY,
    tracking_number     TEXT NOT NULL UNIQUE,
    customer_id         INTEGER NOT NULL REFERENCES customers (customer_id),
    carrier             TEXT NOT NULL,
    transport_mode      TEXT NOT NULL CHECK (transport_mode IN ('air', 'road')),
    destination_city    TEXT NOT NULL,
    destination_country TEXT NOT NULL,
    weight_kg           REAL NOT NULL CHECK (weight_kg > 0),
    declared_value_eur  REAL NOT NULL,
    price_eur           REAL NOT NULL,
    accepted_date       TEXT NOT NULL,   -- YYYY-MM-DD, day the carrier took the parcel
    promised_date       TEXT NOT NULL,
    delivered_date      TEXT,            -- NULL while not delivered
    status              TEXT NOT NULL CHECK (status IN ('in_transit', 'delivered', 'lost'))
);

CREATE TABLE claims (
    claim_id    INTEGER PRIMARY KEY,
    shipment_id INTEGER NOT NULL UNIQUE REFERENCES shipments (shipment_id),
    filed_date  TEXT NOT NULL,
    reason      TEXT NOT NULL CHECK (reason IN ('damaged', 'lost', 'late')),
    amount_eur  REAL NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('open', 'accepted', 'rejected'))
);

CREATE INDEX idx_shipments_customer ON shipments (customer_id);
