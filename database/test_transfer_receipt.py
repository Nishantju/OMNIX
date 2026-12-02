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
    dispatch_inventory_transfer,
    receive_inventory_transfer
)


def run_test():

    db = SessionLocal()

    created_transfer_id = None

    try:

        print("\n======================================")
        print("OMNIX TRANSFER RECEIPT TEST")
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
            remarks="Automated receipt test"
        )

        created_transfer_id = transfer.id

        print("Transfer:", transfer.transfer_number)
        print("Status:", transfer.status)

        assert transfer.status == "pending_approval"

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

        assert transfer.status == "in_transit"

        print("Dispatch: PASSED")

        # 5. Verify stock before receipt

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        print("\nTEST 4: STOCK BEFORE RECEIPT")

        print("Source Stock:", source_inventory.quantity_available)
        print("Destination Stock:", destination_inventory.quantity_available)

        assert source_inventory.quantity_available == source_before - 100
        assert destination_inventory.quantity_available == destination_before

        print("Stock before receipt: PASSED")

        # 6. Receive transfer

        print("\nTEST 5: RECEIVE TRANSFER")

        transfer = receive_inventory_transfer(
            db=db,
            transfer_id=transfer.id
        )

        print("New Status:", transfer.status)
        print("Received At:", transfer.received_at)
        print("Completed At:", transfer.completed_at)

        assert transfer.status == "completed"
        assert transfer.received_at is not None
        assert transfer.completed_at is not None

        print("Transfer receipt: PASSED")

        # 7. Verify final inventory

        print("\nTEST 6: FINAL INVENTORY")

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        source_after = source_inventory.quantity_available
        destination_after = destination_inventory.quantity_available

        print("SOURCE STOCK:", source_after)
        print("DESTINATION STOCK:", destination_after)

        assert source_after == source_before - 100
        assert destination_after == destination_before + 100

        print("Source inventory: PASSED")
        print("Destination inventory: PASSED")

        # 8. Verify incoming movement

        print("\nTEST 7: INCOMING MOVEMENT RECORD")

        movement = db.query(InventoryMovement).filter(
            InventoryMovement.reference_type == "inventory_transfer",
            InventoryMovement.reference_id == transfer.id,
            InventoryMovement.movement_type == "transfer_in"
        ).first()

        assert movement is not None
        assert movement.quantity == 100

        print("Movement Type:", movement.movement_type)
        print("Movement Quantity:", movement.quantity)

        print("Incoming movement: PASSED")

        # 9. Prevent duplicate receipt

        print("\nTEST 8: DUPLICATE RECEIPT PROTECTION")

        try:

            receive_inventory_transfer(
                db=db,
                transfer_id=transfer.id
            )

            raise AssertionError(
                "Duplicate receipt was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate receipt rejected:", error)

        print("\nALL RECEIPT TESTS PASSED")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # Restore original source inventory and remove test records

        if created_transfer_id is not None:

            transfer = db.query(InventoryTransfer).filter(
                InventoryTransfer.id == created_transfer_id
            ).first()

            if transfer:

                if transfer.status in ["in_transit", "completed"]:

                    source_inventory = db.query(Inventory).filter(
                        Inventory.product_id == transfer.product_id,
                        Inventory.warehouse_id == transfer.source_warehouse_id
                    ).first()

                    if source_inventory:

                        source_inventory.quantity_available += transfer.quantity

                if transfer.status == "completed":

                    destination_inventory = db.query(Inventory).filter(
                        Inventory.product_id == transfer.product_id,
                        Inventory.warehouse_id == transfer.destination_warehouse_id
                    ).first()

                    if destination_inventory:

                        destination_inventory.quantity_available -= transfer.quantity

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