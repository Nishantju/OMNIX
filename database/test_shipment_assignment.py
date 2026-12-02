import uuid

from datetime import datetime, timedelta, timezone

from database.connection import SessionLocal

from database.models import (
    Employee,
    Driver,
    Vehicle,
    Shipment,
    VehicleAssignment,
    AuditLog
)

from database.shipment_operations import assign_shipment_vehicle


def test_shipment_assignment():

    db = SessionLocal()

    employee_ids = []
    driver_ids = []
    vehicle_ids = []
    shipment_ids = []

    def create_bundle(
        weight_capacity=200,
        volume_capacity=20,
        weight=100,
        volume=10,
        vehicle_status="available",
        driver_status="available",
        employee_status="active",
        license_expiry=None
    ):

        suffix = uuid.uuid4().hex[:8].upper()

        employee = Employee(
            employee_code=f"TEST-DRV-{suffix}",
            full_name=f"Test Driver {suffix}",
            role="driver",
            status=employee_status
        )

        db.add(employee)
        db.flush()

        driver = Driver(
            employee_id=employee.id,
            license_number=f"LIC-{suffix}",
            license_expiry=(
                license_expiry
                or datetime.now(timezone.utc) + timedelta(days=365)
            ),
            license_category="Heavy",
            status=driver_status
        )

        vehicle = Vehicle(
            vehicle_number=f"TEST-{suffix}",
            vehicle_type="Truck",
            capacity_weight=weight_capacity,
            capacity_volume=volume_capacity,
            status=vehicle_status,
            maintenance_status="operational"
        )

        shipment = Shipment(
            shipment_number=f"SHP-TEST-{suffix}",
            origin="Central Warehouse",
            destination="Pune Market",
            total_weight=weight,
            total_volume=volume,
            status="planned"
        )

        db.add_all([driver, vehicle, shipment])
        db.flush()

        employee_ids.append(employee.id)
        driver_ids.append(driver.id)
        vehicle_ids.append(vehicle.id)
        shipment_ids.append(shipment.id)

        return shipment, vehicle, driver

    def expect_failure(
        shipment,
        vehicle,
        driver,
        assigned_by,
        description
    ):

        try:

            assign_shipment_vehicle(
                db,
                shipment.id,
                vehicle.id,
                driver.id,
                assigned_by
            )

            raise AssertionError(
                f"{description}: Invalid assignment was accepted."
            )

        except (ValueError, PermissionError) as error:

            print(f"{description}: BLOCKED - {error}")

    try:

        print("\n======================================")
        print("OMNIX SHIPMENT ASSIGNMENT TEST")
        print("======================================")

        # Create authorized dispatcher.

        dispatcher = Employee(
            employee_code=f"TEST-DISP-{uuid.uuid4().hex[:8].upper()}",
            full_name="Test Dispatcher",
            role="dispatcher",
            status="active"
        )

        db.add(dispatcher)
        db.flush()

        employee_ids.append(dispatcher.id)

        # TEST 1: Successful assignment.

        print("\nTEST 1: SUCCESSFUL ASSIGNMENT")

        shipment, vehicle, driver = create_bundle()

        result = assign_shipment_vehicle(
            db,
            shipment.id,
            vehicle.id,
            driver.id,
            dispatcher.id
        )

        assert result["status"] == "SUCCESS"
        assert shipment.vehicle_id == vehicle.id
        assert shipment.status == "assigned"
        assert vehicle.status == "assigned"
        assert driver.status == "assigned"

        print("Vehicle:", vehicle.vehicle_number)
        print("Driver:", driver.employee.full_name)
        print("Assignment: PASSED")

        # Verify assignment audit log.

        audit = (
            db.query(AuditLog)
            .filter(
                AuditLog.employee_id == dispatcher.id,
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id == shipment.id,
                AuditLog.action == "shipment_vehicle_assigned"
            )
            .first()
        )

        assert audit is not None
        assert audit.previous_value == "planned"
        assert audit.new_value == "assigned"

        print("Assignment audit log: PASSED")

        assigned_vehicle = vehicle
        assigned_driver = driver

        # TEST 2: Unauthorized assignment.

        print("\nTEST 2: UNAUTHORIZED ASSIGNMENT")

        shipment, vehicle, driver = create_bundle()

        expect_failure(
            shipment,
            vehicle,
            driver,
            driver.employee_id,
            "Driver unauthorized assignment"
        )

        assert shipment.status == "planned"
        assert shipment.vehicle_id is None
        assert vehicle.status == "available"
        assert driver.status == "available"

        print("Unauthorized assignment: PASSED")

        # TEST 3: Insufficient weight capacity.

        print("\nTEST 3: WEIGHT CAPACITY")

        shipment, vehicle, driver = create_bundle(
            weight_capacity=50
        )

        expect_failure(
            shipment,
            vehicle,
            driver,
            dispatcher.id,
            "Weight capacity"
        )

        # TEST 4: Insufficient volume capacity.

        print("\nTEST 4: VOLUME CAPACITY")

        shipment, vehicle, driver = create_bundle(
            volume_capacity=5
        )

        expect_failure(
            shipment,
            vehicle,
            driver,
            dispatcher.id,
            "Volume capacity"
        )

        # TEST 5: Unavailable vehicle.

        print("\nTEST 5: VEHICLE AVAILABILITY")

        shipment, vehicle, driver = create_bundle(
            vehicle_status="maintenance"
        )

        expect_failure(
            shipment,
            vehicle,
            driver,
            dispatcher.id,
            "Unavailable vehicle"
        )

        # TEST 6: Expired licence.

        print("\nTEST 6: DRIVER LICENCE")

        shipment, vehicle, driver = create_bundle(
            license_expiry=datetime.now(timezone.utc)
            - timedelta(days=10)
        )

        expect_failure(
            shipment,
            vehicle,
            driver,
            dispatcher.id,
            "Expired licence"
        )

        # TEST 7: Inactive employee.

        print("\nTEST 7: EMPLOYEE STATUS")

        shipment, vehicle, driver = create_bundle(
            employee_status="inactive"
        )

        expect_failure(
            shipment,
            vehicle,
            driver,
            dispatcher.id,
            "Inactive employee"
        )

        # TEST 8: Vehicle double-booking.

        print("\nTEST 8: VEHICLE DOUBLE-BOOKING")

        second_shipment, _, second_driver = create_bundle()

        expect_failure(
            second_shipment,
            assigned_vehicle,
            second_driver,
            dispatcher.id,
            "Vehicle double-booking"
        )

        # TEST 9: Driver double-booking.

        print("\nTEST 9: DRIVER DOUBLE-BOOKING")

        second_shipment, second_vehicle, _ = create_bundle()

        expect_failure(
            second_shipment,
            second_vehicle,
            assigned_driver,
            dispatcher.id,
            "Driver double-booking"
        )

        print("\n======================================")
        print("ALL ASSIGNMENT TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        # Delete audit records first.

        if shipment_ids:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        # Remove test records in foreign-key-safe order.

        if shipment_ids:

            db.query(VehicleAssignment).filter(
                VehicleAssignment.shipment_id.in_(shipment_ids)
            ).delete(synchronize_session=False)

            db.query(Shipment).filter(
                Shipment.id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        if vehicle_ids:

            db.query(Vehicle).filter(
                Vehicle.id.in_(vehicle_ids)
            ).delete(synchronize_session=False)

        if driver_ids:

            db.query(Driver).filter(
                Driver.id.in_(driver_ids)
            ).delete(synchronize_session=False)

        if employee_ids:

            db.query(Employee).filter(
                Employee.id.in_(employee_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":
    test_shipment_assignment()