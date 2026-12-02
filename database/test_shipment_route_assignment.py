
import uuid

from database.connection import SessionLocal
from database.models import Route, Shipment

from database.route_operations import assign_route_to_shipment


def test_shipment_route_assignment():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    routes = []
    shipments = []

    try:
        print("\n======================================")
        print("OMNIX SHIPMENT ROUTE ASSIGNMENT TEST")
        print("======================================")

        def create_test_route(
            suffix,
            origin="Pune Warehouse",
            destination="Mumbai Market",
            status="active"
        ):
            route = Route(
                route_code=f"RT-{token}-{suffix}",
                origin=origin,
                destination=destination,
                distance_km=150,
                estimated_duration_hours=3,
                route_type="standard",
                status=status
            )

            db.add(route)
            db.flush()
            routes.append(route)

            return route

        def create_test_shipment(
            suffix,
            origin="Pune Warehouse",
            destination="Mumbai Market",
            status="planned"
        ):
            shipment = Shipment(
                shipment_number=f"SHP-{token}-{suffix}",
                origin=origin,
                destination=destination,
                status=status,
                total_weight=100,
                total_volume=10
            )

            db.add(shipment)
            db.flush()
            shipments.append(shipment)

            return shipment

        # TEST 1: Successful assignment.
        route1 = create_test_route("01")
        shipment1 = create_test_shipment("01")

        result = assign_route_to_shipment(
            db,
            shipment1.id,
            route1.id
        )

        assert result["status"] == "SUCCESS"

        db.refresh(shipment1)

        assert shipment1.route_id == route1.id

        print("TEST 1: SUCCESSFUL ROUTE ASSIGNMENT: PASSED")

        # TEST 2: Duplicate assignment blocked.
        try:
            assign_route_to_shipment(
                db,
                shipment1.id,
                route1.id
            )

            raise AssertionError(
                "Duplicate route assignment was accepted."
            )

        except ValueError as error:
            print("TEST 2: DUPLICATE ASSIGNMENT: BLOCKED -", error)

        # TEST 3: Incorrect origin blocked.
        route2 = create_test_route(
            "02",
            origin="Delhi Warehouse"
        )

        shipment2 = create_test_shipment("02")

        try:
            assign_route_to_shipment(
                db,
                shipment2.id,
                route2.id
            )

            raise AssertionError(
                "Incorrect route origin was accepted."
            )

        except ValueError as error:
            print("TEST 3: ORIGIN MISMATCH: BLOCKED -", error)

        # TEST 4: Incorrect destination blocked.
        route3 = create_test_route(
            "03",
            destination="Chennai Market"
        )

        shipment3 = create_test_shipment("03")

        try:
            assign_route_to_shipment(
                db,
                shipment3.id,
                route3.id
            )

            raise AssertionError(
                "Incorrect route destination was accepted."
            )

        except ValueError as error:
            print("TEST 4: DESTINATION MISMATCH: BLOCKED -", error)

        # TEST 5: Inactive route blocked.
        route4 = create_test_route(
            "04",
            status="inactive"
        )

        shipment4 = create_test_shipment("04")

        try:
            assign_route_to_shipment(
                db,
                shipment4.id,
                route4.id
            )

            raise AssertionError(
                "Inactive route was accepted."
            )

        except ValueError as error:
            print("TEST 5: INACTIVE ROUTE: BLOCKED -", error)

        # TEST 6: Invalid shipment status blocked.
        route5 = create_test_route("05")

        shipment5 = create_test_shipment(
            "05",
            status="in_transit"
        )

        try:
            assign_route_to_shipment(
                db,
                shipment5.id,
                route5.id
            )

            raise AssertionError(
                "Route assignment to an in-transit shipment was accepted."
            )

        except ValueError as error:
            print("TEST 6: INVALID SHIPMENT STATUS: BLOCKED -", error)

        print("\n======================================")
        print("ALL ROUTE ASSIGNMENT TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        for shipment in shipments:
            db.query(Shipment).filter(
                Shipment.id == shipment.id
            ).delete(synchronize_session=False)

        for route in routes:
            db.query(Route).filter(
                Route.id == route.id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("Test cleanup completed.")


if __name__ == "__main__":
    test_shipment_route_assignment()
