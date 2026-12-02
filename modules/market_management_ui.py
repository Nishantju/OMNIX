import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import Market, Order

from database.operations import (
    create_market,
    get_markets,
    get_market_by_id,
    update_market,
    set_market_status
)


# ============================================================
# LOAD MARKET DATA
# ============================================================

def load_market_data():

    db = SessionLocal()

    try:

        markets = get_markets(db)

        orders = db.query(Order).all()

        total_markets = len(markets)

        active_markets = sum(
            1 for market in markets
            if market.status == "active"
        )

        inactive_markets = (
            total_markets - active_markets
        )

        total_demand_capacity = sum(
            market.demand_capacity or 0
            for market in markets
        )

        total_orders = len(orders)

        market_data = []

        for market in markets:

            market_orders = [
                order for order in orders
                if order.market_id == market.id
            ]

            market_data.append({

                "ID": market.id,

                "Market Code": market.market_code,

                "Market Name": market.name,

                "City": market.city or "",

                "State": market.state or "",

                "Country": market.country or "",

                "Demand Capacity": (
                    market.demand_capacity or 0
                ),

                "Total Orders": len(market_orders),

                "Order Value": sum(
                    order.total_amount or 0
                    for order in market_orders
                ),

                "Status": market.status

            })

        return {

            "markets": markets,

            "orders": orders,

            "market_data": market_data,

            "total_markets": total_markets,

            "active_markets": active_markets,

            "inactive_markets": inactive_markets,

            "total_demand_capacity": total_demand_capacity,

            "total_orders": total_orders

        }

    finally:

        db.close()


# ============================================================
# MARKET OPTIONS
# ============================================================

def get_market_options(markets):

    return {

        f"{market.market_code} - {market.name}":
        market.id

        for market in markets

    }


# ============================================================
# MARKET OVERVIEW
# ============================================================

def render_market_overview(data):

    st.subheader("Market Network Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Markets",
        data["total_markets"]
    )

    col2.metric(
        "Active Markets",
        data["active_markets"]
    )

    col3.metric(
        "Inactive Markets",
        data["inactive_markets"]
    )

    col4.metric(
        "Total Demand Capacity",
        f'{data["total_demand_capacity"]:,.2f}'
    )

    st.divider()

    st.metric(
        "Total Customer Orders",
        data["total_orders"]
    )

    if data["market_data"]:

        df = pd.DataFrame(data["market_data"])

        st.markdown("### Market Network")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Market Status Distribution")

        st.bar_chart(
            df["Status"].value_counts()
        )

        st.markdown("### Demand Capacity by Market")

        capacity_chart = df.set_index(
            "Market Name"
        )[["Demand Capacity"]]

        st.bar_chart(capacity_chart)

        st.markdown("### Customer Orders by Market")

        order_chart = df.set_index(
            "Market Name"
        )[["Total Orders"]]

        st.bar_chart(order_chart)

    else:

        st.info(
            "No markets have been registered yet."
        )


# ============================================================
# REGISTER MARKET
# ============================================================

def render_market_registration():

    st.subheader("Register New Market")

    with st.form("market_registration_form"):

        col1, col2 = st.columns(2)

        with col1:

            market_code = st.text_input(
                "Market Code *"
            )

            market_name = st.text_input(
                "Market Name *"
            )

            city = st.text_input("City")

            state = st.text_input("State")

            country = st.text_input(
                "Country",
                value="India"
            )

        with col2:

            demand_capacity = st.number_input(
                "Demand Capacity",
                min_value=0.0,
                value=1000.0,
                step=100.0
            )

            latitude = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                value=0.0
            )

            longitude = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                value=0.0
            )

        location = st.text_area(
            "Full Address"
        )

        submitted = st.form_submit_button(
            "Register Market",
            use_container_width=True
        )

        if submitted:

            if not market_code.strip():

                st.error(
                    "Market code is required."
                )

            elif not market_name.strip():

                st.error(
                    "Market name is required."
                )

            elif demand_capacity <= 0:

                st.error(
                    "Demand capacity must be greater than zero."
                )

            else:

                db = SessionLocal()

                try:

                    existing = db.query(Market).filter(
                        Market.market_code ==
                        market_code.strip()
                    ).first()

                    if existing:

                        st.error(
                            "This market code already exists."
                        )

                    else:

                        market_data = {

                            "market_code":
                                market_code.strip(),

                            "name":
                                market_name.strip(),

                            "location":
                                location.strip(),

                            "city":
                                city.strip(),

                            "state":
                                state.strip(),

                            "country":
                                country.strip(),

                            "latitude":
                                latitude,

                            "longitude":
                                longitude,

                            "demand_capacity":
                                demand_capacity,

                            "status":
                                "active"

                        }

                        create_market(
                            db,
                            market_data
                        )

                        st.success(
                            "Market registered successfully."
                        )

                        st.rerun()

                except Exception as error:

                    st.error(
                        f"Market registration failed: {error}"
                    )

                finally:

                    db.close()


