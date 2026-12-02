from database.connection import get_db

from database.models import (
    Employee,
    Product,
    Warehouse,
    InventoryTransfer,
    AuditLog
)

from database.employee_operations import create_employee

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer
)


def run_approval_audit_test():

    print("\n======================================")
    print("OMNIX APPROVAL AUDIT TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_code = "TEST-AUDIT-MGR"

    transfer = None
    manager = None

    try:

        # 1. Create test manager

        print("\nTEST 1: CREATING TEST MANAGER")

        db.query(Employee).filter(
            Employee.employee_code == test_code
        ).delete(synchronize_session=False)

        db.commit()

        manager = create_employee(
            db=db,
            employee_code=test_code,
            full_name="Audit Test Manager",
            role="manager"
        )

        print("Manager created:", manager.full_name)

        # 2. Retrieve existing network records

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

        # 3. Create transfer

        print("\nTEST 2: CREATING TRANSFER")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=manager.id,
            remarks="Approval audit test"
        )

        print("Transfer:", transfer.transfer_number)
        print("Initial status:", transfer.status)

        # 4. Approve transfer

        print("\nTEST 3: APPROVING TRANSFER")

        approve_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            approved_by=manager.id
        )

        print("Transfer approved successfully.")

        # 5. Retrieve audit record

        print("\nTEST 4: VERIFYING AUDIT RECORD")

        audit = db.query(AuditLog).filter(
            AuditLog.entity_type == "inventory_transfer",
            AuditLog.entity_id == transfer.id,
            AuditLog.action == "inventory_transfer_approved"
        ).first()

        assert audit is not None

        assert audit.employee_id == manager.id

        assert audit.previous_value == "pending_approval"

        assert audit.new_value == "approved"

        print("Audit record found: PASSED")
        print("Employee ID:", audit.employee_id)
        print("Action:", audit.action)
        print("Entity Type:", audit.entity_type)
        print("Entity ID:", audit.entity_id)
        print("Previous Value:", audit.previous_value)
        print("New Value:", audit.new_value)

        print("\nALL APPROVAL AUDIT TESTS PASSED")

    finally:

        # Delete audit records before deleting employees

        if transfer is not None:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer.id
            ).delete(synchronize_session=False)

        if manager is not None:

            db.query(Employee).filter(
                Employee.id == manager.id
            ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_approval_audit_test()