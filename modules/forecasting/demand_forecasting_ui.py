import streamlit as st
import pandas as pd

from database.connection import SessionLocal

from database.models import Product, Market

from database.demand_forecasting import (
    get_historical_demand,
    get_forecast_readiness,
    generate_moving_average_forecast,
    save_forecasts,
    get_saved_forecasts
)


# ============================================================
# DEMAND FORECASTING DASHBOARD
# ============================================================

def render_demand_forecasting_page():

    st.title("📈 Demand Forecasting")
    st.caption(
        "Historical demand intelligence and statistical "
        "forecasting for the OMNIX distribution network."
    )

    db = SessionLocal()

    try:

        # ----------------------------------------------------
        # LOAD MASTER DATA
        # ----------------------------------------------------

        products = db.query(Product).order_by(
            Product.name
        ).all()

        markets = db.query(Market).order_by(
            Market.name
        ).all()

        historical = get_historical_demand(db)

        readiness = get_forecast_readiness(db)

        saved_forecasts = get_saved_forecasts(db)

        # ----------------------------------------------------
        # OVERVIEW METRICS
        # ----------------------------------------------------

        total_demand = sum(
            item["fulfilled_quantity"]
            for item in historical
        )

        ready_combinations = sum(
            1 for item in readiness
            if item["forecast_ready"]
        )

        total_combinations = len(readiness)

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Historical Records",
            len(historical)
        )

        col2.metric(
            "Fulfilled Demand",
            f"{total_demand:,.0f}"
        )

        col3.metric(
            "Forecast-Ready Combinations",
            ready_combinations
        )

        col4.metric(
            "Saved Forecasts",
            len(saved_forecasts)
        )

        st.divider()

        # ----------------------------------------------------
        # DASHBOARD TABS
        # ----------------------------------------------------

        tabs = st.tabs([
            "📊 Overview",
            "📦 Historical Demand",
            "🔍 Forecast Readiness",
            "⚙️ Generate Forecast",
            "📚 Forecast History"
        ])

        # ====================================================
        # TAB 1: OVERVIEW
        # ====================================================

        with tabs[0]:

            st.subheader("Demand Forecasting Overview")

            if not historical:

                st.warning(
                    "No fulfilled historical demand is available."
                )

            else:

                historical_df = pd.DataFrame(historical)

                st.dataframe(
                    historical_df,
                    use_container_width=True,
                    hide_index=True
                )

            st.info(
                "Forecasting uses fulfilled order quantities. "
                "Cancelled orders and unfulfilled reservations "
                "are excluded."
            )

            if total_combinations == 0:

                st.warning(
                    "No product-market combinations have "
                    "historical fulfilled demand."
                )

        # ====================================================
        # TAB 2: HISTORICAL DEMAND
        # ====================================================

        with tabs[1]:

            st.subheader("Historical Demand Analysis")

            product_options = {
                product.id: product.name
                for product in products
            }

            market_options = {
                market.id: market.name
                for market in markets
            }

            col1, col2 = st.columns(2)

            with col1:

                selected_product = st.selectbox(
                    "Filter by Product",
                    options=[None] + list(product_options.keys()),
                    format_func=lambda value: (
                        "All Products"
                        if value is None
                        else product_options[value]
                    ),
                    key="historical_product_filter"
                )

            with col2:

                selected_market = st.selectbox(
                    "Filter by Market",
                    options=[None] + list(market_options.keys()),
                    format_func=lambda value: (
                        "All Markets"
                        if value is None
                        else market_options[value]
                    ),
                    key="historical_market_filter"
                )

            filtered_history = get_historical_demand(
                db,
                product_id=selected_product,
                market_id=selected_market
            )

            if filtered_history:

                history_df = pd.DataFrame(filtered_history)

                st.dataframe(
                    history_df,
                    use_container_width=True,
                    hide_index=True
                )

                chart_df = history_df.copy()

                chart_df["demand_date"] = pd.to_datetime(
                    chart_df["demand_date"]
                )

                st.subheader("Fulfilled Demand Trend")

                st.line_chart(
                    chart_df.set_index("demand_date")[
                        "fulfilled_quantity"
                    ]
                )

            else:

                st.info(
                    "No fulfilled demand matches the selected filters."
                )

        # ====================================================
        # TAB 3: FORECAST READINESS
        # ====================================================

        with tabs[2]:

            st.subheader("Forecast Readiness Assessment")

            st.caption(
                "Readiness requires at least eight calendar "
                "weeks of historical coverage and eight distinct "
                "weeks containing fulfilled demand."
            )

            if readiness:

                readiness_rows = []

                for item in readiness:

                    readiness_rows.append({
                        "Product": item["product_name"],
                        "Market": item["market_name"],
                        "Status": item["readiness_status"],
                        "Historical Weeks": item["coverage_weeks"],
                        "Observed Demand Weeks": (
                            item["observed_demand_weeks"]
                        ),
                        "Fulfilled Quantity": (
                            item["total_fulfilled_quantity"]
                        ),
                        "Reasons": " ".join(item["reasons"])
                    })

                readiness_df = pd.DataFrame(readiness_rows)

                st.dataframe(
                    readiness_df,
                    use_container_width=True,
                    hide_index=True
                )

                for item in readiness:

                    if not item["forecast_ready"]:

                        with st.expander(
                            f"{item['product_name']} — "
                            f"{item['market_name']} — "
                            f"Insufficient Data"
                        ):

                            for reason in item["reasons"]:
                                st.warning(reason)

            else:

                st.info(
                    "No product-market combinations have "
                    "fulfilled historical demand."
                )

        # ====================================================
        # TAB 4: GENERATE FORECAST
        # ====================================================

        with tabs[3]:

            st.subheader("Generate Demand Forecast")

            st.write(
                "Generate weekly demand predictions using "
                "the Simple Moving Average method."
            )

            if not products or not markets:

                st.warning(
                    "Products and markets must exist before "
                    "generating forecasts."
                )

            else:

                with st.form("demand_forecast_form"):

                    selected_product_id = st.selectbox(
                        "Select Product",
                        options=[
                            product.id for product in products
                        ],
                        format_func=lambda value: (
                            product_options[value]
                        )
                    )

                    selected_market_id = st.selectbox(
                        "Select Market",
                        options=[
                            market.id for market in markets
                        ],
                        format_func=lambda value: (
                            market_options[value]
                        )
                    )

                    col1, col2 = st.columns(2)

                    with col1:

                        forecast_horizon = st.number_input(
                            "Forecast Horizon (Weeks)",
                            min_value=1,
                            max_value=12,
                            value=4
                        )

                    with col2:

                        moving_average_window = st.number_input(
                            "Moving Average Window (Weeks)",
                            min_value=1,
                            max_value=52,
                            value=8
                        )

                    generate_button = st.form_submit_button(
                        "Generate Forecast",
                        use_container_width=True
                    )

                if generate_button:

                    with st.spinner(
                        "Checking historical data and generating forecast..."
                    ):

                        result = generate_moving_average_forecast(
                            db,
                            product_id=selected_product_id,
                            market_id=selected_market_id,
                            forecast_horizon_weeks=int(
                                forecast_horizon
                            ),
                            window_weeks=int(
                                moving_average_window
                            )
                        )

                    if result["status"] == "SUCCESS":

                        st.success(
                            "Forecast generated successfully."
                        )

                        st.metric(
                            "Average Weekly Demand",
                            round(
                                result["average_weekly_demand"],
                                2
                            )
                        )

                        forecast_df = pd.DataFrame(
                            result["forecasts"]
                        )

                        st.dataframe(
                            forecast_df,
                            use_container_width=True,
                            hide_index=True
                        )

                        save_result = save_forecasts(
                            db,
                            result
                        )

                        st.success(
                            f"{save_result['saved_count']} "
                            "forecast records saved successfully."
                        )

                    else:

                        st.error(result["message"])

                        for reason in result.get("reasons", []):
                            st.warning(reason)

                        st.info(
                            "No forecast records were generated "
                            "or saved."
                        )

        # ====================================================
        # TAB 5: FORECAST HISTORY
        # ====================================================

        with tabs[4]:

            st.subheader("Saved Forecast History")

            history_product_options = {
                product.id: product.name
                for product in products
            }

            history_market_options = {
                market.id: market.name
                for market in markets
            }

            col1, col2 = st.columns(2)

            with col1:

                history_product = st.selectbox(
                    "Product Filter",
                    options=[None] + list(
                        history_product_options.keys()
                    ),
                    format_func=lambda value: (
                        "All Products"
                        if value is None
                        else history_product_options[value]
                    ),
                    key="forecast_history_product"
                )

            with col2:

                history_market = st.selectbox(
                    "Market Filter",
                    options=[None] + list(
                        history_market_options.keys()
                    ),
                    format_func=lambda value: (
                        "All Markets"
                        if value is None
                        else history_market_options[value]
                    ),
                    key="forecast_history_market"
                )

            filtered_forecasts = get_saved_forecasts(
                db,
                product_id=history_product,
                market_id=history_market
            )

            if filtered_forecasts:

                forecast_history_df = pd.DataFrame(
                    filtered_forecasts
                )

                st.dataframe(
                    forecast_history_df,
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info(
                    "No saved forecasts are available."
                )

            st.caption(
                "Historical minimum and maximum values are "
                "descriptive ranges, not statistically validated "
                "confidence intervals."
            )

    except Exception as error:

        st.error(
            f"Demand Forecasting encountered an error: {error}"
        )

    finally:

        db.close()