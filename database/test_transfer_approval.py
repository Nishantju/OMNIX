from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer
)

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer,
    reject_inventory_transfer
)


def run_test():

    db = SessionLocal()

    created_transfers = []

    try:

        print("\n======================================")
        print("OMNIX TRANSFER APPROVAL TEST")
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

        print("\nSOURCE STOCK:", source_before)
        print("DESTINATION STOCK:", destination_before)

        # 2. Create first transfer

        print("\nTEST 1: CREATE TRANSFER FOR APPROVAL")

        transfer_1 = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=100,
            remarks="Approval test"
        )

        created_transfers.append(transfer_1.id)

        print("Transfer:", transfer_1.transfer_number)
        print("Status:", transfer_1.status)

        assert transfer_1.status == "pending_approval"

        # 3. Approve transfer without employee ID

        print("\nTEST 2: APPROVE TRANSFER")

        approved_transfer = approve_inventory_transfer(
            db=db,
            transfer_id=transfer_1.id
        )

        print("New Status:", approved_transfer.status)
        print("Approved By:", approved_transfer.approved_by)
        print("Approval Time:", approved_transfer.approved_at)

        assert approved_transfer.status == "approved"
        assert approved_transfer.approved_by is None
        assert approved_transfer.approved_at is not None

        print("Approval without employee ID: PASSED")

        # 4. Prevent duplicate approval

        print("\nTEST 3: DUPLICATE APPROVAL PROTECTION")

        try:

            approve_inventory_transfer(
                db=db,
                transfer_id=transfer_1.id
            )

            raise AssertionError(
                "Duplicate approval was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate approval rejected:", error)

        # 5. Create second transfer for rejection

        print("\nTEST 4: CREATE SECOND TRANSFER")

        transfer_2 = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=50,
            remarks="Rejection test"
        )

        created_transfers.append(transfer_2.id)

        print("Transfer:", transfer_2.transfer_number)

        # 6. Reject second transfer

        print("\nTEST 5: REJECT TRANSFER")

        rejected_transfer = reject_inventory_transfer(
            db=db,
            transfer_id=transfer_2.id,
            rejection_reason="Automated rejection test"
        )

        print("New Status:", rejected_transfer.status)
        print("Remarks:", rejected_transfer.remarks)

        assert rejected_transfer.status == "rejected"
        assert "Automated rejection test" in rejected_transfer.remarks

        print("Transfer rejection: PASSED")

        # 7. Verify inventory protection

        print("\nTEST 6: INVENTORY PROTECTION")

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        assert source_inventory.quantity_available == source_before
        assert destination_inventory.quantity_available == destination_before

        print("Source inventory unchanged: PASSED")
        print("Destination inventory unchanged: PASSED")

        print("\nALL APPROVAL TESTS PASSED")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # Remove only the test transfers

        for transfer_id in created_transfers:

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer_id
            ).delete(synchronize_session=False)

        db.commit()

        db.close()


if __name__ == "__main__":
    run_test()