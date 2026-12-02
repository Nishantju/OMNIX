from database.connection import get_db

from database.models import (
    Employee,
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer,
    InventoryMovement,
    AuditLog
)

from database.employee_operations import create_employee

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer,
    dispatch_inventory_transfer,
    receive_inventory_transfer
)


def run_receipt_test():

    print("\n======================================")
    print("OMNIX ROLE-BASED RECEIPT TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    employee_ids = []

    transfer = None

    source_inventory = None
    source_stock_before = None

    destination_inventory = None
    destination_stock_before = None

    try:

        # TEST 1: Create test employees

        print("\nTEST 1: CREATING TEST EMPLOYEES")

        engineer = create_employee(
            db=db,
            employee_code="TEST-RCV-ENG",
            full_name="Receipt Test Engineer",
            role="engineer"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-RCV-MGR",
            full_name="Receipt Test Manager",
            role="manager"
        )

        warehouse_staff = create_employee(
            db=db,
            employee_code="TEST-RCV-WHS",
            full_name="Receipt Test Warehouse Staff",
            role="warehouse_staff"
        )

        employee_ids.extend([
            engineer.id,
            manager.id,
            warehouse_staff.id
        ])

        print("Engineer ID:", engineer.id)
        print("Manager ID:", manager.id)
        print("Warehouse Staff ID:", warehouse_staff.id)

        # TEST 2: Retrieve inventory network

        print("\nTEST 2: RETRIEVING INVENTORY NETWORK")

        product = db.query(Product).filter(
            Product.sku == "PRD001"
        ).first()

        source = db.query(Warehouse).filter(
            Warehouse.warehouse_code == "WH001"
        ).first()

        destination = db.query(Warehouse).filter(
            Warehouse.warehouse_code == "WH002"
        ).first()

        if not product or not source or not destination:
            raise RuntimeError(
                "Required product or warehouse records not found."
            )

        # Retrieve source inventory

        source_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == source.id
        ).first()

        if not source_inventory:
            raise RuntimeError(
                "Source inventory record not found."
            )

        # Save original source stock

        source_stock_before = source_inventory.quantity_available

        print("Source stock before:", source_stock_before)

        destination_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == destination.id
        ).first()

        if not destination_inventory:
            raise RuntimeError(
                "Destination inventory record not found."
            )

        destination_stock_before = (
            destination_inventory.quantity_available
        )

        print("Product:", product.name)
        print("Source:", source.name)
        print("Destination:", destination.name)
        print("Destination stock before:", destination_stock_before)

        # TEST 3: Create transfer request

        print("\nTEST 3: CREATING TRANSFER REQUEST")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=engineer.id,
            remarks="Role-based receipt test"
        )

        print("Transfer:", transfer.transfer_number)

        # TEST 4: Manager approves transfer

        print("\nTEST 4: MANAGER APPROVAL")

        approve_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            approved_by=manager.id
        )

        assert transfer.status == "approved"

        print("Manager approval: PASSED")

        # TEST 5: Warehouse staff dispatches transfer

        print("\nTEST 5: DISPATCHING TRANSFER")

        dispatch_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            dispatched_by=warehouse_staff.id
        )

        db.refresh(transfer)

        assert transfer.status == "in_transit"

        print("Transfer dispatched: PASSED")

        # TEST 6: Engineer attempts receipt

        print("\nTEST 6: ENGINEER RECEIPT RESTRICTION")

        try:

            receive_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                received_by=engineer.id
            )

            raise AssertionError(
                "Engineer was incorrectly allowed to receive inventory."
            )

        except PermissionError as error:

            print("Unauthorized receipt rejected:", error)

        db.refresh(transfer)
        db.refresh(destination_inventory)

        assert transfer.status == "in_transit"

        assert (
            destination_inventory.quantity_available
            == destination_stock_before
        )

        print("Transfer remains in transit: PASSED")
        print("Destination inventory unchanged: PASSED")

        # TEST 7: Warehouse staff receives inventory

        print("\nTEST 7: AUTHORIZED INVENTORY RECEIPT")

        received_transfer = receive_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            received_by=warehouse_staff.id
        )

        db.refresh(destination_inventory)

        expected_stock = destination_stock_before + 10

        assert received_transfer.status == "completed"

        assert received_transfer.received_at is not None

        assert received_transfer.completed_at is not None

        assert (
            destination_inventory.quantity_available
            == expected_stock
        )

        print("Receipt successful: PASSED")
        print("New status:", received_transfer.status)
        print(
            "Destination stock after:",
            destination_inventory.quantity_available
        )

        # TEST 8: Verify inventory movement

        print("\nTEST 8: INVENTORY MOVEMENT")

        movement = db.query(InventoryMovement).filter(
            InventoryMovement.reference_type == "inventory_transfer",
            InventoryMovement.reference_id == transfer.id,
            InventoryMovement.movement_type == "transfer_in"
        ).first()

        assert movement is not None
        assert movement.quantity == 10

        print("Transfer-in movement recorded: PASSED")
        print("Movement quantity:", movement.quantity)

        # TEST 9: Verify receipt audit

        print("\nTEST 9: RECEIPT AUDIT")

        audit = db.query(AuditLog).filter(
            AuditLog.entity_type == "inventory_transfer",
            AuditLog.entity_id == transfer.id,
            AuditLog.action == "inventory_transfer_received"
        ).first()

        assert audit is not None

        assert audit.employee_id == warehouse_staff.id

        assert audit.previous_value == "in_transit"

        assert audit.new_value == "completed"

        print("Receipt audit recorded: PASSED")
        print("Employee ID:", audit.employee_id)
        print("Previous status:", audit.previous_value)
        print("New status:", audit.new_value)

        # TEST 10: Duplicate receipt protection

        print("\nTEST 10: DUPLICATE RECEIPT PROTECTION")

        try:

            receive_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                received_by=warehouse_staff.id
            )

            raise AssertionError(
                "Duplicate receipt was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate receipt rejected:", error)

        print("\nALL ROLE-BASED RECEIPT TESTS PASSED")

    finally:

        # TEST CLEANUP

        if transfer is not None:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "inventory_transfer",
                InventoryMovement.reference_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer.id
            ).delete(synchronize_session=False)

        # Restore original destination inventory

        if (
            destination_inventory is not None
            and destination_stock_before is not None
        ):

            db.refresh(destination_inventory)

            destination_inventory.quantity_available = (
                destination_stock_before
            )

        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        # Restore original source inventory

        if source_inventory is not None:

            db.refresh(source_inventory)

            source_inventory.quantity_available = source_stock_before

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_receipt_test()