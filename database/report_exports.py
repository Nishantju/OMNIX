import io
import zipfile
import pandas as pd

from database.analytics_operations import (
    get_executive_overview,
    get_inventory_analytics,
    get_order_analytics,
    get_shipment_analytics,
    get_fleet_analytics,
    get_workforce_analytics,
    get_contingency_analytics
)


# ============================================================
# DATAFRAME CONVERSION
# ============================================================

def _to_dataframe(records):

    if not records:
        return pd.DataFrame()

    return pd.DataFrame(records)


# ============================================================
# EXECUTIVE KPI REPORT
# ============================================================

def generate_executive_report(db):

    data = get_executive_overview(db)

    records = [
        {
            "KPI": key.replace("_", " ").title(),
            "Value": value
        }
        for key, value in data.items()
    ]

    return _to_dataframe(records)


# ============================================================
# INVENTORY REPORT
# ============================================================

def generate_inventory_report(db):

    data = get_inventory_analytics(db)

    return _to_dataframe(
        data["inventory_details"]
    )


def generate_low_stock_report(db):

    data = get_inventory_analytics(db)

    return _to_dataframe(
        data["low_stock_records"]
    )


# ============================================================
# ORDER REPORT
# ============================================================

def generate_order_report(db):

    data = get_order_analytics(db)

    return _to_dataframe(
        data["order_details"]
    )


# ============================================================
# SHIPMENT REPORT
# ============================================================

def generate_shipment_report(db):

    data = get_shipment_analytics(db)

    return _to_dataframe(
        data["shipment_details"]
    )


# ============================================================
# FLEET REPORT
# ============================================================

def generate_fleet_report(db):

    data = get_fleet_analytics(db)

    return _to_dataframe(
        data["fleet_records"]
    )


def generate_fleet_alert_report(db):

    data = get_fleet_analytics(db)

    return _to_dataframe(
        data["alerts"]
    )


# ============================================================
# WORKFORCE REPORT
# ============================================================

def generate_workforce_report(db):

    data = get_workforce_analytics(db)

    return _to_dataframe(
        data["employee_task_records"]
    )


# ============================================================
# CONTINGENCY REPORT
# ============================================================

def generate_incident_report(db, employee_id):

    data = get_contingency_analytics(
        db,
        employee_id
    )

    return _to_dataframe(
        data["incident_details"]
    )


def generate_recovery_plan_report(db, employee_id):

    data = get_contingency_analytics(
        db,
        employee_id
    )

    return _to_dataframe(
        data["recovery_plan_details"]
    )


# ============================================================
# CSV GENERATION
# ============================================================

def dataframe_to_csv_bytes(dataframe):

    output = io.StringIO()

    dataframe.to_csv(
        output,
        index=False
    )

    return output.getvalue().encode("utf-8-sig")


# ============================================================
# COMPLETE OPERATIONAL REPORT PACKAGE
# ============================================================

def generate_all_reports_zip(db, employee_id):

    reports = {

        "executive_summary.csv":
            generate_executive_report(db),

        "inventory_report.csv":
            generate_inventory_report(db),

        "low_stock_report.csv":
            generate_low_stock_report(db),

        "orders_report.csv":
            generate_order_report(db),

        "shipments_report.csv":
            generate_shipment_report(db),

        "fleet_report.csv":
            generate_fleet_report(db),

        "fleet_alerts.csv":
            generate_fleet_alert_report(db),

        "workforce_report.csv":
            generate_workforce_report(db),

        "incidents_report.csv":
            generate_incident_report(db, employee_id),

        "recovery_plans_report.csv":
            generate_recovery_plan_report(db, employee_id)
    }

    output = io.BytesIO()

    with zipfile.ZipFile(
        output,
        mode="w",
        compression=zipfile.ZIP_DEFLATED
    ) as archive:

        for filename, dataframe in reports.items():

            csv_data = dataframe_to_csv_bytes(
                dataframe
            )

            archive.writestr(
                filename,
                csv_data
            )

    output.seek(0)

    return output.getvalue()