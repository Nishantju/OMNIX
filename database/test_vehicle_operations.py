
import uuid

from database.connection import SessionLocal

from database.models import Vehicle

from database.vehicle_operations import (
    create_vehicle,
    get_vehicle_by_id,
    get_vehicle_by_number,
    get_vehicles,
    update_vehicle,
    update_vehicle_status,
    update_vehicle_maintenance_status
)


def test_vehicle_operations():

    db = SessionLocal()

    vehicle_ids = []

    token = uuid.uuid4().hex[:8].upper()

    vehicle_number = f"TEST-{token}"

    vehicle = None

    try:

        print("\n======================================")
        print("OMNIX VEHICLE OPERATIONS TEST")
        print("======================================")

        # TEST 1: Vehicle registration.

        vehicle = create_vehicle(
            db=db,
            vehicle_number=vehicle_number,
            vehicle_type="Heavy Truck",
            capacity_weight=10000,
            capacity_volume=40,
            fuel_type="Diesel",
            fuel_efficiency=5.5,
            average_speed=60
        )

        vehicle_ids.append(vehicle.id)

        assert vehicle.id is not None
        assert vehicle.status == "available"
        assert vehicle.maintenance_status == "operational"

        print("TEST 1: VEHICLE REGISTRATION: PASSED")

        # TEST 2: Duplicate vehicle number.

        try:

            create_vehicle(
                db,
                vehicle_number,
                "Truck",
                5000,
                20,
                "Diesel",
                5,
                50
            )

            raise AssertionError(
                "Duplicate vehicle number was accepted."
            )

        except ValueError as error:

            print(
                "TEST 2: DUPLICATE REGISTRATION: BLOCKED -",
                error
            )

        # TEST 3: Invalid weight capacity.

        try:

            create_vehicle(
                db,
                f"BAD-WEIGHT-{token}",
                "Truck",
                -100,
                20,
                "Diesel",
                5,
                50
            )

            raise AssertionError(
                "Negative weight capacity was accepted."
            )

        except ValueError as error:

            print(
                "TEST 3: INVALID WEIGHT CAPACITY: BLOCKED -",
                error
            )

        # TEST 4: Invalid fuel efficiency.

        try:

            create_vehicle(
                db,
                f"BAD-FUEL-{token}",
                "Truck",
                5000,
                20,
                "Diesel",
                0,
                50
            )

            raise AssertionError(
                "Zero fuel efficiency was accepted."
            )

        except ValueError as error:

            print(
                "TEST 4: INVALID FUEL EFFICIENCY: BLOCKED -",
                error
            )

        # TEST 5: Retrieve by ID.

        retrieved = get_vehicle_by_id(
            db,
            vehicle.id
        )

        assert retrieved is not None
        assert retrieved.vehicle_number == vehicle_number

        print("TEST 5: RETRIEVAL BY ID: PASSED")

        # TEST 6: Retrieve by vehicle number.

        retrieved = get_vehicle_by_number(
            db,
            vehicle_number.lower()
        )

        assert retrieved is not None
        assert retrieved.id == vehicle.id

        print("TEST 6: RETRIEVAL BY NUMBER: PASSED")

        # TEST 7: Vehicle filtering.

        vehicles = get_vehicles(
            db,
            status="available",
            vehicle_type="Heavy",
            fuel_type="Diesel",
            maintenance_status="operational"
        )

        assert any(
            item.id == vehicle.id
            for item in vehicles
        )

        print("TEST 7: VEHICLE FILTERING: PASSED")

        # TEST 8: Update vehicle specifications.

        updated = update_vehicle(
            db,
            vehicle.id,
            vehicle_type="Container Truck",
            capacity_weight=12000,
            capacity_volume=45,
            fuel_efficiency=6,
            average_speed=65
        )

        assert updated.vehicle_type == "Container Truck"
        assert updated.capacity_weight == 12000
        assert updated.capacity_volume == 45
        assert updated.fuel_efficiency == 6
        assert updated.average_speed == 65

        print("TEST 8: VEHICLE SPECIFICATION UPDATE: PASSED")

        # TEST 9: Change vehicle availability.

        updated = update_vehicle_status(
            db,
            vehicle.id,
            "unavailable"
        )

        assert updated.status == "unavailable"

        print("TEST 9: VEHICLE UNAVAILABLE STATUS: PASSED")

        # TEST 10: Invalid vehicle status.

        try:

            update_vehicle_status(
                db,
                vehicle.id,
                "broken"
            )

            raise AssertionError(
                "Invalid vehicle status was accepted."
            )

        except ValueError as error:

            print(
                "TEST 10: INVALID VEHICLE STATUS: BLOCKED -",
                error
            )

        # TEST 11: Return vehicle to available.

        updated = update_vehicle_status(
            db,
            vehicle.id,
            "available"
        )

        assert updated.status == "available"

        print("TEST 11: VEHICLE REACTIVATION: PASSED")

        # TEST 12: Start maintenance.

        updated = update_vehicle_maintenance_status(
            db,
            vehicle.id,
            "maintenance"
        )

        assert updated.maintenance_status == "maintenance"
        assert updated.status == "maintenance"

        print("TEST 12: MAINTENANCE ACTIVATION: PASSED")

        # TEST 13: Prevent availability during maintenance.

        try:

            update_vehicle_status(
                db,
                vehicle.id,
                "available"
            )

            raise AssertionError(
                "Vehicle undergoing maintenance became available."
            )

        except ValueError as error:

            print(
                "TEST 13: MAINTENANCE AVAILABILITY PROTECTION: PASSED -",
                error
            )

        # TEST 14: Complete maintenance.

        updated = update_vehicle_maintenance_status(
            db,
            vehicle.id,
            "operational"
        )

        assert updated.maintenance_status == "operational"
        assert updated.status == "available"

        print("TEST 14: MAINTENANCE COMPLETION: PASSED")

        # TEST 15: Prevent manual changes to assigned vehicles.

        vehicle.status = "assigned"
        db.commit()

        try:

            update_vehicle_status(
                db,
                vehicle.id,
                "unavailable"
            )

            raise AssertionError(
                "Assigned vehicle status was changed manually."
            )

        except ValueError as error:

            print(
                "TEST 15: ASSIGNED VEHICLE PROTECTION: PASSED -",
                error
            )

        print("\n======================================")
        print("ALL VEHICLE OPERATIONS TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        if vehicle_ids:

            db.query(Vehicle).filter(
                Vehicle.id.in_(vehicle_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":

    test_vehicle_operations()
