from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer
)

from database.operations import create_inventory_transfer


def run_test():

    db = SessionLocal()
    created_transfer = None

    try:

        print("\n======================================")
        print("OMNIX INVENTORY TRANSFER TEST")
        print("======================================")

        # 1. Retrieve test product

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

        # 2. Record original inventory

        source_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == source.id
        ).first()

        destination_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == destination.id
        ).first()

        source_before = source_inventory.quantity_available
        destination_before = destination_inventory.quantity_available

        print("\nPRODUCT:", product.name)
        print("SOURCE:", source.name)
        print("DESTINATION:", destination.name)
        print("SOURCE STOCK BEFORE:", source_before)
        print("DESTINATION STOCK BEFORE:", destination_before)

        # 3. Create transfer request

        print("\nTEST 1: CREATING TRANSFER REQUEST")

        created_transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=100,
            remarks="Automated transfer engine test"
        )

        print("Transfer Number:", created_transfer.transfer_number)
        print("Transfer Quantity:", created_transfer.quantity)
        print("Transfer Status:", created_transfer.status)

        assert created_transfer.status == "pending_approval"

        # 4. Verify inventory has not changed

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        assert source_inventory.quantity_available == source_before
        assert destination_inventory.quantity_available == destination_before

        print("\nTEST 2: INVENTORY PROTECTION")

        print("Source inventory unchanged: PASSED")
        print("Destination inventory unchanged: PASSED")

        # 5. Test excessive active transfer requests

        print("\nTEST 3: INSUFFICIENT SURPLUS VALIDATION")

        try:

            create_inventory_transfer(
                db=db,
                product_id=product.id,
                source_warehouse_id=source.id,
                destination_warehouse_id=destination.id,
                quantity=51,
                remarks="Expected rejection test"
            )

            raise AssertionError(
                "Excessive transfer request was incorrectly accepted."
            )

        except ValueError as error:

            print("Request correctly rejected:", error)

        print("\nALL TRANSFER TESTS PASSED")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # Remove only the test transfer created by this test

        if created_transfer is not None:

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == created_transfer.id
            ).delete(synchronize_session=False)

            db.commit()

        db.close()


if __name__ == "__main__":
    run_test()