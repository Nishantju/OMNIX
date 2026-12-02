from database.connection import get_db

from database.models import (
    Approval,
    InventoryTransfer
)


def check_approval_records():

    db_generator = get_db()
    db = next(db_generator)

    try:

        print("\nAPPROVAL RECORD INSPECTION")
        print("==========================")

        approvals = db.query(Approval).filter(
            Approval.entity_type == "inventory_transfer"
        ).order_by(
            Approval.id.asc()
        ).all()

        for approval in approvals:

            transfer = db.query(InventoryTransfer).filter(
                InventoryTransfer.id == approval.entity_id
            ).first()

            print("\nApproval ID:", approval.id)
            print("Approval Number:", approval.approval_number)
            print("Transfer ID:", approval.entity_id)
            print("Approval Status:", approval.approval_status)
            print("Transfer Exists:", transfer is not None)

            if transfer:
                print("Transfer Number:", transfer.transfer_number)
                print("Transfer Status:", transfer.status)

    finally:

        db.close()
        db_generator.close()


if __name__ == "__main__":
    check_approval_records()