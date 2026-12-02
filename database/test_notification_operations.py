import uuid

from database.connection import SessionLocal

from database.models import Employee, Notification

from database.employee_operations import create_employee

from database.notification_operations import (
    create_notification,
    create_notifications_for_roles,
    get_notifications,
    mark_notification_as_read,
    mark_all_notifications_as_read,
    get_unread_notification_count
)


def test_notification_operations():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    employees = []
    employee_ids = []
    notification_ids = []

    print("\n==========================================")
    print("OMNIX NOTIFICATION OPERATIONS TEST")
    print("==========================================")

    try:

        # ==========================================
        # TEST DATA CREATION
        # ==========================================

        admin = create_employee(
            db,
            employee_code=f"NOT-ADMIN-{token}",
            full_name="Notification Test Admin",
            role="admin",
            email=f"not-admin-{token}@test.com"
        )

        manager = create_employee(
            db,
            employee_code=f"NOT-MANAGER-{token}",
            full_name="Notification Test Manager",
            role="manager",
            email=f"not-manager-{token}@test.com"
        )

        dispatcher = create_employee(
            db,
            employee_code=f"NOT-DISPATCH-{token}",
            full_name="Notification Test Dispatcher",
            role="dispatcher",
            email=f"not-dispatch-{token}@test.com"
        )

        driver = create_employee(
            db,
            employee_code=f"NOT-DRIVER-{token}",
            full_name="Notification Test Driver",
            role="driver",
            email=f"not-driver-{token}@test.com"
        )

        employees = [
            admin,
            manager,
            dispatcher,
            driver
        ]

        employee_ids = [
            employee.id for employee in employees
        ]

        print("\nTEST DATA CREATION: PASSED")
        print("Employees created:", len(employees))

        # ==========================================
        # TEST 1: CREATE SINGLE NOTIFICATION
        # ==========================================

        print("\nTEST 1: SINGLE NOTIFICATION CREATION")

        notification = create_notification(
            db,
            employee_id=admin.id,
            title="Shipment Dispatched",
            message="A shipment has left the warehouse.",
            notification_type="shipment_dispatch",
            priority="high"
        )

        notification_ids.append(notification.id)

        assert notification.employee_id == admin.id
        assert notification.title == "Shipment Dispatched"
        assert notification.is_read is False
        assert notification.priority == "high"

        print("Notification ID:", notification.id)
        print("Recipient:", admin.full_name)
        print("SINGLE NOTIFICATION: PASSED")

        # ==========================================
        # TEST 2: ROLE-BASED NOTIFICATIONS
        # ==========================================

        print("\nTEST 2: ROLE-BASED NOTIFICATIONS")

        role_notifications = create_notifications_for_roles(
            db,
            roles=["manager", "dispatcher"],
            title="Shipment Delay Alert",
            message="A shipment is expected to arrive late.",
            notification_type="shipment_delay",
            priority="high"
        )

        notification_ids.extend(
            notification.id
            for notification in role_notifications
        )

        assert len(role_notifications) == 2

        recipient_ids = {
            notification.employee_id
            for notification in role_notifications
        }

        assert recipient_ids == {
            manager.id,
            dispatcher.id
        }

        print("Role notifications created:", len(role_notifications))
        print("ROLE-BASED NOTIFICATIONS: PASSED")

        # ==========================================
        # TEST 3: RETRIEVE NOTIFICATIONS
        # ==========================================

        print("\nTEST 3: NOTIFICATION RETRIEVAL")

        admin_notifications = get_notifications(
            db,
            employee_id=admin.id
        )

        assert len(admin_notifications) == 1

        print("Admin notifications:", len(admin_notifications))
        print("NOTIFICATION RETRIEVAL: PASSED")

        # ==========================================
        # TEST 4: UNREAD NOTIFICATION COUNT
        # ==========================================

        print("\nTEST 4: UNREAD NOTIFICATION COUNT")

        manager_unread = get_unread_notification_count(
            db,
            manager.id
        )

        assert manager_unread == 1

        print("Manager unread notifications:", manager_unread)
        print("UNREAD COUNT: PASSED")

        # ==========================================
        # TEST 5: MARK ONE NOTIFICATION AS READ
        # ==========================================

        print("\nTEST 5: MARK NOTIFICATION AS READ")

        manager_notification = role_notifications[0]

        read_notification = mark_notification_as_read(
            db,
            notification_id=manager_notification.id,
            employee_id=manager_notification.employee_id
        )

        assert read_notification.is_read is True

        remaining_unread = get_unread_notification_count(
            db,
            manager.id
        )

        assert remaining_unread == 0

        print("Notification marked as read.")
        print("Remaining unread:", remaining_unread)
        print("MARK AS READ: PASSED")

        # ==========================================
        # TEST 6: EMPLOYEE ACCESS RESTRICTION
        # ==========================================

        print("\nTEST 6: EMPLOYEE ACCESS RESTRICTION")

        try:

            mark_notification_as_read(
                db,
                notification_id=notification.id,
                employee_id=driver.id
            )

            raise AssertionError(
                "Unauthorized notification access was allowed."
            )

        except PermissionError as error:

            print("Unauthorized access blocked:", error)

        print("EMPLOYEE ACCESS RESTRICTION: PASSED")

        # ==========================================
        # TEST 7: MARK ALL NOTIFICATIONS AS READ
        # ==========================================

        print("\nTEST 7: MARK ALL NOTIFICATIONS AS READ")

        driver_notification_1 = create_notification(
            db,
            employee_id=driver.id,
            title="Delivery Assignment",
            message="You have received a delivery assignment.",
            notification_type="shipment_assignment"
        )

        driver_notification_2 = create_notification(
            db,
            employee_id=driver.id,
            title="Delivery Reminder",
            message="Please check your assigned shipment.",
            notification_type="shipment_reminder"
        )

        notification_ids.extend([
            driver_notification_1.id,
            driver_notification_2.id
        ])

        updated_count = mark_all_notifications_as_read(
            db,
            employee_id=driver.id
        )

        assert updated_count == 2

        assert get_unread_notification_count(
            db,
            driver.id
        ) == 0

        print("Notifications marked as read:", updated_count)
        print("MARK ALL AS READ: PASSED")

        # ==========================================
        # TEST 8: UNREAD-ONLY FILTER
        # ==========================================

        print("\nTEST 8: UNREAD-ONLY FILTER")

        unread_notifications = get_notifications(
            db,
            employee_id=driver.id,
            unread_only=True
        )

        assert len(unread_notifications) == 0

        print("Unread notifications:", len(unread_notifications))
        print("UNREAD-ONLY FILTER: PASSED")

        # ==========================================
        # TEST 9: INVALID EMPLOYEE
        # ==========================================

        print("\nTEST 9: INVALID EMPLOYEE VALIDATION")

        try:

            create_notification(
                db,
                employee_id=-999999,
                title="Invalid Notification",
                message="This should not be created.",
                notification_type="test"
            )

            raise AssertionError(
                "Notification for nonexistent employee was allowed."
            )

        except ValueError as error:

            print("Invalid employee blocked:", error)

        print("INVALID EMPLOYEE VALIDATION: PASSED")

        # ==========================================
        # FINAL RESULT
        # ==========================================

        print("\n==========================================")
        print("ALL NOTIFICATION TESTS PASSED")
        print("==========================================")

    finally:

        db.rollback()

        # Delete test notifications first.
        if notification_ids:

            db.query(Notification).filter(
                Notification.id.in_(notification_ids)
            ).delete(synchronize_session=False)

        # Delete only employees created by this test.
        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":

    test_notification_operations()