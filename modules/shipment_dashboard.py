from database.connection import SessionLocal
from database.models import Shipment
from database.shipment_tracking import get_shipment_tracking

from sqlalchemy import func


def get_shipment_dashboard_data(limit=100):
    """
    Retrieve read-only shipment information for the
    OMNIX Shipment Control Tower.
    """

    if limit < 1:
        raise ValueError("Limit must be greater than zero.")

    db = SessionLocal()

    try:
        total_shipments = (
            db.query(func.count(Shipment.id)).scalar() or 0
        )

        status_results = (
            db.query(
                Shipment.status,
                func.count(Shipment.id)
            )
            .group_by(Shipment.status)
            .order_by(Shipment.status)
            .all()
        )

        status_counts = [
            {
                "status": status or "Unknown",
                "count": count
            }
            for status, count in status_results
        ]

        shipments = (
            db.query(Shipment)
            .order_by(Shipment.id.desc())
            .limit(limit)
            .all()
        )

        recent_shipments = []

        for shipment in shipments:

            route = getattr(shipment, "route", None)
            vehicle = getattr(shipment, "vehicle", None)

            recent_shipments.append({
                "shipment_id": shipment.id,
                "shipment_number": shipment.shipment_number,
                "order_id": shipment.order_id,
                "status": shipment.status,
                "origin": shipment.origin,
                "destination": shipment.destination,

                "dispatch_date": shipment.dispatch_date,
                "expected_delivery_date": (
                    shipment.expected_delivery_date
                ),
                "actual_delivery_date": (
                    shipment.actual_delivery_date
                ),

                "route_id": shipment.route_id,
                "route_code": (
                    route.route_code if route else None
                ),
                "distance_km": (
                    route.distance_km if route else None
                ),

                "vehicle_id": shipment.vehicle_id,
                "vehicle_number": (
                    vehicle.vehicle_number if vehicle else None
                ),

                "total_weight": shipment.total_weight,
                "total_volume": shipment.total_volume,

                "estimated_cost": shipment.estimated_cost,
                "actual_cost": shipment.actual_cost
            })

        return {
            "total_shipments": total_shipments,
            "status_counts": status_counts,
            "recent_shipments": recent_shipments
        }

    finally:
        db.close()


def get_shipment_intelligence_data():
    """
    Retrieve ETA predictions and delay classifications
    for all shipments currently in transit.

    Uses the existing shipment tracking engine.

    Invalid shipments are reported individually rather
    than preventing other shipments from being displayed.

    This function does not modify shipment records.
    """

    db = SessionLocal()

    try:
        active_ids = (
            db.query(Shipment.id)
            .filter(Shipment.status == "in_transit")
            .order_by(Shipment.dispatch_date.asc())
            .all()
        )

        tracking_records = []
        tracking_errors = []

        for result in active_ids:

            shipment_id = result[0]

            try:
                tracking = get_shipment_tracking(
                    db,
                    shipment_id
                )

                if tracking["overdue"]:
                    prediction = "OVERDUE"

                elif tracking["projected_late"]:
                    prediction = "PROJECTED_DELAY"

                else:
                    prediction = "ON_TIME"

                tracking["prediction"] = prediction

                tracking_records.append(tracking)

            except Exception as error:

                tracking_errors.append({
                    "shipment_id": shipment_id,
                    "error": str(error)
                })

        projected_delays = sum(
            1
            for record in tracking_records
            if record["prediction"] == "PROJECTED_DELAY"
        )

        overdue_shipments = sum(
            1
            for record in tracking_records
            if record["prediction"] == "OVERDUE"
        )

        on_time_shipments = sum(
            1
            for record in tracking_records
            if record["prediction"] == "ON_TIME"
        )

        return {
            "active_shipments": len(active_ids),
            "tracking_records": tracking_records,
            "tracking_errors": tracking_errors,
            "projected_delays": projected_delays,
            "overdue_shipments": overdue_shipments,
            "on_time_shipments": on_time_shipments
        }

    finally:
        db.close()