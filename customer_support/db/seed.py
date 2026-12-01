"""
seed.py — populate the database with sample data.

Inserts a small, fixed, hand-designed dataset (stable "known" rows that tests
and golden questions target) and can optionally add Faker-generated bulk rows
for load testing. Re-running clears existing data first so the known rows stay
deterministic.

Run from repo root:
    python3 -m customer_support.db.seed            # known rows only
    python3 -m customer_support.db.seed --extra 1000   # + 1000 random customers
"""

import argparse
import random
from decimal import Decimal

from faker import Faker

from customer_support.db.session import get_session
from customer_support.db.models import Customer, Order, Payment

fake = Faker()

# Fixed, known dataset — deliberate variety across payment statuses so tests
# can target each case. Structure: customer -> list of (order, payment) specs.
KNOWN_DATA = [
    {
        "name": "Alice Khan",
        "email": "alice@example.com",
        "orders": [
            {"total": "249.00", "order_status": "delivered",
             "amount": "249.00", "pay_status": "completed", "method": "card"},
            {"total": "49.00", "order_status": "placed",
             "amount": "49.00", "pay_status": "pending", "method": "card"},
        ],
    },
    {
        "name": "Bob Smith",
        "email": "bob@example.com",
        "orders": [
            {"total": "599.00", "order_status": "delivered",
             "amount": "599.00", "pay_status": "completed", "method": "apple_pay"},
            {"total": "120.00", "order_status": "cancelled",
             "amount": "120.00", "pay_status": "refunded", "method": "card"},
        ],
    },
    {
        "name": "Carol Lee",
        "email": "carol@example.com",
        "orders": [
            {"total": "89.00", "order_status": "placed",
             "amount": "89.00", "pay_status": "failed", "method": "card"},
        ],
    },
]

CURRENCY = "AED"


def _clear(db) -> None:
    """Remove existing rows so the known dataset is deterministic on re-seed."""
    db.query(Payment).delete()
    db.query(Order).delete()
    db.query(Customer).delete()


def _insert_known(db) -> None:
    for spec in KNOWN_DATA:
        customer = Customer(name=spec["name"], email=spec["email"])
        db.add(customer)
        db.flush()  # assigns customer.id without committing

        for o in spec["orders"]:
            order = Order(
                customer_id=customer.id,
                total=Decimal(o["total"]),
                currency=CURRENCY,
                status=o["order_status"],
            )
            db.add(order)
            db.flush()

            payment = Payment(
                customer_id=customer.id,
                order_id=order.id,
                amount=Decimal(o["amount"]),
                currency=CURRENCY,
                status=o["pay_status"],
                method=o["method"],
            )
            db.add(payment)


def _insert_bulk(db, n: int) -> None:
    """Add n random customers, each with one order + payment, for load testing."""
    statuses = ["completed", "pending", "failed", "refunded"]
    methods = ["card", "apple_pay"]
    for _ in range(n):
        customer = Customer(name=fake.name(), email=fake.unique.email())
        db.add(customer)
        db.flush()

        amount = Decimal(str(round(random.uniform(20, 800), 2)))
        order = Order(
            customer_id=customer.id,
            total=amount,
            currency=CURRENCY,
            status=random.choice(["placed", "shipped", "delivered", "cancelled"]),
        )
        db.add(order)
        db.flush()

        db.add(
            Payment(
                customer_id=customer.id,
                order_id=order.id,
                amount=amount,
                currency=CURRENCY,
                status=random.choice(statuses),
                method=random.choice(methods),
            )
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--extra", type=int, default=0, help="number of random bulk customers to add"
    )
    args = parser.parse_args()

    with get_session() as db:
        _clear(db)
        _insert_known(db)
        if args.extra:
            _insert_bulk(db, args.extra)

    print(f"seeded known dataset" + (f" + {args.extra} bulk rows" if args.extra else ""))


if __name__ == "__main__":
    main()