# ============================================================
# MARKET DIRECTORY
# ============================================================

def render_market_directory(data):

    st.subheader("Market Directory")

    market_data = data["market_data"]

    if not market_data:

        st.info("No markets available.")

        return

    df = pd.DataFrame(market_data)

    col1, col2 = st.columns(2)

    with col1:

        search = st.text_input(
            "Search Market",
            placeholder="Enter code, name or city"
        )

    with col2:

        status_filter = st.selectbox(
            "Filter by Status",
            ["All", "active", "inactive"]
        )

    if search:

        search = search.lower()

        df = df[
            df.apply(
                lambda row: search in " ".join(
                    row.astype(str)
                ).lower(),
                axis=1
            )
        ]

    if status_filter != "All":

        df = df[
            df["Status"] == status_filter
        ]

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        f"Displaying {len(df)} market records."
    )


# ============================================================
# MARKET DETAILS
# ============================================================

def render_market_details(data):

    st.subheader("Market Details")

    markets = data["markets"]

    if not markets:

        st.info("No markets available.")

        return

    options = get_market_options(markets)

    selected_label = st.selectbox(
        "Select Market",
        list(options.keys())
    )

    market_id = options[selected_label]

    db = SessionLocal()

    try:

        market = get_market_by_id(
            db,
            market_id
        )

        if not market:

            st.error("Market not found.")

            return

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("### General Information")

            st.write(
                "**Market Code:**",
                market.market_code
            )

            st.write(
                "**Market Name:**",
                market.name
            )

            st.write(
                "**Status:**",
                market.status
            )

            st.write(
                "**Demand Capacity:**",
                market.demand_capacity
            )

        with col2:

            st.markdown("### Location Information")

            st.write(
                "**Address:**",
                market.location or "Not provided"
            )

            st.write(
                "**City:**",
                market.city or "Not provided"
            )

            st.write(
                "**State:**",
                market.state or "Not provided"
            )

            st.write(
                "**Country:**",
                market.country or "Not provided"
            )

            if (
                market.latitude is not None
                and market.longitude is not None
            ):

                st.write(
                    "**Coordinates:**",
                    f"{market.latitude}, {market.longitude}"
                )

            else:

                st.write(
                    "**Coordinates:**",
                    "Not provided"
                )

        st.divider()

        st.markdown("### Associated Customer Orders")

        market_orders = (
            db.query(Order)
            .filter(
                Order.market_id == market.id
            )
            .order_by(
                Order.id.desc()
            )
            .all()
        )

        if market_orders:

            order_data = []

            for order in market_orders:

                order_data.append({

                    "Order Number": order.order_number,

                    "Order Date": (
                        order.order_date.strftime(
                            "%Y-%m-%d %H:%M"
                        )
                        if order.order_date
                        else ""
                    ),

                    "Required Delivery": (
                        order.required_delivery_date.strftime(
                            "%Y-%m-%d"
                        )
                        if order.required_delivery_date
                        else ""
                    ),

                    "Status": order.status,

                    "Total Amount": (
                        order.total_amount or 0
                    )

                })

            st.dataframe(
                pd.DataFrame(order_data),
                use_container_width=True,
                hide_index=True
            )

            total_order_value = sum(
                order.total_amount or 0
                for order in market_orders
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Total Orders",
                len(market_orders)
            )

            col2.metric(
                "Total Order Value",
                f"{total_order_value:,.2f}"
            )

        else:

            st.info(
                "No customer orders are associated with this market."
            )

    finally:

        db.close()


