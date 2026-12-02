from datetime import datetime, timedelta, timezone
import uuid

from database.connection import SessionLocal

from database.models import (
    Order,
    Shipment,
    ShipmentItem,
    Vehicle,
    Driver,
    Employee,
    VehicleAssignment,
    Route,
    AuditLog
)

from database.shipment_operations import dispatch_shipment


def test_shipment_dispatch():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    employee = None
    dispatcher = None
    driver = None
    vehicle = None
    order = None
    shipment = None
    assignment = None
    route = None

    try:

        print("\n======================================")
        print("OMNIX SHIPMENT DISPATCH TEST")
        print("======================================")

        # Create driver employee.

        employee = Employee(
            employee_code=f"DISP-DRV-{token}",
            full_name=f"Dispatch Driver {token}",
            email=f"dispatch-driver-{token}@test.com",
            department="Transportation",
            designation="Driver",
            role="driver",
            status="active"
        )

        db.add(employee)
        db.flush()

        # Create authorized dispatcher.

        dispatcher = Employee(
            employee_code=f"DISP-MGR-{token}",
            full_name=f"Test Dispatcher {token}",
            email=f"dispatcher-{token}@test.com",
            department="Transportation",
            designation="Dispatcher",
            role="dispatcher",
            status="active"
        )

        db.add(dispatcher)
        db.flush()

        # Create driver.

        driver = Driver(
            employee_id=employee.id,
            license_number=f"LIC-{token}",
            license_expiry=(
                datetime.now(timezone.utc) + timedelta(days=365)
            ),
            license_category="Heavy",
            experience_years=5,
            status="available"
        )

        db.add(driver)

        # Create vehicle.

        vehicle = Vehicle(
            vehicle_number=f"DISP-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=50,
            status="assigned",
            maintenance_status="operational"
        )

        db.add(vehicle)

        # Create order.

        order = Order(
            order_number=f"ORD-DISP-{token}",
            status="fulfilled",
            total_amount=1000
        )

        db.add(order)
        db.flush()

        # Create route.

        route = Route(
            route_code=f"RT-DISP-{token}",
            origin="Warehouse",
            destination="Market",
            distance_km=150,
            estimated_duration_hours=3,
            route_type="standard",
            status="active"
        )

        db.add(route)
        db.flush()

        # Create assigned shipment.

        shipment = Shipment(
            shipment_number=f"SHP-DISP-{token}",
            order_id=order.id,
            vehicle_id=vehicle.id,
            route_id=route.id,
            origin="Warehouse",
            destination="Market",
            status="assigned",
            total_weight=100,
            total_volume=10
        )

        db.add(shipment)
        db.flush()

        # Create vehicle assignment.

        assignment = VehicleAssignment(
            vehicle_id=vehicle.id,
            driver_id=driver.id,
            shipment_id=shipment.id,
            assignment_start=datetime.now(timezone.utc),
            status="assigned"
        )

        driver.status = "assigned"

        db.add(assignment)
        db.commit()

        print("Test data creation: PASSED")

        # TEST 1: Unauthorized dispatch.

        print("\nTEST 1: UNAUTHORIZED DISPATCH")

        try:

            dispatch_shipment(
                db,
                shipment.id,
                employee.id
            )

            raise AssertionError(
                "Driver was allowed to dispatch a shipment."
            )

        except PermissionError as error:

            print("UNAUTHORIZED DISPATCH: BLOCKED -", error)

        db.refresh(shipment)
        db.refresh(assignment)

        assert shipment.status == "assigned"
        assert assignment.status == "assigned"

        print("Unauthorized dispatch: PASSED")

        # TEST 2: Dispatch without a route must be blocked.

        print("\nTEST 2: MISSING ROUTE")

        shipment.route_id = None
        db.commit()

        try:

            dispatch_shipment(
                db,
                shipment.id,
                dispatcher.id
            )

            raise AssertionError(
                "Shipment without a route was dispatched."
            )

        except ValueError as error:

            print("MISSING ROUTE: BLOCKED -", error)

        db.refresh(shipment)

        assert shipment.status == "assigned"

        # Restore route assignment.

        shipment.route_id = route.id
        db.commit()

        # TEST 3: Inactive route must be blocked.

        print("\nTEST 3: INACTIVE ROUTE")

        route.status = "inactive"
        db.commit()

        try:

            dispatch_shipment(
                db,
                shipment.id,
                dispatcher.id
            )

            raise AssertionError(
                "Shipment with an inactive route was dispatched."
            )

        except ValueError as error:

            print("INACTIVE ROUTE: BLOCKED -", error)

        db.refresh(shipment)
        db.refresh(route)

        assert shipment.status == "assigned"

        # Restore active route.

        route.status = "active"
        db.commit()

        # TEST 4: Successful dispatch.

        print("\nTEST 4: SUCCESSFUL DISPATCH")

        result = dispatch_shipment(
            db,
            shipment.id,
            dispatcher.id
        )

        assert result["status"] == "SUCCESS"

        db.refresh(shipment)
        db.refresh(assignment)

        assert shipment.status == "in_transit"
        assert assignment.status == "in_progress"
        assert shipment.dispatch_date is not None

        print("SUCCESSFUL DISPATCH: PASSED")

        # TEST 5: Dispatch audit log.

        print("\nTEST 5: DISPATCH AUDIT LOG")

        audit = (
            db.query(AuditLog)
            .filter(
                AuditLog.employee_id == dispatcher.id,
                AuditLog.action == "shipment_dispatched",
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id == shipment.id
            )
            .first()
        )

        assert audit is not None
        assert audit.previous_value == "assigned"
        assert audit.new_value == "in_transit"

        print("Dispatch audit log: PASSED")

        # TEST 6: Duplicate dispatch blocked.

        print("\nTEST 6: DUPLICATE DISPATCH")

        try:

            dispatch_shipment(
                db,
                shipment.id,
                dispatcher.id
            )

            raise AssertionError(
                "Duplicate dispatch was accepted."
            )

        except ValueError as error:

            print("DUPLICATE DISPATCH: BLOCKED -", error)

        # TEST 7: Order status updated.

        print("\nTEST 7: ORDER STATUS UPDATE")

        db.refresh(order)

        assert order.status == "shipped"

        print("ORDER STATUS UPDATE: PASSED")

        print("\n======================================")
        print("ALL DISPATCH TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        # Remove audit records first.

        if shipment:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id == shipment.id
            ).delete(synchronize_session=False)

        # Remove vehicle assignment and shipment items.

        if shipment:

            db.query(VehicleAssignment).filter(
                VehicleAssignment.shipment_id == shipment.id
            ).delete(synchronize_session=False)

            db.query(ShipmentItem).filter(
                ShipmentItem.shipment_id == shipment.id
            ).delete(synchronize_session=False)

            db.query(Shipment).filter(
                Shipment.id == shipment.id
            ).delete(synchronize_session=False)

        # Remove route.

        if route:

            db.query(Route).filter(
                Route.id == route.id
            ).delete(synchronize_session=False)

        # Remove order.

        if order:

            db.query(Order).filter(
                Order.id == order.id
            ).delete(synchronize_session=False)

        # Remove vehicle.

        if vehicle:

            db.query(Vehicle).filter(
                Vehicle.id == vehicle.id
            ).delete(synchronize_session=False)

        # Remove driver.

        if driver:

            db.query(Driver).filter(
                Driver.id == driver.id
            ).delete(synchronize_session=False)

        # Remove employees.

        if employee:

            db.query(Employee).filter(
                Employee.id == employee.id
            ).delete(synchronize_session=False)

        if dispatcher:

            db.query(Employee).filter(
                Employee.id == dispatcher.id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_shipment_dispatch()