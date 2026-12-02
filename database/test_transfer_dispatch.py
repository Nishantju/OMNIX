from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer,
    InventoryMovement
)

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer,
    dispatch_inventory_transfer
)


def run_test():

    db = SessionLocal()

    created_transfer_id = None

    try:

        print("\n======================================")
        print("OMNIX TRANSFER DISPATCH TEST")
        print("======================================")

        # 1. Retrieve test records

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
        print("SOURCE STOCK BEFORE:", source_before)
        print("DESTINATION STOCK BEFORE:", destination_before)

        # 2. Create transfer request

        print("\nTEST 1: CREATE TRANSFER")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=100,
            remarks="Automated dispatch test"
        )

        created_transfer_id = transfer.id

        print("Transfer:", transfer.transfer_number)
        print("Status:", transfer.status)

        # 3. Approve transfer

        print("\nTEST 2: APPROVE TRANSFER")

        transfer = approve_inventory_transfer(
            db=db,
            transfer_id=transfer.id
        )

        assert transfer.status == "approved"

        print("Approval: PASSED")

        # 4. Dispatch transfer

        print("\nTEST 3: DISPATCH TRANSFER")

        transfer = dispatch_inventory_transfer(
            db=db,
            transfer_id=transfer.id
        )

        print("New Status:", transfer.status)
        print("Dispatched At:", transfer.dispatched_at)

        assert transfer.status == "in_transit"
        assert transfer.dispatched_at is not None

        # 5. Verify inventory changes

        print("\nTEST 4: INVENTORY UPDATE")

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        source_after = source_inventory.quantity_available
        destination_after = destination_inventory.quantity_available

        print("SOURCE STOCK AFTER:", source_after)
        print("DESTINATION STOCK AFTER:", destination_after)

        assert source_after == source_before - 100
        assert destination_after == destination_before

        print("Source deduction: PASSED")
        print("Destination protection: PASSED")

        # 6. Verify movement record

        print("\nTEST 5: INVENTORY MOVEMENT RECORD")

        movement = db.query(InventoryMovement).filter(
            InventoryMovement.reference_type == "inventory_transfer",
            InventoryMovement.reference_id == transfer.id,
            InventoryMovement.movement_type == "transfer_out"
        ).first()

        assert movement is not None
        assert movement.quantity == 100

        print("Movement Type:", movement.movement_type)
        print("Movement Quantity:", movement.quantity)

        print("Movement record: PASSED")

        # 7. Prevent duplicate dispatch

        print("\nTEST 6: DUPLICATE DISPATCH PROTECTION")

        try:

            dispatch_inventory_transfer(
                db=db,
                transfer_id=transfer.id
            )

            raise AssertionError(
                "Duplicate dispatch was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate dispatch rejected:", error)

        print("\nALL DISPATCH TESTS PASSED")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # Restore inventory by rolling back the test's stock deduction
        # through a controlled cleanup.

        if created_transfer_id is not None:

            transfer = db.query(InventoryTransfer).filter(
                InventoryTransfer.id == created_transfer_id
            ).first()

            if transfer and transfer.status == "in_transit":

                source_inventory = db.query(Inventory).filter(
                    Inventory.product_id == transfer.product_id,
                    Inventory.warehouse_id == transfer.source_warehouse_id
                ).first()

                source_inventory.quantity_available += transfer.quantity

            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "inventory_transfer",
                InventoryMovement.reference_id == created_transfer_id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == created_transfer_id
            ).delete(synchronize_session=False)

            db.commit()

        db.close()


if __name__ == "__main__":
    run_test()