
import uuid

from database.connection import SessionLocal
from database.route_operations import (
    create_route,
    get_route_by_id,
    get_route_by_code,
    get_routes,
    update_route_status
)


def test_route_operations():

    db = SessionLocal()

    token = uuid.uuid4().hex[:8].upper()
    route_code = f"RT-{token}"

    route = None

    try:
        print("\n======================================")
        print("OMNIX ROUTE MANAGEMENT TEST")
        print("======================================")

        # TEST 1: Successful route creation.
        route = create_route(
            db=db,
            route_code=route_code,
            origin="Pune Warehouse",
            destination="Mumbai Market",
            distance_km=150,
            estimated_duration_hours=3,
            route_type="standard"
        )

        assert route.id is not None
        assert route.status == "active"

        print("TEST 1: ROUTE CREATION: PASSED")

        # TEST 2: Duplicate route code blocked.
        try:
            create_route(
                db=db,
                route_code=route_code,
                origin="Pune Warehouse",
                destination="Mumbai Market",
                distance_km=150,
                estimated_duration_hours=3
            )

            raise AssertionError(
                "Duplicate route code was accepted."
            )

        except ValueError as error:
            print("TEST 2: DUPLICATE ROUTE: BLOCKED -", error)

        # TEST 3: Invalid distance blocked.
        try:
            create_route(
                db=db,
                route_code=f"BAD-{token}",
                origin="Pune",
                destination="Mumbai",
                distance_km=-10,
                estimated_duration_hours=3
            )

            raise AssertionError(
                "Negative route distance was accepted."
            )

        except ValueError as error:
            print("TEST 3: INVALID DISTANCE: BLOCKED -", error)

        # TEST 4: Invalid duration blocked.
        try:
            create_route(
                db=db,
                route_code=f"BAD-TIME-{token}",
                origin="Pune",
                destination="Mumbai",
                distance_km=150,
                estimated_duration_hours=0
            )

            raise AssertionError(
                "Zero route duration was accepted."
            )

        except ValueError as error:
            print("TEST 4: INVALID DURATION: BLOCKED -", error)

        # TEST 5: Identical origin and destination blocked.
        try:
            create_route(
                db=db,
                route_code=f"SAME-{token}",
                origin="Pune",
                destination=" pune ",
                distance_km=10,
                estimated_duration_hours=1
            )

            raise AssertionError(
                "Identical route endpoints were accepted."
            )

        except ValueError as error:
            print("TEST 5: IDENTICAL ENDPOINTS: BLOCKED -", error)

        # TEST 6: Retrieval by ID.
        retrieved = get_route_by_id(db, route.id)

        assert retrieved is not None
        assert retrieved.route_code == route_code

        print("TEST 6: RETRIEVAL BY ID: PASSED")

        # TEST 7: Retrieval by route code.
        retrieved = get_route_by_code(db, route_code)

        assert retrieved is not None
        assert retrieved.id == route.id

        print("TEST 7: RETRIEVAL BY CODE: PASSED")

        # TEST 8: Route filtering.
        routes = get_routes(
            db,
            origin="Pune",
            destination="Mumbai",
            status="active"
        )

        assert any(item.id == route.id for item in routes)

        print("TEST 8: ROUTE FILTERING: PASSED")

        # TEST 9: Route deactivation.
        updated = update_route_status(
            db,
            route.id,
            "inactive"
        )

        assert updated.status == "inactive"

        print("TEST 9: ROUTE DEACTIVATION: PASSED")

        # TEST 10: Route reactivation.
        updated = update_route_status(
            db,
            route.id,
            "active"
        )

        assert updated.status == "active"

        print("TEST 10: ROUTE REACTIVATION: PASSED")

        # TEST 11: Invalid status blocked.
        try:
            update_route_status(
                db,
                route.id,
                "suspended"
            )

            raise AssertionError(
                "Invalid route status was accepted."
            )

        except ValueError as error:
            print("TEST 11: INVALID STATUS: BLOCKED -", error)

        print("\n======================================")
        print("ALL ROUTE MANAGEMENT TESTS PASSED")
        print("======================================")

    finally:

        db.rollback()

        if route:
            from database.models import Route

            db.query(Route).filter(
                Route.id == route.id
            ).delete(synchronize_session=False)

        db.commit()
        db.close()

        print("Test cleanup completed.")


if __name__ == "__main__":
    test_route_operations()
