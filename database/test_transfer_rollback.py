
from unittest.mock import patch

from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    InventoryTransfer
)

from database.operations import (
    create_transfers_from_replenishment_plan,
    get_unreserved_transferable_surplus
)


def test_transfer_rollback():

    db = SessionLocal()

    test_remarks = "OMNIX_ATOMIC_ROLLBACK_TEST"

    try:

        print("\n======================================")
        print("OMNIX ATOMIC TRANSACTION ROLLBACK TEST")
        print("======================================")

        # 1. Retrieve test data

        product = db.query(Product).filter(
            Product.name == "Product A"
        ).first()

        source = db.query(Warehouse).filter(
            Warehouse.name == "Central Warehouse"
        ).first()

        destination = db.query(Warehouse).filter(
            Warehouse.name == "Regional Warehouse"
        ).first()

        if not product or not source or not destination:
            raise ValueError("Required test records not found.")

        # 2. Calculate available surplus

        available_surplus = get_unreserved_transferable_surplus(
            db,
            product.id,
            source.id
        )

        if available_surplus <= 0:
            raise ValueError(
                "No transferable surplus available for rollback test."
            )

        first_quantity = available_surplus / 2

        second_quantity = available_surplus

        print("\nPRODUCT:", product.name)
        print("SOURCE:", source.name)
        print("DESTINATION:", destination.name)
        print("AVAILABLE SURPLUS:", available_surplus)

        # 3. Create an artificial replenishment plan
        # The first request will succeed.
        # The second request will exceed the remaining surplus.

        simulated_plan = {
            "product": product.name,
            "destination": destination.name,
            "current_stock": 300,
            "minimum_stock": 350,
            "target_stock": 700,
            "required_quantity": first_quantity + second_quantity,
            "planned_transfers": [
                {
                    "source_warehouse_id": source.id,
                    "source_warehouse": source.name,
                    "destination_warehouse_id": destination.id,
                    "destination_warehouse": destination.name,
                    "quantity": first_quantity
                },
                {
                    "source_warehouse_id": source.id,
                    "source_warehouse": source.name,
                    "destination_warehouse_id": destination.id,
                    "destination_warehouse": destination.name,
                    "quantity": second_quantity
                }
            ],
            "remaining_requirement": 0,
            "status": "FULLY_FULFILLABLE"
        }

        # 4. Force the replenishment function to use our test plan

        print("\nTEST 1: SIMULATING MULTIPLE TRANSFERS")

        try:

            with patch(
                "database.operations.generate_replenishment_plan",
                return_value=simulated_plan
            ):

                create_transfers_from_replenishment_plan(
                    db=db,
                    product_id=product.id,
                    destination_warehouse_id=destination.id,
                    remarks=test_remarks
                )

            raise AssertionError(
                "Expected transfer creation to fail."
            )

        except ValueError as error:

            print("Expected failure:", error)

        # 5. Verify rollback

        print("\nTEST 2: VERIFYING ATOMIC ROLLBACK")

        remaining_test_transfers = db.query(
            InventoryTransfer
        ).filter(
            InventoryTransfer.remarks == test_remarks
        ).all()

        assert len(remaining_test_transfers) == 0, (
            "Rollback failed: test transfers remain in database."
        )

        print("First transfer rolled back: PASSED")
        print("Second transfer rejected: PASSED")
        print("No partial transfers remain: PASSED")

        print("\nALL ATOMIC ROLLBACK TESTS PASSED")

    finally:

        # Defensive cleanup

        db.query(InventoryTransfer).filter(
            InventoryTransfer.remarks == test_remarks
        ).delete(synchronize_session=False)

        db.commit()
        db.close()


if __name__ == "__main__":
    test_transfer_rollback()
