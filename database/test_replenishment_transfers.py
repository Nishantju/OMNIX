from database.connection import SessionLocal

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer,
    Approval,
    AuditLog
)

from database.operations import (
    create_transfers_from_replenishment_plan
)


def test_replenishment_transfer_creation():

    db = SessionLocal()

    test_transfers = []

    try:

        print("\n======================================")
        print("OMNIX REPLENISHMENT TRANSFER TEST")
        print("======================================")

        # 1. Retrieve Product A

        product = db.query(Product).filter(
            Product.name == "Product A"
        ).first()

        if product is None:
            raise ValueError("Product A not found.")

        # 2. Retrieve destination warehouse

        destination = db.query(Warehouse).filter(
            Warehouse.name == "Regional Warehouse"
        ).first()

        if destination is None:
            raise ValueError("Regional Warehouse not found.")

        # 3. Retrieve source warehouse

        source = db.query(Warehouse).filter(
            Warehouse.name == "Central Warehouse"
        ).first()

        if source is None:
            raise ValueError("Central Warehouse not found.")

        # 4. Record inventory before transfer creation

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

        print("\nSOURCE STOCK BEFORE:", source_before)
        print("DESTINATION STOCK BEFORE:", destination_before)

        # 5. Generate replenishment transfers automatically

        print("\nTEST 1: AUTOMATIC TRANSFER GENERATION")

        result = create_transfers_from_replenishment_plan(
            db=db,
            product_id=product.id,
            destination_warehouse_id=destination.id,
            target_stock=700,
            remarks="Automated replenishment test"
        )

        test_transfers = result["created_transfers"]

        print("Planning Status:", result["plan"]["status"])
        print("Created Transfers:", result["created_count"])

        # 6. Verify transfer creation

        assert result["created_count"] > 0

        print("\nTEST 2: TRANSFER DETAILS")

        for transfer in test_transfers:

            print("\nTransfer Number:", transfer.transfer_number)
            print("Quantity:", transfer.quantity)
            print("Status:", transfer.status)

            assert transfer.product_id == product.id

            assert transfer.source_warehouse_id == source.id

            assert transfer.destination_warehouse_id == destination.id

            assert transfer.status == "pending_approval"

        # Verify dedicated approval record

            approval = db.query(Approval).filter(
                Approval.entity_type == "inventory_transfer",
                Approval.entity_id == transfer.id
            ).first()

            assert approval is not None

            assert approval.approval_status == "pending"

            print("Approval record created: PASSED")


            # Verify audit log

            audit = db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id == transfer.id,
                AuditLog.action == "inventory_transfer_requested"
            ).first()

            assert audit is not None

            print("Audit log created: PASSED")

        # 7. Verify inventory protection

        db.refresh(source_inventory)
        db.refresh(destination_inventory)

        print("\nTEST 3: INVENTORY PROTECTION")

        assert source_inventory.quantity_available == source_before

        assert destination_inventory.quantity_available == destination_before

        print("Source inventory unchanged: PASSED")
        print("Destination inventory unchanged: PASSED")

        print("\nALL REPLENISHMENT TRANSFER TESTS PASSED")

    finally:

        # 8. Clean up test transfers

        # 8. Clean up test transfers

        for transfer in test_transfers:

            db.query(Approval).filter(
                Approval.entity_type == "inventory_transfer",
                Approval.entity_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer.id
            ).delete(synchronize_session=False)

        db.commit()

        db.close()

if __name__ == "__main__":
    test_replenishment_transfer_creation()