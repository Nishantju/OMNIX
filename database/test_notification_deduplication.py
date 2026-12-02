import uuid

from database.connection import SessionLocal
from database.models import Employee, Notification

from database.employee_operations import create_employee
from database.notification_operations import (
    create_notification,
    create_notifications_for_roles,
    get_existing_notification,
)


def test_notification_deduplication():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    employee_ids = []
    notification_ids = []

    print("\n==========================================")
    print("OMNIX NOTIFICATION DEDUPLICATION TEST")
    print("==========================================")

    try:
        # --------------------------------------------------
        # TEST DATA CREATION
        # --------------------------------------------------

        admin = create_employee(
            db=db,
            employee_code=f"DEDUP-ADMIN-{token}",
            full_name=f"Dedup Admin {token}",
            role="admin"
        )

        manager = create_employee(
            db=db,
            employee_code=f"DEDUP-MANAGER-{token}",
            full_name=f"Dedup Manager {token}",
            role="manager"
        )

        dispatcher = create_employee(
            db=db,
            employee_code=f"DEDUP-DISPATCHER-{token}",
            full_name=f"Dedup Dispatcher {token}",
            role="dispatcher"
        )

        employee_ids.extend([
            admin.id,
            manager.id,
            dispatcher.id
        ])

        print("\nTEST DATA CREATION: PASSED")

        shipment_id = 900000 + int(token[:6], 16)

        # --------------------------------------------------
        # TEST 1: INDIVIDUAL DUPLICATE PREVENTION
        # --------------------------------------------------

        print("\nTEST 1: INDIVIDUAL DUPLICATE PREVENTION")

        first_notification = create_notification(
            db=db,
            employee_id=admin.id,
            title="Shipment Delay Alert",
            message="Shipment is projected to arrive late.",
            notification_type="shipment_projected_delay",
            priority="high",
            reference_type="shipment",
            reference_id=shipment_id
        )

        second_notification = create_notification(
            db=db,
            employee_id=admin.id,
            title="Shipment Delay Alert",
            message="Shipment is projected to arrive late.",
            notification_type="shipment_projected_delay",
            priority="high",
            reference_type="shipment",
            reference_id=shipment_id
        )

        assert first_notification.id == second_notification.id

        existing = get_existing_notification(
            db=db,
            employee_id=admin.id,
            notification_type="shipment_projected_delay",
            reference_type="shipment",
            reference_id=shipment_id
        )

        assert existing is not None
        assert existing.id == first_notification.id

        notification_ids.append(first_notification.id)

        print("First notification ID:", first_notification.id)
        print("Second notification ID:", second_notification.id)
        print("Duplicate notification blocked: PASSED")

        # --------------------------------------------------
        # TEST 2: DIFFERENT SHIPMENTS ALLOW DIFFERENT ALERTS
        # --------------------------------------------------

        print("\nTEST 2: DIFFERENT SHIPMENT REFERENCES")

        another_notification = create_notification(
            db=db,
            employee_id=admin.id,
            title="Shipment Delay Alert",
            message="Another shipment is projected to arrive late.",
            notification_type="shipment_projected_delay",
            priority="high",
            reference_type="shipment",
            reference_id=shipment_id + 1
        )

        assert another_notification.id != first_notification.id

        notification_ids.append(another_notification.id)

        print("Different shipment notification created: PASSED")

        # --------------------------------------------------
        # TEST 3: ROLE-BASED DUPLICATE PREVENTION
        # --------------------------------------------------

        print("\nTEST 3: ROLE-BASED DUPLICATE PREVENTION")

        first_batch = create_notifications_for_roles(
            db=db,
            roles=["manager", "dispatcher"],
            title="Shipment Overdue",
            message="Shipment has passed its expected delivery deadline.",
            notification_type="shipment_overdue",
            priority="critical",
            reference_type="shipment",
            reference_id=shipment_id
        )

        second_batch = create_notifications_for_roles(
            db=db,
            roles=["manager", "dispatcher"],
            title="Shipment Overdue",
            message="Shipment has passed its expected delivery deadline.",
            notification_type="shipment_overdue",
            priority="critical",
            reference_type="shipment",
            reference_id=shipment_id
        )

        assert len(first_batch) == 2
        assert len(second_batch) == 0

        notification_ids.extend(
            notification.id for notification in first_batch
        )

        print("First batch notifications:", len(first_batch))
        print("Second batch notifications:", len(second_batch))
        print("Role-based duplicate prevention: PASSED")

        # --------------------------------------------------
        # TEST 4: DIFFERENT EVENT TYPES REMAIN INDEPENDENT
        # --------------------------------------------------

        print("\nTEST 4: DIFFERENT EVENT TYPES")

        different_event = create_notification(
            db=db,
            employee_id=admin.id,
            title="Shipment Overdue",
            message="Shipment is now overdue.",
            notification_type="shipment_overdue",
            priority="critical",
            reference_type="shipment",
            reference_id=shipment_id
        )

        assert different_event.id != first_notification.id

        notification_ids.append(different_event.id)

        print("Different event notification created: PASSED")

        # --------------------------------------------------
        # FINAL VERIFICATION
        # --------------------------------------------------

        print("\n==========================================")
        print("ALL DEDUPLICATION TESTS PASSED")
        print("==========================================")

    except Exception:
        db.rollback()
        raise

    finally:
        # --------------------------------------------------
        # TEST CLEANUP
        # --------------------------------------------------

        if notification_ids:
            db.query(Notification).filter(
                Notification.id.in_(notification_ids)
            ).delete(synchronize_session=False)

        if employee_ids:
            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_notification_deduplication()