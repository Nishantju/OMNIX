from database.connection import SessionLocal


import uuid

from database.models import (
    Product,
    Warehouse,
    Inventory,
    InventoryTransfer,
    InventoryMovement,
    Approval,
    AuditLog,
    Employee
)

from database.employee_operations import create_employee

from database.operations import (
    create_inventory_transfer,
    approve_inventory_transfer,
    reject_inventory_transfer,
    dispatch_inventory_transfer,
    receive_inventory_transfer,
    get_inventory_transfers,
    get_inventory_transfer_by_number,
    get_transfers_in_transit,
    get_total_inventory_in_transit,
    get_transfer_status_summary
)


def run_test():

    db = SessionLocal()

    created_transfer_ids = []
    created_employee_ids = []

    try:

        print("\n======================================")
        print("OMNIX TRANSFER MONITORING TEST")
        print("======================================")


        # CREATE TEST EMPLOYEES

        print("\nCREATING TEST EMPLOYEES")

        test_suffix = uuid.uuid4().hex[:8].upper()

        engineer = create_employee(
            db=db,
            employee_code=f"ENG-{test_suffix}",
            full_name="Monitoring Test Engineer",
            role="engineer"
        )

        created_employee_ids.append(engineer.id)


        manager = create_employee(
            db=db,
            employee_code=f"MGR-{test_suffix}",
            full_name="Monitoring Test Manager",
            role="manager"
        )

        created_employee_ids.append(manager.id)


        warehouse_staff = create_employee(
            db=db,
            employee_code=f"WH-{test_suffix}",
            full_name="Monitoring Test Warehouse Staff",
            role="warehouse_staff"
        )

        created_employee_ids.append(warehouse_staff.id)

        print("Engineer ID:", engineer.id)
        print("Manager ID:", manager.id)
        print("Warehouse Staff ID:", warehouse_staff.id)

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

        baseline_summary = get_transfer_status_summary(db)

        baseline_transit_quantity = get_total_inventory_in_transit(
            db=db,
            product_id=product.id
        )

        print("\nSOURCE STOCK:", source_before)
        print("DESTINATION STOCK:", destination_before)

        # 2. Create five transfers

        print("\nTEST 1: CREATE FIVE TRANSFERS")

        transfers = []

        for i in range(5):

            transfer = create_inventory_transfer(
            db=db,
            product_id=product.id,
            source_warehouse_id=source.id,
            destination_warehouse_id=destination.id,
            quantity=10,
            requested_by=engineer.id,
            remarks=f"Monitoring test {i + 1}"
        )

            transfers.append(transfer)

            created_transfer_ids.append(transfer.id)

            print(
                f"Transfer {i + 1}: "
                f"{transfer.transfer_number} | {transfer.status}"
            )

        print("Five transfers created: PASSED")

        # 3. Set different transfer statuses

        print("\nTEST 2: SET TRANSFER STATUSES")

        # Transfer 1 remains pending

        # Transfer 2 becomes approved

        approve_inventory_transfer(
            db=db,
            transfer_id=transfers[1].id,
            approved_by=manager.id
        )

        # Transfer 3 becomes in transit

        approve_inventory_transfer(
            db=db,
            transfer_id=transfers[2].id,
            approved_by=manager.id
        )

        dispatch_inventory_transfer(
            db=db,
            transfer_id=transfers[2].id,
            dispatched_by=warehouse_staff.id
        )

        # Transfer 4 becomes completed

        approve_inventory_transfer(
            db=db,
            transfer_id=transfers[3].id,
            approved_by=manager.id
        )

        dispatch_inventory_transfer(
            db=db,
            transfer_id=transfers[3].id,
            dispatched_by=warehouse_staff.id
        )

        receive_inventory_transfer(
            db=db,
            transfer_id=transfers[3].id,
            received_by=warehouse_staff.id
        )
        # Transfer 5 becomes rejected

        reject_inventory_transfer(
            db=db,
            transfer_id=transfers[4].id,
            rejected_by=manager.id,
            rejection_reason="Monitoring rejection test"
        )

        expected_statuses = [
            "pending_approval",
            "approved",
            "in_transit",
            "completed",
            "rejected"
        ]

        for transfer, expected_status in zip(
            transfers,
            expected_statuses
        ):

            db.refresh(transfer)

            assert transfer.status == expected_status

            print(
                transfer.transfer_number,
                "->",
                transfer.status
            )

        print("All five statuses verified: PASSED")

        # 4. Test transfer listing

        print("\nTEST 3: RETRIEVE ALL TRANSFERS")

        all_transfers = get_inventory_transfers(db)

        assert all(
            any(t.id == transfer.id for t in all_transfers)
            for transfer in transfers
        )

        print("Transfer listing: PASSED")

        # 5. Test status filtering

        print("\nTEST 4: FILTER TRANSFERS BY STATUS")

        pending_transfers = get_inventory_transfers(
            db=db,
            status="pending_approval"
        )

        assert any(
            t.id == transfers[0].id
            for t in pending_transfers
        )

        print("Pending transfer filtering: PASSED")

        # 6. Test transfer number search

        print("\nTEST 5: SEARCH BY TRANSFER NUMBER")

        searched_transfer = get_inventory_transfer_by_number(
            db=db,
            transfer_number=transfers[0].transfer_number
        )

        assert searched_transfer is not None
        assert searched_transfer.id == transfers[0].id

        print("Transfer number search: PASSED")

        # 7. Test in-transit monitoring

        print("\nTEST 6: MONITOR IN-TRANSIT TRANSFERS")

        in_transit_transfers = get_transfers_in_transit(db)

        assert any(
            t.id == transfers[2].id
            for t in in_transit_transfers
        )

        assert not any(
            t.id == transfers[3].id
            for t in in_transit_transfers
        )

        print("In-transit filtering: PASSED")

        # 8. Test total inventory in transit

        print("\nTEST 7: CALCULATE INVENTORY IN TRANSIT")

        transit_quantity = get_total_inventory_in_transit(
            db=db,
            product_id=product.id
        )

        assert transit_quantity == baseline_transit_quantity + 10

        print("Product A in transit:", transit_quantity)

        print("In-transit quantity calculation: PASSED")

        # 9. Test status summary

        print("\nTEST 8: TRANSFER STATUS SUMMARY")

        summary = get_transfer_status_summary(db)

        print("\nTRANSFER DASHBOARD")

        for status, count in summary.items():

            print(f"{status}: {count}")

        for status in expected_statuses:

            assert summary[status] >= baseline_summary[status] + 1

        assert summary["total"] == baseline_summary["total"] + 5

        print("Status summary calculation: PASSED")

        print("\nALL MONITORING TESTS PASSED")

    except Exception as error:

        db.rollback()

        print("\nTEST FAILED:", error)

        raise

    finally:

        # Restore inventory modified by dispatched/completed test transfers

        for transfer_id in created_transfer_ids:

            transfer = db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer_id
            ).first()

            if transfer and transfer.status in [
                "in_transit",
                "completed"
            ]:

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


            db.query(Approval).filter(
                Approval.entity_type == "inventory_transfer",
                Approval.entity_id == transfer_id
            ).delete(synchronize_session=False)

            db.query(AuditLog).filter(
                AuditLog.entity_type == "inventory_transfer",
                AuditLog.entity_id == transfer_id
            ).delete(synchronize_session=False)



            db.query(InventoryMovement).filter(
                InventoryMovement.reference_type == "inventory_transfer",
                InventoryMovement.reference_id == transfer_id
            ).delete(synchronize_session=False)

            db.query(InventoryTransfer).filter(
                InventoryTransfer.id == transfer_id
            ).delete(synchronize_session=False)

        for employee_id in created_employee_ids:

            db.query(Employee).filter(
                Employee.id == employee_id
            ).delete(synchronize_session=False)

        db.commit()

        db.close()


if __name__ == "__main__":
    run_test()