import uuid

from database.connection import SessionLocal

from database.models import Route, Shipment

from database.route_operations import (
    create_route,
    update_route,
    update_route_status
)


def test_route_safety():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()

    route_ids = []
    shipment_ids = []

    try:

        print("\n======================================")
        print("OMNIX ROUTE SAFETY TEST")
        print("======================================")

        # ----------------------------------------------------
        # CREATE TEMPORARY ROUTE
        # ----------------------------------------------------

        route = create_route(
            db,
            route_code=f"SAFE-{token}",
            origin="Pune Warehouse",
            destination="Mumbai Market",
            distance_km=150,
            estimated_duration_hours=3,
            route_type="standard"
        )

        route_ids.append(route.id)

        print("TEST SETUP: TEMPORARY ROUTE CREATED")

        # ----------------------------------------------------
        # TEST 1: SUCCESSFUL ROUTE UPDATE
        # ----------------------------------------------------

        updated_route = update_route(
            db,
            route.id,
            distance_km=160,
            estimated_duration_hours=3.5,
            route_type="express"
        )

        assert updated_route.distance_km == 160
        assert updated_route.estimated_duration_hours == 3.5
        assert updated_route.route_type == "express"

        print("TEST 1: SUCCESSFUL ROUTE UPDATE: PASSED")

        # ----------------------------------------------------
        # TEST 2: ZERO DISTANCE BLOCKED
        # ----------------------------------------------------

        try:

            update_route(
                db,
                route.id,
                distance_km=0
            )

            raise AssertionError(
                "Zero route distance was accepted."
            )

        except ValueError as error:

            print(
                "TEST 2: ZERO DISTANCE: BLOCKED -",
                error
            )

        # ----------------------------------------------------
        # TEST 3: IDENTICAL ENDPOINTS BLOCKED
        # ----------------------------------------------------

        try:

            update_route(
                db,
                route.id,
                origin="Pune",
                destination="Pune"
            )

            raise AssertionError(
                "Identical endpoints were accepted."
            )

        except ValueError as error:

            print(
                "TEST 3: IDENTICAL ENDPOINTS: BLOCKED -",
                error
            )

        # ----------------------------------------------------
        # CREATE THREE LINKED SHIPMENTS
        # ----------------------------------------------------

        shipment_statuses = [
            "planned",
            "assigned",
            "in_transit"
        ]

        for index, status in enumerate(shipment_statuses, start=1):

            shipment = Shipment(
                shipment_number=f"SAFE-{token}-{index}",
                origin="Pune Warehouse",
                destination="Mumbai Market",
                status=status,
                total_weight=100,
                total_volume=10,
                route_id=route.id
            )

            db.add(shipment)
            db.flush()

            shipment_ids.append(shipment.id)

        db.commit()

        # ----------------------------------------------------
        # TEST 4-6: ACTIVE SHIPMENT PROTECTION
        # ----------------------------------------------------

        for index, status in enumerate(shipment_statuses, start=4):

            try:

                update_route(
                    db,
                    route.id,
                    distance_km=175
                )

                raise AssertionError(
                    f"Route modification was accepted "
                    f"while shipment status was {status}."
                )

            except ValueError as error:

                print(
                    f"TEST {index}: {status.upper()} SHIPMENT "
                    f"PROTECTION: BLOCKED -",
                    error
                )

        # ----------------------------------------------------
        # TEST 7: DEACTIVATION BLOCKED
        # ----------------------------------------------------

        try:

            update_route_status(
                db,
                route.id,
                "inactive"
            )

            raise AssertionError(
                "Route deactivation was accepted "
                "while active shipments were using it."
            )

        except ValueError as error:

            print(
                "TEST 7: ACTIVE SHIPMENT DEACTIVATION: "
                "BLOCKED -",
                error
            )

        # ----------------------------------------------------
        # MARK TEMPORARY SHIPMENTS AS DELIVERED
        # ----------------------------------------------------

        for shipment_id in shipment_ids:

            shipment = (
                db.query(Shipment)
                .filter(Shipment.id == shipment_id)
                .first()
            )

            shipment.status = "delivered"

        db.commit()

        # ----------------------------------------------------
        # TEST 8: UPDATE AFTER DELIVERY
        # ----------------------------------------------------

        updated_route = update_route(
            db,
            route.id,
            origin="Pune Distribution Center",
            distance_km=175
        )

        assert updated_route.origin == "Pune Distribution Center"
        assert updated_route.distance_km == 175

        print(
            "TEST 8: UPDATE AFTER SHIPMENT DELIVERY: PASSED"
        )

        # ----------------------------------------------------
        # TEST 9: DEACTIVATION AFTER DELIVERY
        # ----------------------------------------------------

        inactive_route = update_route_status(
            db,
            route.id,
            "inactive"
        )

        assert inactive_route.status == "inactive"

        print(
            "TEST 9: DEACTIVATION AFTER DELIVERY: PASSED"
        )

        print("\n======================================")
        print("ALL ROUTE SAFETY TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        # Delete only temporary test shipments.

        if shipment_ids:

            db.query(Shipment).filter(
                Shipment.id.in_(shipment_ids)
            ).delete(synchronize_session=False)

        # Delete only the temporary test route.

        if route_ids:

            db.query(Route).filter(
                Route.id.in_(route_ids)
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("Test cleanup completed.")


if __name__ == "__main__":

    test_route_safety()