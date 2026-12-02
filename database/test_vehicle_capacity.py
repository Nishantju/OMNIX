import uuid

from database.connection import SessionLocal
from database.models import Vehicle
from database.vehicle_capacity import analyze_vehicle_capacity


def run_test():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    test_vehicles = [
        {
            "vehicle_number": f"CAP-A-{token}",
            "vehicle_type": "Test Suitable Vehicle",
            "capacity_weight": 100.0,
            "capacity_volume": 1.0
        },
        {
            "vehicle_number": f"CAP-B-{token}",
            "vehicle_type": "Test Weight Overload",
            "capacity_weight": 20.0,
            "capacity_volume": 1.0
        },
        {
            "vehicle_number": f"CAP-C-{token}",
            "vehicle_type": "Test Volume Overload",
            "capacity_weight": 100.0,
            "capacity_volume": 0.05
        }
    ]

    try:

        print("\nVEHICLE CAPACITY TEST")
        print("=" * 50)

        shipment = (
            db.query(Vehicle)
        )

        # Confirm the target shipment exists.
        from database.models import Shipment

        shipment = (
            db.query(Shipment)
            .filter(Shipment.id == 1)
            .first()
        )

        if not shipment:
            raise ValueError("Test shipment does not exist.")

        # Create temporary vehicles.
        for data in test_vehicles:

            vehicle = Vehicle(
                **data,
                fuel_type="Diesel",
                fuel_efficiency=10.0,
                average_speed=50.0,
                status="available",
                maintenance_status="operational"
            )

            db.add(vehicle)

        db.flush()

        # Run capacity analysis.
        result = analyze_vehicle_capacity(db, 1)

        records = {
            record["Vehicle Number"]: record
            for record in result["vehicles"]
        }

        expected = [
            ("Suitable", "Suitable"),
            ("Weight Exceeded", "Weight Exceeded"),
            ("Volume Exceeded", "Volume Exceeded")
        ]

        for index, (classification, expected_class) in enumerate(expected):

            number = test_vehicles[index]["vehicle_number"]
            record = records[number]

            print("\nVehicle:", number)
            print("Classification:", record["Classification"])
            print("Weight utilization:", record["Weight Utilization (%)"])
            print("Volume utilization:", record["Volume Utilization (%)"])

            assert record["Classification"] == expected_class

        # Verify exact utilization calculations.
        suitable = records[test_vehicles[0]["vehicle_number"]]
        weight_overload = records[test_vehicles[1]["vehicle_number"]]
        volume_overload = records[test_vehicles[2]["vehicle_number"]]

        assert suitable["Weight Utilization (%)"] == 25.0
        assert suitable["Volume Utilization (%)"] == 10.0

        assert weight_overload["Weight Utilization (%)"] == 125.0

        assert volume_overload["Volume Utilization (%)"] == 200.0

        print("\nALL CAPACITY CALCULATIONS PASSED.")

    except Exception:

        db.rollback()
        raise

    finally:

        # Remove only the temporary vehicles created by this test.
        for data in test_vehicles:

            vehicle = (
                db.query(Vehicle)
                .filter(
                    Vehicle.vehicle_number == data["vehicle_number"]
                )
                .first()
            )

            if vehicle:
                db.delete(vehicle)

        db.commit()
        db.close()

        print("\nTEMPORARY TEST VEHICLES CLEANED UP.")


if __name__ == "__main__":
    run_test()