from database.connection import get_db

from database.models import (
    Employee,
    Product,
    Warehouse,
    InventoryTransfer,
    AuditLog
)

from database.employee_operations import create_employee

from database.operations import create_inventory_transfer


def run_transfer_request_audit_test():

    print("\n======================================")
    print("OMNIX TRANSFER REQUEST AUDIT TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_code = "TEST-REQUEST-AUDIT"

    manager = None
    transfer = None

    try:

        # 1. Create test employee

        print("\nTEST 1: CREATING TEST EMPLOYEE")

        db.query(Employee).filter(
            Employee.employee_code == test_code
        ).delete(synchronize_session=False)

        db.commit()

        manager = create_employee(
            db=db,
            employee_code=test_code,
            full_name="Request Audit Test Manager",
            role="manager"
        )

        print("Employee:", manager.full_name)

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

        # 3. Create transfer request

        print("\nTEST 2: CREATING TRANSFER REQUEST")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=manager.id,
            remarks="Transfer request audit test"
        )

        print("Transfer Number:", transfer.transfer_number)
        print("Transfer Status:", transfer.status)

        assert transfer.status == "pending_approval"

        # 4. Retrieve audit record

        print("\nTEST 3: VERIFYING REQUEST AUDIT")

        audit = db.query(AuditLog).filter(
            AuditLog.entity_type == "inventory_transfer",
            AuditLog.entity_id == transfer.id,
            AuditLog.action == "inventory_transfer_requested"
        ).first()

        assert audit is not None

        assert audit.employee_id == manager.id

        assert audit.previous_value is None

        assert audit.new_value == "pending_approval"

        print("Audit record found: PASSED")
        print("Employee ID:", audit.employee_id)
        print("Action:", audit.action)
        print("Entity ID:", audit.entity_id)
        print("Previous Value:", audit.previous_value)
        print("New Value:", audit.new_value)

        print("\nALL TRANSFER REQUEST AUDIT TESTS PASSED")

    finally:

        # Delete audit records first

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
    run_transfer_request_audit_test()