# ============================================================
# MANAGE MARKETS
# ============================================================

def render_market_management(data):

    st.subheader("Manage Markets")

    markets = data["markets"]

    if not markets:

        st.info("No markets available.")

        return

    options = get_market_options(markets)

    selected_label = st.selectbox(
        "Select Market to Manage",
        list(options.keys()),
        key="manage_market_selection"
    )

    market_id = options[selected_label]

    db = SessionLocal()

    try:

        market = get_market_by_id(
            db,
            market_id
        )

        if not market:

            st.error("Market not found.")

            return

        st.markdown("### Edit Market Information")

        with st.form("edit_market_form"):

            col1, col2 = st.columns(2)

            with col1:

                code = st.text_input(
                    "Market Code",
                    value=market.market_code
                )

                name = st.text_input(
                    "Market Name",
                    value=market.name
                )

                city = st.text_input(
                    "City",
                    value=market.city or ""
                )

                state = st.text_input(
                    "State",
                    value=market.state or ""
                )

            with col2:

                country = st.text_input(
                    "Country",
                    value=market.country or ""
                )

                capacity = st.number_input(
                    "Demand Capacity",
                    min_value=0.0,
                    value=float(
                        market.demand_capacity or 0
                    )
                )

                latitude = st.number_input(
                    "Latitude",
                    min_value=-90.0,
                    max_value=90.0,
                    value=float(market.latitude or 0)
                )

                longitude = st.number_input(
                    "Longitude",
                    min_value=-180.0,
                    max_value=180.0,
                    value=float(market.longitude or 0)
                )

            location = st.text_area(
                "Full Address",
                value=market.location or ""
            )

            submitted = st.form_submit_button(
                "Save Market Changes",
                use_container_width=True
            )

            if submitted:

                if not code.strip() or not name.strip():

                    st.error(
                        "Market code and name are required."
                    )

                elif capacity <= 0:

                    st.error(
                        "Demand capacity must be greater than zero."
                    )

                else:

                    duplicate = db.query(Market).filter(
                        Market.market_code == code.strip(),
                        Market.id != market.id
                    ).first()

                    if duplicate:

                        st.error(
                            "Another market already uses this code."
                        )

                    else:

                        market_data = {

                            "market_code": code.strip(),

                            "name": name.strip(),

                            "location": location.strip(),

                            "city": city.strip(),

                            "state": state.strip(),

                            "country": country.strip(),

                            "latitude": latitude,

                            "longitude": longitude,

                            "demand_capacity": capacity

                        }

                        update_market(
                            db,
                            market.id,
                            market_data
                        )

                        st.success(
                            "Market updated successfully."
                        )

                        st.rerun()

        st.divider()

        st.markdown("### Market Operational Status")

        st.write(
            f"Current status: **{market.status}**"
        )

        if market.status == "active":

            if st.button(
                "Deactivate Market",
                type="secondary"
            ):

                set_market_status(
                    db,
                    market.id,
                    "inactive"
                )

                st.success(
                    "Market deactivated successfully."
                )

                st.rerun()

        else:

            if st.button(
                "Activate Market",
                type="primary"
            ):

                set_market_status(
                    db,
                    market.id,
                    "active"
                )

                st.success(
                    "Market activated successfully."
                )

                st.rerun()

    finally:

        db.close()


# ============================================================
# MAIN MARKET MANAGEMENT PAGE
# ============================================================

def render_market_management_page():

    st.title("🏙️ Markets Management")

    st.caption(
        "Manage market registration, geographical locations, "
        "demand capacity and customer orders."
    )

    data = load_market_data()

    tabs = st.tabs([

        "Overview",
        "Register Market",
        "Market Directory",
        "Market Details",
        "Manage Markets"

    ])

    with tabs[0]:

        render_market_overview(data)

    with tabs[1]:

        render_market_registration()

    with tabs[2]:

        render_market_directory(data)

    with tabs[3]:

        render_market_details(data)

    with tabs[4]:

        render_market_management(data)