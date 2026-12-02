import streamlit as st

from database.connection import SessionLocal
from database.models import Notification

from database.notification_operations import (
    get_notifications,
    get_unread_notification_count,
    mark_notification_as_read,
    mark_all_notifications_as_read
)


# ============================================================
# NOTIFICATION DATA
# ============================================================

def load_notification_data(employee_id):

    db = SessionLocal()

    try:

        total_count = db.query(Notification).filter(
            Notification.employee_id == employee_id
        ).count()

        unread_count = get_unread_notification_count(
            db,
            employee_id
        )

        critical_count = db.query(Notification).filter(
            Notification.employee_id == employee_id,
            Notification.priority.ilike("critical")
        ).count()

        notifications = get_notifications(
            db,
            employee_id,
            unread_only=False,
            limit=500
        )

        notification_records = []

        for notification in notifications:

            notification_records.append({
                "id": notification.id,
                "title": notification.title,
                "message": notification.message,
                "type": notification.notification_type,
                "priority": notification.priority,
                "is_read": notification.is_read,
                "reference_type": notification.reference_type,
                "reference_id": notification.reference_id,
                "created_at": notification.created_at
            })

        return {
            "total": total_count,
            "unread": unread_count,
            "read": total_count - unread_count,
            "critical": critical_count,
            "notifications": notification_records
        }

    finally:

        db.close()


# ============================================================
# MARK ONE NOTIFICATION AS READ
# ============================================================

def mark_one_as_read(employee_id, notification_id):

    db = SessionLocal()

    try:

        mark_notification_as_read(
            db,
            notification_id,
            employee_id
        )

        return True

    finally:

        db.close()


# ============================================================
# MARK ALL NOTIFICATIONS AS READ
# ============================================================

def mark_all_as_read(employee_id):

    db = SessionLocal()

    try:

        return mark_all_notifications_as_read(
            db,
            employee_id
        )

    finally:

        db.close()


# ============================================================
# NOTIFICATION CENTER UI
# ============================================================

def render_notification_center(employee_id):

    st.title("🔔 Notification Center")

    st.caption(
        "Monitor shipment alerts, operational updates "
        "and important system notifications."
    )

    # --------------------------------------------------------
    # REFRESH
    # --------------------------------------------------------

    col_refresh, col_action = st.columns([1, 3])

    with col_refresh:

        if st.button("🔄 Refresh", use_container_width=True):

            st.rerun()

    # --------------------------------------------------------
    # LOAD DATA
    # --------------------------------------------------------

    try:

        data = load_notification_data(employee_id)

    except Exception as error:

        st.error(
            f"Unable to load notifications: {error}"
        )

        return

    # --------------------------------------------------------
    # METRICS
    # --------------------------------------------------------

    st.subheader("Notification Overview")

    metric1, metric2, metric3, metric4 = st.columns(4)

    metric1.metric(
        "Total Notifications",
        data["total"]
    )

    metric2.metric(
        "Unread",
        data["unread"]
    )

    metric3.metric(
        "Read",
        data["read"]
    )

    metric4.metric(
        "Critical",
        data["critical"]
    )

    st.divider()

    # --------------------------------------------------------
    # MARK ALL AS READ
    # --------------------------------------------------------

    with col_action:

        if st.button(
            "✓ Mark All as Read",
            disabled=data["unread"] == 0
        ):

            try:

                updated = mark_all_as_read(employee_id)

                st.success(
                    f"{updated} notification(s) marked as read."
                )

                st.rerun()

            except Exception as error:

                st.error(str(error))

    # --------------------------------------------------------
    # FILTER NOTIFICATIONS
    # --------------------------------------------------------

    st.subheader("Your Notifications")

    selected_filter = st.selectbox(
        "Filter notifications",
        [
            "All Notifications",
            "Unread Only",
            "Critical Only"
        ]
    )

    notifications = data["notifications"]

    if selected_filter == "Unread Only":

        notifications = [
            item for item in notifications
            if not item["is_read"]
        ]

    elif selected_filter == "Critical Only":

        notifications = [
            item for item in notifications
            if str(item["priority"]).lower() == "critical"
        ]

    # --------------------------------------------------------
    # EMPTY STATE
    # --------------------------------------------------------

    if not notifications:

        st.info(
            "No notifications available for this filter."
        )

        return

    # --------------------------------------------------------
    # DISPLAY NOTIFICATIONS
    # --------------------------------------------------------

    for notification in notifications:

        with st.container(border=True):

            col_details, col_status = st.columns([5, 1])

            with col_details:

                priority = str(
                    notification["priority"] or "normal"
                ).upper()

                if priority == "CRITICAL":

                    st.error(
                        f"🚨 {notification['title']}"
                    )

                elif priority == "HIGH":

                    st.warning(
                        f"⚠️ {notification['title']}"
                    )

                else:

                    st.markdown(
                        f"### {notification['title']}"
                    )

                st.write(
                    notification["message"] or "No additional details."
                )

                st.caption(
                    f"Type: {notification['type']} | "
                    f"Priority: {priority}"
                )

                if notification["reference_type"]:

                    st.caption(
                        f"Related record: "
                        f"{notification['reference_type']} "
                        f"#{notification['reference_id']}"
                    )

                created_at = notification["created_at"]

                if created_at:

                    st.caption(
                        f"Created: {created_at.strftime('%d %b %Y, %I:%M %p')}"
                    )

            with col_status:

                if notification["is_read"]:

                    st.success("Read")

                else:

                    st.info("Unread")

                    if st.button(
                        "Mark Read",
                        key=f"read_notification_{notification['id']}"
                    ):

                        try:

                            mark_one_as_read(
                                employee_id,
                                notification["id"]
                            )

                            st.toast(
                                "Notification marked as read."
                            )

                            st.rerun()

                        except Exception as error:

                            st.error(str(error))

    # --------------------------------------------------------
    # FOOTER
    # --------------------------------------------------------

    st.divider()

    st.caption(
        "OMNIX Notification Center | "
        "Employee-specific notification management"
    )