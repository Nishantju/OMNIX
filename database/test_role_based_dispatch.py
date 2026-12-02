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
    dispatch_inventory_transfer
)


def run_dispatch_test():

    print("\n======================================")
    print("OMNIX ROLE-BASED DISPATCH TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_codes = [
        "TEST-DSP-ENG",
        "TEST-DSP-MGR",
        "TEST-DSP-WHS"
    ]

    employee_ids = []

    transfer = None
    source_inventory = None
    source_stock_before = None

    try:

        # TEST 1: Create test employees

        print("\nTEST 1: CREATING TEST EMPLOYEES")

        engineer = create_employee(
            db=db,
            employee_code="TEST-DSP-ENG",
            full_name="Dispatch Test Engineer",
            role="engineer"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-DSP-MGR",
            full_name="Dispatch Test Manager",
            role="manager"
        )

        warehouse_staff = create_employee(
            db=db,
            employee_code="TEST-DSP-WHS",
            full_name="Dispatch Test Warehouse Staff",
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

        # TEST 2: Retrieve existing network records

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

        source_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == source.id
        ).first()

        if not source_inventory:
            raise RuntimeError(
                "Source inventory record not found."
            )

        source_stock_before = source_inventory.quantity_available

        print("Product:", product.name)
        print("Source:", source.name)
        print("Destination:", destination.name)
        print("Source stock before:", source_stock_before)

        # TEST 3: Engineer creates transfer request

        print("\nTEST 3: CREATING TRANSFER REQUEST")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=engineer.id,
            remarks="Role-based dispatch test"
        )

        print("Transfer:", transfer.transfer_number)
        print("Initial status:", transfer.status)

        # TEST 4: Manager approves transfer

        print("\nTEST 4: MANAGER APPROVAL")

        approve_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            approved_by=manager.id
        )

        assert transfer.status == "approved"

        print("Manager approval: PASSED")

        # TEST 5: Engineer attempts dispatch

        print("\nTEST 5: ENGINEER DISPATCH RESTRICTION")

        try:

            dispatch_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                dispatched_by=engineer.id
            )

            raise AssertionError(
                "Engineer was incorrectly allowed to dispatch."
            )

        except PermissionError as error:

            print("Unauthorized dispatch rejected:", error)

        db.refresh(transfer)

        db.refresh(source_inventory)

        assert transfer.status == "approved"

        assert (
            source_inventory.quantity_available
            == source_stock_before
        )

        print("Transfer remains approved: PASSED")
        print("Inventory remains unchanged: PASSED")

        # TEST 6: Warehouse staff dispatches transfer

        print("\nTEST 6: AUTHORIZED WAREHOUSE DISPATCH")

        dispatched_transfer = dispatch_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            dispatched_by=warehouse_staff.id
        )

        assert dispatched_transfer.status == "in_transit"

        assert dispatched_transfer.dispatched_at is not None

        db.refresh(source_inventory)

        expected_stock = source_stock_before - 10

        assert (
            source_inventory.quantity_available
            == expected_stock
        )

        print("Dispatch successful: PASSED")
        print("New status:", dispatched_transfer.status)
        print("Source stock after:", source_inventory.quantity_available)

        # TEST 7: Verify inventory movement

        print("\nTEST 7: INVENTORY MOVEMENT")

        movement = db.query(InventoryMovement).filter(
            InventoryMovement.reference_type == "inventory_transfer",
            InventoryMovement.reference_id == transfer.id,
            InventoryMovement.movement_type == "transfer_out"
        ).first()

        assert movement is not None
        assert movement.quantity == 10

        print("Transfer-out movement recorded: PASSED")
        print("Movement quantity:", movement.quantity)

        # TEST 8: Verify dispatch audit

        print("\nTEST 8: DISPATCH AUDIT")

        audit = db.query(AuditLog).filter(
            AuditLog.entity_type == "inventory_transfer",
            AuditLog.entity_id == transfer.id,
            AuditLog.action == "inventory_transfer_dispatched"
        ).first()

        assert audit is not None

        assert audit.employee_id == warehouse_staff.id

        assert audit.previous_value == "approved"

        assert audit.new_value == "in_transit"

        print("Dispatch audit recorded: PASSED")
        print("Employee ID:", audit.employee_id)
        print("Previous status:", audit.previous_value)
        print("New status:", audit.new_value)

        # TEST 9: Duplicate dispatch protection

        print("\nTEST 9: DUPLICATE DISPATCH PROTECTION")

        try:

            dispatch_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                dispatched_by=warehouse_staff.id
            )

            raise AssertionError(
                "Duplicate dispatch was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate dispatch rejected:", error)

        print("\nALL ROLE-BASED DISPATCH TESTS PASSED")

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

        # Restore original source inventory

        if source_inventory is not None and source_stock_before is not None:

            db.refresh(source_inventory)

            source_inventory.quantity_available = source_stock_before

        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_dispatch_test()