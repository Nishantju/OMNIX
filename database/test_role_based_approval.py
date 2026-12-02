from database.connection import get_db

from database.models import (
    Employee,
    Product,
    Warehouse,
    InventoryTransfer,
    Approval
)

from database.employee_operations import create_employee

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer
)


def run_role_based_approval_test():

    print("\n======================================")
    print("OMNIX ROLE-BASED APPROVAL TEST")
    print("======================================")

    db_generator = get_db()
    db = next(db_generator)

    test_codes = [
        "TEST-APP-ENG",
        "TEST-APP-MGR"
    ]

    transfer = None

    try:

        # 1. Clean up previous test records

        previous_transfers = db.query(
            InventoryTransfer
        ).filter(
            InventoryTransfer.remarks == "Role-based approval test"
        ).all()

        previous_transfer_ids = [
            item.id for item in previous_transfers
        ]

        if previous_transfer_ids:

            db.query(Approval).filter(
                Approval.entity_type == "inventory_transfer",
                Approval.entity_id.in_(previous_transfer_ids)
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id.in_(previous_transfer_ids)
            ).delete(synchronize_session=False)

        db.query(Employee).filter(
            Employee.employee_code.in_(test_codes)
        ).delete(synchronize_session=False)

        db.commit()

        # 2. Create test employees

        print("\nTEST 1: CREATING EMPLOYEES")

        engineer = create_employee(
            db=db,
            employee_code="TEST-APP-ENG",
            full_name="Approval Test Engineer",
            role="engineer"
        )

        manager = create_employee(
            db=db,
            employee_code="TEST-APP-MGR",
            full_name="Approval Test Manager",
            role="manager"
        )

        print("Engineer ID:", engineer.id)
        print("Manager ID:", manager.id)

        # 3. Retrieve inventory network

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
                "Required test product or warehouses not found."
            )

        # 4. Engineer requests transfer

        print("\nTEST 2: ENGINEER REQUESTS TRANSFER")

        transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=engineer.id,
            remarks="Role-based approval test"
        )

        print("Transfer Number:", transfer.transfer_number)
        print("Initial Status:", transfer.status)

        assert transfer.status == "pending_approval"

        # Verify dedicated approval record

        approval_record = db.query(Approval).filter(
            Approval.entity_type == "inventory_transfer",
            Approval.entity_id == transfer.id
        ).first()

        assert approval_record is not None, (
            "Approval record was not created."
        )

        print("\nAPPROVAL RECORD DIAGNOSTICS")
        print("Approval ID:", approval_record.id)
        print("Approval Number:", approval_record.approval_number)
        print("Entity Type:", approval_record.entity_type)
        print("Entity ID:", approval_record.entity_id)
        print("Approval Status:", repr(approval_record.approval_status))
        print("Requested By:", approval_record.requested_by)

        assert approval_record.approval_status == "pending", (
            f"Expected pending, got: "
            f"{repr(approval_record.approval_status)}"
        )

        assert approval_record.requested_by == engineer.id

        print("Approval record created: PASSED")
        print("Approval Number:", approval_record.approval_number)
        print("Approval Status:", approval_record.approval_status)

        # 5. Engineer attempts unauthorized approval

        print("\nTEST 3: ENGINEER APPROVAL RESTRICTION")

        try:

            approve_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                approved_by=engineer.id
            )

            raise AssertionError(
                "Engineer was incorrectly allowed to approve."
            )

        except PermissionError as error:

            print("Unauthorized approval rejected:", error)

        db.refresh(transfer)
        db.refresh(approval_record)

        assert transfer.status == "pending_approval"

        assert approval_record.approval_status == "pending"

        print("Transfer remains pending: PASSED")
        print("Approval remains pending: PASSED")

        # 6. Manager approves transfer

        print("\nTEST 4: MANAGER APPROVAL")

        approved_transfer = approve_inventory_transfer(
            db=db,
            transfer_id=transfer.id,
            approved_by=manager.id
        )

        db.refresh(approval_record)

        assert approved_transfer.status == "approved"

        assert approved_transfer.approved_by == manager.id

        assert approved_transfer.approved_at is not None

        print("Transfer approval: PASSED")

        # Verify Approval table update

        assert approval_record.approval_status == "approved"

        assert approval_record.reviewed_by == manager.id

        assert approval_record.reviewed_at is not None

        print("Dedicated approval status: PASSED")
        print("Approval status:", approval_record.approval_status)
        print("Reviewed by:", approval_record.reviewed_by)
        print("Reviewed at:", approval_record.reviewed_at)

        # 7. Verify duplicate approval protection

        print("\nTEST 5: DUPLICATE APPROVAL PROTECTION")

        try:

            approve_inventory_transfer(
                db=db,
                transfer_id=transfer.id,
                approved_by=manager.id
            )

            raise AssertionError(
                "Duplicate approval was incorrectly accepted."
            )

        except ValueError as error:

            print("Duplicate approval rejected:", error)

        # 8. Final verification

        print("\nTEST 6: FINAL APPROVAL CONSISTENCY")

        db.refresh(transfer)
        db.refresh(approval_record)

        assert transfer.status == "approved"

        assert approval_record.approval_status == "approved"

        assert approval_record.reviewed_by == manager.id

        print("Transfer and approval records synchronized: PASSED")

        print("\nALL ROLE-BASED APPROVAL TESTS PASSED")

    finally:

        # 9. Clean up test records

        if transfer is not None:

            db.query(Approval).filter(
                Approval.entity_type == "inventory_transfer",
                Approval.entity_id == transfer.id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer.id
            ).delete(synchronize_session=False)

        db.query(Employee).filter(
            Employee.employee_code.in_(test_codes)
        ).delete(synchronize_session=False)

        db.commit()

        db.close()
        db_generator.close()

        print("\nTEST RECORDS CLEANED UP")


if __name__ == "__main__":

    run_role_based_approval_test()