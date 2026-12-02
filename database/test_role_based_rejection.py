from database.connection import get_db

from database.models import (
    Employee,
    Product,
    Warehouse,
    InventoryTransfer,
    AuditLog,
    Approval
)

from database.employee_operations import create_employee

from database.operations import (
    create_inventory_transfer,
    reject_inventory_transfer
)


def run_rejection_test():

    print("\n======================================")
    print("OMNIX ROLE-BASED REJECTION TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_codes = [
        "TEST-REJ-ENG",
        "TEST-REJ-MGR"
    ]

    employee_ids = []
    transfer = None

    try:

        # 1. Create test employees

        print("\nTEST 1: CREATING TEST EMPLOYEES")

        engineer = create_employee(
            db=db,
            employee_code="TEST-REJ-ENG",
            full_name="Rejection Test Engineer",
            role="engineer"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-REJ-MGR",
            full_name="Rejection Test Manager",
            role="manager"
        )

        employee_ids.extend([
            engineer.id,
            manager.id
        ])

        print("Engineer ID:", engineer.id)
        print("Manager ID:", manager.id)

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
            requested_by=engineer.id,
            remarks="Role-based rejection test"
        )

        print("Transfer:", transfer.transfer_number)
        print("Initial status:", transfer.status)

        assert transfer.status == "pending_approval"


        # Verify dedicated approval record

        approval_record = db.query(Approval).filter(
            Approval.entity_type == "inventory_transfer",
            Approval.entity_id == transfer.id
        ).first()

        assert approval_record is not None

        assert approval_record.approval_status == "pending"

        assert approval_record.requested_by == engineer.id

        print("Approval record created: PASSED")
        print("Approval Number:", approval_record.approval_number)
        print("Approval Status:", approval_record.approval_status)

        # 4. Engineer attempts rejection

        print("\nTEST 3: ENGINEER REJECTION RESTRICTION")

        try:

            reject_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                rejected_by=engineer.id,
                rejection_reason="Test rejection"
            )

            raise AssertionError(
                "Engineer was incorrectly allowed to reject."
            )

        except PermissionError as error:

            print("Unauthorized rejection blocked:", error)

        db.refresh(transfer)
        db.refresh(approval_record)

        assert transfer.status == "pending_approval"

        assert approval_record.approval_status == "pending"

        print("Transfer remains pending: PASSED")
        print("Approval remains pending: PASSED")

        print("Transfer remains pending: PASSED")

        # 5. Manager rejects transfer

        print("\nTEST 4: MANAGER REJECTION")

        rejected_transfer = reject_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            rejected_by=manager.id,
            rejection_reason="Insufficient operational capacity."
        )

        assert rejected_transfer.status == "rejected"


        # Verify dedicated approval record

        db.refresh(approval_record)

        assert approval_record.approval_status == "rejected"

        assert approval_record.reviewed_by == manager.id

        assert approval_record.reviewed_at is not None

        assert approval_record.comments == (
            "Insufficient operational capacity."
        )

        print("Approval status:", approval_record.approval_status)
        print("Reviewed by:", approval_record.reviewed_by)
        print("Reviewed at:", approval_record.reviewed_at)
        print("Rejection comments:", approval_record.comments)

        print("Dedicated approval rejection: PASSED")

        assert "Insufficient operational capacity." in (
            rejected_transfer.remarks
        )

        print("Rejected by:", manager.full_name)
        print("New status:", rejected_transfer.status)
        print("Rejection reason recorded: PASSED")

        # 6. Verify rejection audit

        print("\nTEST 5: REJECTION AUDIT")

        audit = db.query(AuditLog).filter(
            AuditLog.entity_type == "inventory_transfer",
            AuditLog.entity_id == transfer.id,
            AuditLog.action == "inventory_transfer_rejected"
        ).first()

        assert audit is not None
        assert audit.employee_id == manager.id
        assert audit.previous_value == "pending_approval"
        assert audit.new_value == "rejected"

        print("Audit record found: PASSED")
        print("Employee ID:", audit.employee_id)
        print("Action:", audit.action)
        print("Previous Value:", audit.previous_value)
        print("New Value:", audit.new_value)

        # 7. Prevent duplicate rejection

        print("\nTEST 6: DUPLICATE REJECTION PROTECTION")

        try:

            reject_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                rejected_by=manager.id,
                rejection_reason="Duplicate attempt"
            )

            raise AssertionError(
                "Duplicate rejection was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate rejection blocked:", error)

        print("\nALL ROLE-BASED REJECTION TESTS PASSED")

    finally:

        # 8. Clean up test records

        if transfer is not None:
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

        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":
    run_rejection_test()