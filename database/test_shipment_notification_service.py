from datetime import datetime, timedelta, timezone
import uuid

from database.connection import SessionLocal

from database.models import (
    Employee,
    Driver,
    Vehicle,
    Route,
    Order,
    Shipment,
    VehicleAssignment,
    Notification
)

from database.shipment_notification_service import (
    notify_approaching_deadlines,
    notify_delayed_shipments,
    notify_shipment_delivered,
    process_shipment_notifications
)


def test_shipment_notification_service():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    employees = []
    drivers = []
    vehicles = []
    routes = []
    shipments = []
    assignments = []
    orders = []

    shipment_ids = []

    print("\n==========================================")
    print("OMNIX SHIPMENT NOTIFICATION SERVICE TEST")
    print("==========================================")

    try:

        # ==================================================
        # TEST DATA CREATION
        # ==================================================

        current_time = datetime.now(timezone.utc)

        # --------------------------------------------------
        # CREATE EMPLOYEES
        # --------------------------------------------------

        admin = Employee(
            employee_code=f"SN-ADMIN-{token}",
            full_name=f"Notification Admin {token}",
            email=f"sn-admin-{token}@test.com",
            role="admin",
            status="active"
        )

        manager = Employee(
            employee_code=f"SN-MANAGER-{token}",
            full_name=f"Notification Manager {token}",
            email=f"sn-manager-{token}@test.com",
            role="manager",
            status="active"
        )

        dispatcher = Employee(
            employee_code=f"SN-DISPATCHER-{token}",
            full_name=f"Notification Dispatcher {token}",
            email=f"sn-dispatcher-{token}@test.com",
            role="dispatcher",
            status="active"
        )

        driver_employee = Employee(
            employee_code=f"SN-DRIVER-{token}",
            full_name=f"Notification Driver {token}",
            email=f"sn-driver-{token}@test.com",
            role="driver",
            status="active"
        )

        db.add_all([
            admin,
            manager,
            dispatcher,
            driver_employee
        ])

        db.flush()

        employees.extend([
            admin,
            manager,
            dispatcher,
            driver_employee
        ])

        # --------------------------------------------------
        # CREATE DRIVER
        # --------------------------------------------------

        driver = Driver(
            employee_id=driver_employee.id,
            license_number=f"SN-LIC-{token}",
            license_expiry=current_time + timedelta(days=365),
            license_category="Heavy",
            experience_years=5,
            status="assigned"
        )

        db.add(driver)
        db.flush()

        drivers.append(driver)

        # --------------------------------------------------
        # CREATE ROUTES
        # --------------------------------------------------

        route_approaching = Route(
            route_code=f"SN-RT1-{token}",
            origin="Warehouse A",
            destination="Market A",
            distance_km=60,
            estimated_duration_hours=1,
            route_type="standard",
            status="active"
        )

        route_projected = Route(
            route_code=f"SN-RT2-{token}",
            origin="Warehouse B",
            destination="Market B",
            distance_km=120,
            estimated_duration_hours=2,
            route_type="standard",
            status="active"
        )

        route_overdue = Route(
            route_code=f"SN-RT3-{token}",
            origin="Warehouse C",
            destination="Market C",
            distance_km=180,
            estimated_duration_hours=3,
            route_type="standard",
            status="active"
        )

        db.add_all([
            route_approaching,
            route_projected,
            route_overdue
        ])

        db.flush()

        routes.extend([
            route_approaching,
            route_projected,
            route_overdue
        ])

        # --------------------------------------------------
        # CREATE VEHICLES
        # --------------------------------------------------

        vehicle_approaching = Vehicle(
            vehicle_number=f"SN-V1-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=60,
            status="assigned",
            maintenance_status="operational"
        )

        vehicle_projected = Vehicle(
            vehicle_number=f"SN-V2-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=60,
            status="assigned",
            maintenance_status="operational"
        )

        vehicle_overdue = Vehicle(
            vehicle_number=f"SN-V3-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=60,
            status="assigned",
            maintenance_status="operational"
        )

        db.add_all([
            vehicle_approaching,
            vehicle_projected,
            vehicle_overdue
        ])

        db.flush()

        vehicles.extend([
            vehicle_approaching,
            vehicle_projected,
            vehicle_overdue
        ])

        # --------------------------------------------------
        # CREATE ORDERS
        # --------------------------------------------------

        order_approaching = Order(
            order_number=f"SN-ORD1-{token}",
            status="shipped",
            total_amount=1000
        )

        order_projected = Order(
            order_number=f"SN-ORD2-{token}",
            status="shipped",
            total_amount=1000
        )

        order_overdue = Order(
            order_number=f"SN-ORD3-{token}",
            status="shipped",
            total_amount=1000
        )

        order_delivered = Order(
            order_number=f"SN-ORD4-{token}",
            status="delivered",
            total_amount=1000
        )

        db.add_all([
            order_approaching,
            order_projected,
            order_overdue,
            order_delivered
        ])

        db.flush()

        orders.extend([
            order_approaching,
            order_projected,
            order_overdue,
            order_delivered
        ])

        # ==================================================
        # CREATE FOUR SHIPMENTS
        # ==================================================

        # --------------------------------------------------
        # SHIPMENT A: APPROACHING DEADLINE
        # --------------------------------------------------

        shipment_a = Shipment(
            shipment_number=f"SN-SHP1-{token}",
            order_id=order_approaching.id,
            vehicle_id=vehicle_approaching.id,
            route_id=route_approaching.id,
            origin="Warehouse A",
            destination="Market A",
            dispatch_date=current_time,
            expected_delivery_date=(
                current_time + timedelta(hours=1.5)
            ),
            status="in_transit",
            total_weight=100,
            total_volume=10
        )

        # ETA = current time + 1 hour.
        # Deadline = current time + 1.5 hours.
        # Expected: approaching deadline, not delayed.

        # --------------------------------------------------
        # SHIPMENT B: PROJECTED DELAY
        # --------------------------------------------------

        shipment_b = Shipment(
            shipment_number=f"SN-SHP2-{token}",
            order_id=order_projected.id,
            vehicle_id=vehicle_projected.id,
            route_id=route_projected.id,
            origin="Warehouse B",
            destination="Market B",
            dispatch_date=current_time,
            expected_delivery_date=(
                current_time + timedelta(hours=1)
            ),
            status="in_transit",
            total_weight=150,
            total_volume=15
        )

        # ETA = current time + 2 hours.
        # Deadline = current time + 1 hour.
        # Expected: projected delay.

        # --------------------------------------------------
        # SHIPMENT C: OVERDUE
        # --------------------------------------------------

        shipment_c = Shipment(
            shipment_number=f"SN-SHP3-{token}",
            order_id=order_overdue.id,
            vehicle_id=vehicle_overdue.id,
            route_id=route_overdue.id,
            origin="Warehouse C",
            destination="Market C",
            dispatch_date=(
                current_time - timedelta(hours=5)
            ),
            expected_delivery_date=(
                current_time - timedelta(hours=1)
            ),
            status="in_transit",
            total_weight=200,
            total_volume=20
        )

        # ETA = current time - 2 hours.
        # Deadline = current time - 1 hour.
        # Expected: overdue.

        # --------------------------------------------------
        # SHIPMENT D: DELIVERED
        # --------------------------------------------------

        shipment_d = Shipment(
            shipment_number=f"SN-SHP4-{token}",
            order_id=order_delivered.id,
            origin="Warehouse D",
            destination="Market D",
            dispatch_date=(
                current_time - timedelta(hours=3)
            ),
            actual_delivery_date=current_time,
            status="delivered",
            total_weight=100,
            total_volume=10
        )

        db.add_all([
            shipment_a,
            shipment_b,
            shipment_c,
            shipment_d
        ])

        db.flush()

        shipments.extend([
            shipment_a,
            shipment_b,
            shipment_c,
            shipment_d
        ])

        shipment_ids = [
            shipment.id for shipment in shipments
        ]

        # --------------------------------------------------
        # COMPLETED ASSIGNMENT FOR DELIVERED SHIPMENT
        # --------------------------------------------------

        assignment = VehicleAssignment(
            vehicle_id=vehicle_approaching.id,
            driver_id=driver.id,
            shipment_id=shipment_d.id,
            assignment_start=(
                current_time - timedelta(hours=3)
            ),
            assignment_end=current_time,
            status="completed"
        )

        db.add(assignment)
        db.flush()

        assignments.append(assignment)

        db.commit()

        print("\nTEST DATA CREATION: PASSED")
        print("Employees:", len(employees))
        print("Shipments:", len(shipments))

        # ==================================================
        # TEST 1: APPROACHING DEADLINE
        # ==================================================

        print("\nTEST 1: APPROACHING DEADLINE NOTIFICATIONS")

        approaching_notifications = notify_approaching_deadlines(
            db=db,
            threshold_hours=2
        )

        approaching_records = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_a.id,
            Notification.notification_type == (
                "shipment_approaching_deadline"
            )
        ).all()

        approaching_recipients = {
            notification.employee_id
            for notification in approaching_records
        }

        assert manager.id in approaching_recipients
        assert dispatcher.id in approaching_recipients

        assert admin.id not in approaching_recipients
        assert driver_employee.id not in approaching_recipients

        assert all(
            notification.priority == "normal"
            for notification in approaching_records
        )

        print(
            "Notifications created:",
            len(approaching_records)
        )

        print("Manager notified: PASSED")
        print("Dispatcher notified: PASSED")
        print("Approaching deadline event: PASSED")

        # ==================================================
        # TEST 2: PROJECTED DELAY
        # ==================================================

        print("\nTEST 2: PROJECTED DELAY NOTIFICATIONS")

        delayed_notifications = notify_delayed_shipments(db)

        projected_records = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_b.id,
            Notification.notification_type == (
                "shipment_projected_delay"
            )
        ).all()

        projected_recipients = {
            notification.employee_id
            for notification in projected_records
        }

        assert admin.id in projected_recipients
        assert manager.id in projected_recipients
        assert dispatcher.id in projected_recipients

        assert driver_employee.id not in projected_recipients

        assert all(
            notification.priority == "high"
            for notification in projected_records
        )

        print(
            "Notifications created:",
            len(projected_records)
        )

        print("Management recipients: PASSED")
        print("High priority: PASSED")
        print("PROJECTED DELAY: PASSED")

        # ==================================================
        # TEST 3: OVERDUE SHIPMENT
        # ==================================================

        print("\nTEST 3: OVERDUE NOTIFICATIONS")

        overdue_records = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_c.id,
            Notification.notification_type == "shipment_overdue"
        ).all()

        overdue_recipients = {
            notification.employee_id
            for notification in overdue_records
        }

        assert admin.id in overdue_recipients
        assert manager.id in overdue_recipients
        assert dispatcher.id in overdue_recipients

        assert all(
            notification.priority == "critical"
            for notification in overdue_records
        )

        print(
            "Notifications created:",
            len(overdue_records)
        )

        print("Management recipients: PASSED")
        print("Critical priority: PASSED")
        print("OVERDUE NOTIFICATIONS: PASSED")

        # ==================================================
        # TEST 4: DELIVERY NOTIFICATION
        # ==================================================

        print("\nTEST 4: SHIPMENT DELIVERY NOTIFICATIONS")

        delivery_notifications = notify_shipment_delivered(
            db=db,
            shipment_id=shipment_d.id
        )

        delivered_records = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_d.id,
            Notification.notification_type == "shipment_delivered"
        ).all()

        delivered_recipients = {
            notification.employee_id
            for notification in delivered_records
        }

        assert admin.id in delivered_recipients
        assert manager.id in delivered_recipients
        assert dispatcher.id in delivered_recipients
        assert driver_employee.id in delivered_recipients

        assert all(
            notification.priority == "normal"
            for notification in delivered_records
        )

        print(
            "Notifications created:",
            len(delivered_records)
        )

        print("Admin notified: PASSED")
        print("Manager notified: PASSED")
        print("Dispatcher notified: PASSED")
        print("Assigned driver notified: PASSED")

        print("DELIVERY NOTIFICATIONS: PASSED")

        # ==================================================
        # TEST 5: DUPLICATE PREVENTION
        # ==================================================

        print("\nTEST 5: DUPLICATE NOTIFICATION PREVENTION")

        first_count = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_b.id,
            Notification.notification_type == (
                "shipment_projected_delay"
            )
        ).count()

        notify_delayed_shipments(db)

        second_count = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_b.id,
            Notification.notification_type == (
                "shipment_projected_delay"
            )
        ).count()

        assert first_count == second_count

        print("Before second check:", first_count)
        print("After second check:", second_count)

        print("DUPLICATE PREVENTION: PASSED")

        # ==================================================
        # TEST 6: DELIVERED NOTIFICATION DUPLICATE
        # ==================================================

        print("\nTEST 6: DUPLICATE DELIVERY NOTIFICATION")

        first_delivery_count = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_d.id,
            Notification.notification_type == "shipment_delivered"
        ).count()

        notify_shipment_delivered(
            db=db,
            shipment_id=shipment_d.id
        )

        second_delivery_count = db.query(Notification).filter(
            Notification.reference_type == "shipment",
            Notification.reference_id == shipment_d.id,
            Notification.notification_type == "shipment_delivered"
        ).count()

        assert first_delivery_count == second_delivery_count

        print("Before second check:", first_delivery_count)
        print("After second check:", second_delivery_count)

        print("DELIVERY DUPLICATE PREVENTION: PASSED")

        # ==================================================
        # TEST 7: INVALID SHIPMENT
        # ==================================================

        print("\nTEST 7: INVALID SHIPMENT VALIDATION")

        invalid_shipment_blocked = False

        try:

            notify_shipment_delivered(
                db=db,
                shipment_id=-999999
            )

        except ValueError as error:

            invalid_shipment_blocked = True

            print("Invalid shipment blocked:", error)

        assert invalid_shipment_blocked

        print("INVALID SHIPMENT VALIDATION: PASSED")

        # ==================================================
        # TEST 8: NON-DELIVERED SHIPMENT
        # ==================================================

        print("\nTEST 8: NON-DELIVERED SHIPMENT VALIDATION")

        non_delivered_blocked = False

        try:

            notify_shipment_delivered(
                db=db,
                shipment_id=shipment_a.id
            )

        except ValueError as error:

            non_delivered_blocked = True

            print("Non-delivered shipment blocked:", error)

        assert non_delivered_blocked

        print("NON-DELIVERED VALIDATION: PASSED")

        # ==================================================
        # FINAL RESULT
        # ==================================================

        print("\n==========================================")
        print("ALL SHIPMENT NOTIFICATION TESTS PASSED")
        print("==========================================")

    except Exception:

        db.rollback()
        raise

    finally:

        # ==================================================
        # TEST CLEANUP
        # ==================================================

        if shipment_ids:

            db.query(Notification).filter(
                Notification.reference_type == "shipment",
                Notification.reference_id.in_(shipment_ids)
            ).delete(synchronize_session=False)

            db.query(VehicleAssignment).filter(
                VehicleAssignment.shipment_id.in_(shipment_ids)
            ).delete(synchronize_session=False)

            db.query(Shipment).filter(
                Shipment.id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        if orders:

            db.query(Order).filter(
                Order.id.in_([
                    order.id for order in orders
                ])
            ).delete(synchronize_session=False)

        if drivers:

            db.query(Driver).filter(
                Driver.id.in_([
                    driver.id for driver in drivers
                ])
            ).delete(synchronize_session=False)

        if vehicles:

            db.query(Vehicle).filter(
                Vehicle.id.in_([
                    vehicle.id for vehicle in vehicles
                ])
            ).delete(synchronize_session=False)

        if routes:

            db.query(Route).filter(
                Route.id.in_([
                    route.id for route in routes
                ])
            ).delete(synchronize_session=False)

        if employees:

            db.query(Employee).filter(
                Employee.id.in_([
                    employee.id for employee in employees
                ])
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":

    test_shipment_notification_service()