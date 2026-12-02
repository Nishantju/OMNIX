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
    reject_inventory_transfer,
    dispatch_inventory_transfer,
    receive_inventory_transfer,
    get_inventory_transfer_history
)


def run_transfer_history_test():

    print("\n======================================")
    print("OMNIX TRANSFER HISTORY TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    employee_ids = []
    transfer_ids = []

    source_inventory = None
    destination_inventory = None

    source_stock_before = None
    destination_stock_before = None

    try:

        # TEST 1: Create employees

        print("\nTEST 1: CREATING TEST EMPLOYEES")

        engineer = create_employee(
            db=db,
            employee_code="TEST-HIST-ENG",
            full_name="History Test Engineer",
            role="engineer"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-HIST-MGR",
            full_name="History Test Manager",
            role="manager"
        )

        warehouse_staff = create_employee(
            db=db,
            employee_code="TEST-HIST-WHS",
            full_name="History Test Warehouse Staff",
            role="warehouse_staff"
        )

        employee_ids.extend([
            engineer.id,
            manager.id,
            warehouse_staff.id
        ])

        # TEST 2: Retrieve inventory records

        print("\nTEST 2: RETRIEVING INVENTORY")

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

        destination_inventory = db.query(Inventory).filter(
            Inventory.product_id == product.id,
            Inventory.warehouse_id == destination.id
        ).first()

        if not source_inventory or not destination_inventory:
            raise RuntimeError(
                "Required inventory records not found."
            )

        source_stock_before = source_inventory.quantity_available

        destination_stock_before = (
            destination_inventory.quantity_available
        )

        print("Source stock:", source_stock_before)
        print("Destination stock:", destination_stock_before)

        # TEST 3: Create completed transfer

        print("\nTEST 3: CREATING COMPLETED TRANSFER")

        completed_transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=engineer.id,
            remarks="Transfer history test"
        )

        transfer_ids.append(completed_transfer.id)

        approve_inventory_transfer(
            db=db,
            transfer_id=completed_transfer.id,
            approved_by=manager.id
        )

        dispatch_inventory_transfer(
            db=db,
            transfer_id=completed_transfer.id,
            dispatched_by=warehouse_staff.id
        )

        receive_inventory_transfer(
            db=db,
            transfer_id=completed_transfer.id,
            received_by=warehouse_staff.id
        )

        db.refresh(completed_transfer)

        assert completed_transfer.status == "completed"

        print("Completed transfer:", completed_transfer.transfer_number)

        # TEST 4: Retrieve completed transfer history

        print("\nTEST 4: RETRIEVING COMPLETED TRANSFER HISTORY")

        history = get_inventory_transfer_history(
            db,
            completed_transfer.id
        )

        expected_actions = [
            "inventory_transfer_requested",
            "inventory_transfer_approved",
            "inventory_transfer_dispatched",
            "inventory_transfer_received"
        ]

        actual_actions = [
            record["action"] for record in history
        ]

        assert actual_actions == expected_actions

        print("All lifecycle events retrieved: PASSED")

        # TEST 5: Verify employee information

        print("\nTEST 5: VERIFYING EMPLOYEE INFORMATION")

        expected_employees = {
            "inventory_transfer_requested": (
                engineer.id,
                "History Test Engineer",
                "engineer"
            ),
            "inventory_transfer_approved": (
                manager.id,
                "History Test Manager",
                "manager"
            ),
            "inventory_transfer_dispatched": (
                warehouse_staff.id,
                "History Test Warehouse Staff",
                "warehouse_staff"
            ),
            "inventory_transfer_received": (
                warehouse_staff.id,
                "History Test Warehouse Staff",
                "warehouse_staff"
            )
        }

        for record in history:

            expected = expected_employees[record["action"]]

            assert record["employee_id"] == expected[0]
            assert record["employee_name"] == expected[1]
            assert record["employee_role"] == expected[2]

        print("Employee information verified: PASSED")

        # TEST 6: Verify status transitions

        print("\nTEST 6: VERIFYING STATUS TRANSITIONS")

        expected_transitions = [
            (None, "pending_approval"),
            ("pending_approval", "approved"),
            ("approved", "in_transit"),
            ("in_transit", "completed")
        ]

        actual_transitions = [
            (record["previous_value"], record["new_value"])
            for record in history
        ]

        assert actual_transitions == expected_transitions

        print("All status transitions verified: PASSED")

        # TEST 7: Create rejected transfer

        print("\nTEST 7: CREATING REJECTED TRANSFER")

        rejected_transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=5,
            requested_by=engineer.id,
            remarks="Rejection history test"
        )

        transfer_ids.append(rejected_transfer.id)

        reject_inventory_transfer(
            db=db,
            transfer_id=rejected_transfer.id,
            rejected_by=manager.id,
            rejection_reason="History test rejection"
        )

        db.refresh(rejected_transfer)

        assert rejected_transfer.status == "rejected"

        # TEST 8: Retrieve rejected transfer history

        print("\nTEST 8: VERIFYING REJECTION HISTORY")

        rejected_history = get_inventory_transfer_history(
            db,
            rejected_transfer.id
        )

        rejected_actions = [
            record["action"] for record in rejected_history
        ]

        expected_rejected_actions = [
            "inventory_transfer_requested",
            "inventory_transfer_rejected"
        ]

        assert rejected_actions == expected_rejected_actions

        assert rejected_history[1]["employee_id"] == manager.id

        assert rejected_history[1]["previous_value"] == "pending_approval"

        assert rejected_history[1]["new_value"] == "rejected"

        print("Rejection history verified: PASSED")

        # TEST 9: Display completed transfer history

        print("\nTEST 9: COMPLETE TRANSFER HISTORY")

        for record in history:

            print("\nAction:", record["action"])
            print("Employee:", record["employee_name"])
            print("Role:", record["employee_role"])
            print("Previous:", record["previous_value"])
            print("New:", record["new_value"])
            print("Timestamp:", record["timestamp"])

        print("\nALL TRANSFER HISTORY TESTS PASSED")

    finally:

        # TEST CLEANUP

        if transfer_ids:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id.in_(transfer_ids)
            ).delete(synchronize_session=False)

            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "inventory_transfer",
                InventoryMovement.reference_id.in_(transfer_ids)
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id.in_(transfer_ids)
            ).delete(synchronize_session=False)

        if source_inventory is not None:

            db.refresh(source_inventory)

            source_inventory.quantity_available = source_stock_before

        if destination_inventory is not None:

            db.refresh(destination_inventory)

            destination_inventory.quantity_available = (
                destination_stock_before
            )

        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_transfer_history_test()