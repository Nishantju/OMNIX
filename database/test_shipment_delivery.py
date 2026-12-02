from datetime import datetime, timedelta, timezone
import uuid

from database.connection import SessionLocal

from database.models import (
    Order,
    Shipment,
    Vehicle,
    Driver,
    Employee,
    VehicleAssignment,
    AuditLog
)

from database.shipment_operations import deliver_shipment


def test_shipment_delivery():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    employee = None
    unauthorized_employee = None
    driver = None
    vehicle = None
    order = None
    shipment = None
    assignment = None

    try:

        print("\n======================================")
        print("OMNIX SHIPMENT DELIVERY TEST")
        print("======================================")

        # Create assigned driver's employee account.
        employee = Employee(
            employee_code=f"DEL-{token}",
            full_name=f"Delivery Driver {token}",
            email=f"delivery-{token}@test.com",
            department="Transportation",
            designation="Driver",
            role="driver",
            status="active"
        )

        db.add(employee)
        db.flush()

        # Create another driver employee for unauthorized access testing.
        unauthorized_employee = Employee(
            employee_code=f"DEL-UNAUTH-{token}",
            full_name=f"Unauthorized Driver {token}",
            email=f"unauthorized-{token}@test.com",
            department="Transportation",
            designation="Driver",
            role="driver",
            status="active"
        )

        db.add(unauthorized_employee)
        db.flush()

        # Create assigned driver.
        driver = Driver(
            employee_id=employee.id,
            license_number=f"LIC-DEL-{token}",
            license_expiry=(
                datetime.now(timezone.utc) + timedelta(days=365)
            ),
            license_category="Heavy",
            experience_years=5,
            status="assigned"
        )

        db.add(driver)

        # Create vehicle.
        vehicle = Vehicle(
            vehicle_number=f"DEL-{token}",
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
            order_number=f"ORD-DEL-{token}",
            status="shipped",
            total_amount=1000
        )

        db.add(order)
        db.flush()

        # Create in-transit shipment.
        shipment = Shipment(
            shipment_number=f"SHP-DEL-{token}",
            order_id=order.id,
            vehicle_id=vehicle.id,
            origin="Warehouse",
            destination="Market",
            status="in_transit",
            total_weight=100,
            total_volume=10,
            dispatch_date=datetime.now(timezone.utc)
        )

        db.add(shipment)
        db.flush()

        # Create active vehicle assignment.
        assignment = VehicleAssignment(
            vehicle_id=vehicle.id,
            driver_id=driver.id,
            shipment_id=shipment.id,
            assignment_start=datetime.now(timezone.utc),
            status="in_progress"
        )

        db.add(assignment)
        db.commit()

        print("Test data creation: PASSED")

        # TEST 1: Another driver cannot confirm this delivery.

        print("\nTEST 1: DRIVER OWNERSHIP AUTHORIZATION")

        try:

            deliver_shipment(
                db,
                shipment.id,
                unauthorized_employee.id
            )

            raise AssertionError(
                "Another driver was allowed to confirm this delivery."
            )

        except ValueError as error:

            print("UNAUTHORIZED DELIVERY: BLOCKED -", error)

        db.refresh(shipment)
        db.refresh(assignment)

        assert shipment.status == "in_transit"
        assert assignment.status == "in_progress"

        print("Driver ownership authorization: PASSED")

        # TEST 2: Reject negative delivery cost.

        print("\nTEST 2: NEGATIVE DELIVERY COST")

        try:

            deliver_shipment(
                db,
                shipment.id,
                employee.id,
                actual_cost=-500
            )

            raise AssertionError(
                "Negative delivery cost was accepted."
            )

        except ValueError as error:

            print("NEGATIVE COST: BLOCKED -", error)

        db.refresh(shipment)

        assert shipment.status == "in_transit"

        print("Negative cost validation: PASSED")

        # TEST 3: Successful delivery by assigned driver.

        print("\nTEST 3: SUCCESSFUL DELIVERY")

        result = deliver_shipment(
            db,
            shipment.id,
            employee.id,
            actual_cost=2500
        )

        assert result["status"] == "SUCCESS"

        db.refresh(shipment)
        db.refresh(assignment)
        db.refresh(vehicle)
        db.refresh(driver)

        assert shipment.status == "delivered"
        assert shipment.actual_delivery_date is not None
        assert shipment.actual_cost == 2500

        print("Successful delivery: PASSED")

        # TEST 4: Delivery audit log.

        print("\nTEST 4: DELIVERY AUDIT LOG")

        audit = (
            db.query(AuditLog)
            .filter(
                AuditLog.employee_id == employee.id,
                AuditLog.action == "shipment_delivered",
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id == shipment.id
            )
            .first()
        )

        assert audit is not None
        assert audit.previous_value == "in_transit"
        assert audit.new_value == "delivered"

        print("Delivery audit log: PASSED")

        # TEST 5: Assignment completed.

        assert assignment.status == "completed"
        assert assignment.assignment_end is not None

        print("Assignment completion: PASSED")

        # TEST 6: Vehicle released.

        assert vehicle.status == "available"

        print("Vehicle release: PASSED")

        # TEST 7: Driver released.

        assert driver.status == "available"

        print("Driver release: PASSED")

        # TEST 8: Order delivered.

        db.refresh(order)

        assert order.status == "delivered"

        print("Order status update: PASSED")

        # TEST 9: Duplicate delivery blocked.

        print("\nTEST 9: DUPLICATE DELIVERY")

        try:

            deliver_shipment(
                db,
                shipment.id,
                employee.id
            )

            raise AssertionError(
                "Duplicate delivery was accepted."
            )

        except ValueError as error:

            print("DUPLICATE DELIVERY: BLOCKED -", error)

        print("\n======================================")
        print("ALL DELIVERY TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        # Delete audit records before deleting referenced employees
        # and shipment records.

        if shipment:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id == shipment.id
            ).delete(synchronize_session=False)

            # Delete vehicle assignment.

            db.query(VehicleAssignment).filter(
                VehicleAssignment.shipment_id == shipment.id
            ).delete(synchronize_session=False)

            # Delete shipment.

            db.query(Shipment).filter(
                Shipment.id == shipment.id
            ).delete(synchronize_session=False)

        # Delete order.

        if order:

            db.query(Order).filter(
                Order.id == order.id
            ).delete(synchronize_session=False)

        # Delete vehicle.

        if vehicle:

            db.query(Vehicle).filter(
                Vehicle.id == vehicle.id
            ).delete(synchronize_session=False)

        # Delete driver.

        if driver:

            db.query(Driver).filter(
                Driver.id == driver.id
            ).delete(synchronize_session=False)

        # Delete employee accounts.

        if employee:

            db.query(Employee).filter(
                Employee.id == employee.id
            ).delete(synchronize_session=False)

        if unauthorized_employee:

            db.query(Employee).filter(
                Employee.id == unauthorized_employee.id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_shipment_delivery()