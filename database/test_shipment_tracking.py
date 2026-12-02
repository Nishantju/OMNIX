from datetime import datetime, timedelta, timezone
import uuid

from database.connection import SessionLocal

from database.models import (
    Shipment,
    Route,
    Vehicle,
    AuditLog
)

from database.shipment_tracking import (
    calculate_shipment_eta,
    get_shipment_tracking,
    get_active_shipments,
    detect_delayed_shipments,
    get_shipment_tracking_history
)


def test_shipment_tracking():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    routes = []
    vehicles = []
    shipments = []

    shipment_ids = []

    print("\n==========================================")
    print("OMNIX SHIPMENT TRACKING TEST")
    print("==========================================")

    try:

        # ==================================================
        # TEST DATA CREATION
        # ==================================================

        current_time = datetime.now(timezone.utc)

        # Create route 1.
        # Distance = 120 km.

        route_1 = Route(
            route_code=f"TRACK-RT1-{token}",
            origin="Tracking Warehouse A",
            destination="Tracking Market A",
            distance_km=120,
            estimated_duration_hours=2,
            route_type="standard",
            status="active"
        )

        # Create route 2.
        # Distance = 180 km.

        route_2 = Route(
            route_code=f"TRACK-RT2-{token}",
            origin="Tracking Warehouse B",
            destination="Tracking Market B",
            distance_km=180,
            estimated_duration_hours=3,
            route_type="standard",
            status="active"
        )

        db.add_all([route_1, route_2])
        db.flush()

        routes.extend([route_1, route_2])

        # Create vehicle 1.
        # Average speed = 60 km/hour.

        vehicle_1 = Vehicle(
            vehicle_number=f"TRACK-V1-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=60,
            status="assigned",
            maintenance_status="operational"
        )

        # Create vehicle 2.
        # Average speed = 60 km/hour.

        vehicle_2 = Vehicle(
            vehicle_number=f"TRACK-V2-{token}",
            vehicle_type="Truck",
            capacity_weight=10000,
            capacity_volume=100,
            fuel_type="Diesel",
            fuel_efficiency=5,
            average_speed=60,
            status="assigned",
            maintenance_status="operational"
        )

        db.add_all([vehicle_1, vehicle_2])
        db.flush()

        vehicles.extend([vehicle_1, vehicle_2])

        # Shipment 1:
        # Dispatch: current time.
        # Deadline: dispatch + 1 hour.
        # ETA: dispatch + 2 hours.
        #
        # Expected condition: PROJECTED_DELAY.

        shipment_1_dispatch = current_time

        shipment_1_deadline = (
            shipment_1_dispatch + timedelta(hours=1)
        )

        shipment_1 = Shipment(
            shipment_number=f"TRACK-SHP1-{token}",
            vehicle_id=vehicle_1.id,
            route_id=route_1.id,
            origin="Tracking Warehouse A",
            destination="Tracking Market A",
            dispatch_date=shipment_1_dispatch,
            expected_delivery_date=shipment_1_deadline,
            status="in_transit",
            total_weight=100,
            total_volume=10
        )

        # Shipment 2:
        # Dispatched five hours ago.
        # Deadline was one hour ago.
        # ETA = dispatch + 3 hours.
        #
        # Expected condition: OVERDUE.

        shipment_2_dispatch = (
            current_time - timedelta(hours=5)
        )

        shipment_2_deadline = (
            current_time - timedelta(hours=1)
        )

        shipment_2 = Shipment(
            shipment_number=f"TRACK-SHP2-{token}",
            vehicle_id=vehicle_2.id,
            route_id=route_2.id,
            origin="Tracking Warehouse B",
            destination="Tracking Market B",
            dispatch_date=shipment_2_dispatch,
            expected_delivery_date=shipment_2_deadline,
            status="in_transit",
            total_weight=150,
            total_volume=15
        )

        db.add_all([shipment_1, shipment_2])
        db.flush()

        shipments.extend([shipment_1, shipment_2])

        shipment_ids = [
            shipment_1.id,
            shipment_2.id
        ]

        # Create shipment audit history.

        db.add_all([
            AuditLog(
                employee_id=None,
                action="shipment_dispatched",
                entity_type="shipment",
                entity_id=shipment_1.id,
                previous_value="assigned",
                new_value="in_transit"
            ),
            AuditLog(
                employee_id=None,
                action="shipment_tracking_test",
                entity_type="shipment",
                entity_id=shipment_1.id,
                previous_value="in_transit",
                new_value="tracking_verified"
            )
        ])

        db.commit()

        print("\nTEST DATA CREATION: PASSED")
        print("Shipments created:", len(shipments))

        # ==================================================
        # TEST 1: ETA CALCULATION
        # ==================================================

        print("\nTEST 1: ETA CALCULATION")

        eta_result = calculate_shipment_eta(
            db,
            shipment_1.id
        )

        expected_travel_hours = 120 / 60

        expected_eta = (
            shipment_1_dispatch
            + timedelta(hours=expected_travel_hours)
        )

        actual_eta = eta_result["estimated_arrival"]

        assert eta_result["distance_km"] == 120

        assert eta_result["average_speed_kmph"] == 60

        assert eta_result["estimated_travel_hours"] == 2

        assert abs(
            (actual_eta - expected_eta).total_seconds()
        ) < 1

        print("Distance:", eta_result["distance_km"], "km")
        print("Average speed:", eta_result["average_speed_kmph"], "km/h")
        print("Travel time:", eta_result["estimated_travel_hours"], "hours")
        print("ETA:", actual_eta)

        print("ETA CALCULATION: PASSED")

        # ==================================================
        # TEST 2: INVALID ROUTE DISTANCE
        # ==================================================

        print("\nTEST 2: INVALID ROUTE DISTANCE")

        original_distance = route_1.distance_km

        route_1.distance_km = 0

        invalid_distance_blocked = False

        try:

            calculate_shipment_eta(
                db,
                shipment_1.id
            )

        except ValueError as error:

            invalid_distance_blocked = True

            print("INVALID DISTANCE BLOCKED:", error)

        finally:

            route_1.distance_km = original_distance

        assert invalid_distance_blocked

        print("INVALID ROUTE DISTANCE: PASSED")

        # ==================================================
        # TEST 3: INVALID VEHICLE SPEED
        # ==================================================

        print("\nTEST 3: INVALID VEHICLE SPEED")

        original_speed = vehicle_1.average_speed

        vehicle_1.average_speed = 0

        invalid_speed_blocked = False

        try:

            calculate_shipment_eta(
                db,
                shipment_1.id
            )

        except ValueError as error:

            invalid_speed_blocked = True

            print("INVALID SPEED BLOCKED:", error)

        finally:

            vehicle_1.average_speed = original_speed

        assert invalid_speed_blocked

        print("INVALID VEHICLE SPEED: PASSED")

        # ==================================================
        # TEST 4: TRACKING INFORMATION
        # ==================================================

        print("\nTEST 4: SHIPMENT TRACKING INFORMATION")

        tracking = get_shipment_tracking(
            db,
            shipment_1.id
        )

        assert tracking["shipment_id"] == shipment_1.id

        assert tracking["status"] == "in_transit"

        assert tracking["distance_km"] == 120

        assert tracking["vehicle_number"] == vehicle_1.vehicle_number

        assert tracking["estimated_travel_hours"] == 2

        assert tracking["projected_late"] is True

        assert tracking["overdue"] is False

        print("Shipment:", tracking["shipment_number"])
        print("Status:", tracking["status"])
        print("Origin:", tracking["origin"])
        print("Destination:", tracking["destination"])
        print("Projected late:", tracking["projected_late"])
        print("Already overdue:", tracking["overdue"])

        print("TRACKING INFORMATION: PASSED")

        # ==================================================
        # TEST 5: ACTIVE SHIPMENTS
        # ==================================================

        print("\nTEST 5: ACTIVE SHIPMENTS")

        active_shipments = get_active_shipments(db)

        active_test_shipments = [
            shipment
            for shipment in active_shipments
            if shipment["shipment_id"] in shipment_ids
        ]

        assert len(active_test_shipments) == 2

        assert all(
            shipment["status"] == "in_transit"
            for shipment in active_test_shipments
        )

        print("Active test shipments:", len(active_test_shipments))

        print("ACTIVE SHIPMENT RETRIEVAL: PASSED")

        # ==================================================
        # TEST 6: DELAY DETECTION
        # ==================================================

        print("\nTEST 6: DELAY DETECTION")

        delayed_shipments = detect_delayed_shipments(db)

        delayed_test_shipments = [
            shipment
            for shipment in delayed_shipments
            if shipment["shipment_id"] in shipment_ids
        ]

        assert len(delayed_test_shipments) == 2

        delay_types = {
            shipment["shipment_id"]: shipment["delay_type"]
            for shipment in delayed_test_shipments
        }

        assert delay_types[shipment_1.id] == "PROJECTED_DELAY"

        assert delay_types[shipment_2.id] == "OVERDUE"

        print(
            "Shipment 1:",
            delay_types[shipment_1.id]
        )

        print(
            "Shipment 2:",
            delay_types[shipment_2.id]
        )

        print("DELAY DETECTION: PASSED")

        # ==================================================
        # TEST 7: SHIPMENT TRACKING HISTORY
        # ==================================================

        print("\nTEST 7: SHIPMENT TRACKING HISTORY")

        history = get_shipment_tracking_history(
            db,
            shipment_1.id
        )

        assert len(history) == 2

        actions = [
            record["action"]
            for record in history
        ]

        assert "shipment_dispatched" in actions

        assert "shipment_tracking_test" in actions

        print("History records:", len(history))

        for record in history:

            print(
                record["action"],
                "|",
                record["previous_value"],
                "->",
                record["new_value"]
            )

        print("TRACKING HISTORY: PASSED")

        # ==================================================
        # TEST 8: MISSING SHIPMENT VALIDATION
        # ==================================================

        print("\nTEST 8: MISSING SHIPMENT VALIDATION")

        missing_shipment_blocked = False

        try:

            get_shipment_tracking(
                db,
                -999999
            )

        except ValueError as error:

            missing_shipment_blocked = True

            print("MISSING SHIPMENT BLOCKED:", error)

        assert missing_shipment_blocked

        print("MISSING SHIPMENT VALIDATION: PASSED")

        # ==================================================
        # FINAL RESULT
        # ==================================================

        print("\n==========================================")
        print("ALL SHIPMENT TRACKING TESTS PASSED")
        print("==========================================")

    finally:

        db.rollback()

        # Remove shipment audit records.

        if shipment_ids:

            db.query(AuditLog).filter(
                AuditLog.entity_type == "shipment",
                AuditLog.entity_id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        # Remove shipments.

        if shipment_ids:

            db.query(Shipment).filter(
                Shipment.id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        # Remove routes.

        if routes:

            db.query(Route).filter(
                Route.id.in_([
                    route.id for route in routes
                ])
            ).delete(synchronize_session=False)

        # Remove vehicles.

        if vehicles:

            db.query(Vehicle).filter(
                Vehicle.id.in_([
                    vehicle.id for vehicle in vehicles
                ])
            ).delete(synchronize_session=False)

        db.commit()

        db.close()

        print("\nTest cleanup completed.")


if __name__ == "__main__":

    test_shipment_tracking()