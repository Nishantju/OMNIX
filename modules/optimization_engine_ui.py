import json

import pandas as pd
import streamlit as st

from database.connection import SessionLocal

from database.optimization_operations import (
    generate_inventory_optimization,
    save_optimization_result,
    get_optimization_history,
    get_optimization_by_id,
)


# ============================================================
# OPTIMIZATION ENGINE PAGE
# ============================================================

def render_optimization_engine_page():

    st.title("⚙️ OMNIX Optimization Engine")

    st.caption(
        "Decision-support engine for inventory, transportation, "
        "vehicle and workforce optimization."
    )

    st.info(
        "Research and simulation environment. "
        "Recommendations are advisory and are not automatically "
        "executed against operational records."
    )

    # --------------------------------------------------------
    # SESSION STATE
    # --------------------------------------------------------

    if "omnix_inventory_optimization_result" not in st.session_state:
        st.session_state[
            "omnix_inventory_optimization_result"
        ] = None

    if "omnix_saved_optimization_id" not in st.session_state:
        st.session_state[
            "omnix_saved_optimization_id"
        ] = None

    # --------------------------------------------------------
    # DASHBOARD TABS
    # --------------------------------------------------------

    tabs = st.tabs([
        "Overview",
        "Inventory Optimization",
        "Recommendation Details",
        "Optimization History",
    ])

    # ========================================================
    # TAB 1: OVERVIEW
    # ========================================================

    with tabs[0]:

        st.subheader("Optimization Overview")

        db = SessionLocal()

        try:

            history = get_optimization_history(
                db,
                limit=100
            )

            inventory_history = [
                item for item in history
                if item.optimization_type
                == "inventory_optimization"
            ]

            total_runs = len(history)

            total_inventory_runs = len(
                inventory_history
            )

            latest_run = (
                inventory_history[0]
                if inventory_history
                else None
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Total Optimization Runs",
                total_runs
            )

            col2.metric(
                "Inventory Optimization Runs",
                total_inventory_runs
            )

            col3.metric(
                "Latest Run",
                latest_run.optimization_number
                if latest_run
                else "Not available"
            )

            st.divider()

            st.markdown("### Optimization Modules")

            module_data = [
                {
                    "Module": "Inventory Optimization",
                    "Status": "AVAILABLE",
                    "Purpose": "Warehouse stock replenishment",
                },
                {
                    "Module": "Transportation Optimization",
                    "Status": "PLANNED",
                    "Purpose": "Route and transportation decisions",
                },
                {
                    "Module": "Vehicle Allocation",
                    "Status": "PLANNED",
                    "Purpose": "Shipment and vehicle suitability",
                },
                {
                    "Module": "Workforce Optimization",
                    "Status": "PLANNED",
                    "Purpose": "Employee and shift allocation",
                },
                {
                    "Module": "Integrated Optimization",
                    "Status": "PLANNED",
                    "Purpose": "Combined network decision support",
                },
            ]

            st.dataframe(
                pd.DataFrame(module_data),
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Only Inventory Optimization is implemented "
                "in the current backend. Other modules are "
                "planned and are not yet operational."
            )

            if latest_run:

                st.markdown("### Latest Inventory Optimization")

                st.write(
                    f"**Optimization Number:** "
                    f"{latest_run.optimization_number}"
                )

                st.write(
                    f"**Created:** {latest_run.created_at}"
                )

                st.write(
                    f"**Status:** {latest_run.status}"
                )

                solution = json.loads(
                    latest_run.recommended_solution
                )

                a, b, c, d = st.columns(4)

                a.metric(
                    "Recommendations",
                    solution.get(
                        "total_recommendations", 0
                    )
                )

                b.metric(
                    "Fully Fulfillable",
                    solution.get(
                        "fully_fulfillable", 0
                    )
                )

                c.metric(
                    "Partially Fulfillable",
                    solution.get(
                        "partially_fulfillable", 0
                    )
                )

                d.metric(
                    "Unfulfillable",
                    solution.get(
                        "unfulfillable", 0
                    )
                )

        except Exception as exc:

            st.error(
                f"Unable to load optimization overview: {exc}"
            )

        finally:
            db.close()

    # ========================================================
    # TAB 2: INVENTORY OPTIMIZATION
    # ========================================================

    with tabs[1]:

        st.subheader("Inventory Optimization")

        st.write(
            "Analyze active products and warehouses to identify "
            "stock shortages and recommend transfers from "
            "warehouses with transferable surplus."
        )

        st.markdown(
            """
            **Optimization objective**

            Reduce warehouse stock shortages by allocating
            available transferable surplus to warehouses
            requiring replenishment.
            """
        )

        st.warning(
            "Generating recommendations is read-only. "
            "It does not create transfers, reserve stock, "
            "or change inventory quantities."
        )

        if st.button(
            "Generate Inventory Recommendations",
            type="primary",
            use_container_width=True
        ):

            db = SessionLocal()

            try:

                with st.spinner(
                    "Analyzing warehouse inventory..."
                ):

                    result = generate_inventory_optimization(
                        db
                    )

                    st.session_state[
                        "omnix_inventory_optimization_result"
                    ] = result

                    st.session_state[
                        "omnix_saved_optimization_id"
                    ] = None

                st.success(
                    "Inventory optimization completed."
                )

            except Exception as exc:

                st.error(
                    f"Optimization failed: {exc}"
                )

            finally:
                db.close()

        result = st.session_state.get(
            "omnix_inventory_optimization_result"
        )

        if result:

            st.divider()

            st.markdown("### Optimization Summary")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Recommendations",
                result["total_recommendations"]
            )

            col2.metric(
                "Fully Fulfillable",
                result["fully_fulfillable"]
            )

            col3.metric(
                "Partially Fulfillable",
                result["partially_fulfillable"]
            )

            col4.metric(
                "Unfulfillable",
                result["unfulfillable"]
            )

            total_quantity = sum(
                item["recommended_quantity"]
                for item in result["recommendations"]
            )

            st.metric(
                "Total Recommended Transfer Quantity",
                f"{total_quantity:,.2f}"
            )

            st.caption(
                f"Generated at: {result['generated_at']}"
            )

            if result["recommendations"]:

                rows = []

                for item in result["recommendations"]:

                    rows.append({
                        "Product": item["product_name"],
                        "SKU": item["sku"],
                        "Destination": item[
                            "destination_warehouse"
                        ],
                        "Current Stock": item[
                            "current_stock"
                        ],
                        "Minimum Stock": item[
                            "minimum_stock"
                        ],
                        "Target Stock": item[
                            "target_stock"
                        ],
                        "Required Quantity": item[
                            "required_quantity"
                        ],
                        "Recommended Quantity": item[
                            "recommended_quantity"
                        ],
                        "Remaining Requirement": item[
                            "remaining_requirement"
                        ],
                        "Priority": item["priority"],
                        "Status": item["status"],
                    })

                st.markdown("### Replenishment Recommendations")

                st.dataframe(
                    pd.DataFrame(rows),
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "No warehouse stock shortages were identified "
                    "by the current optimization rules."
                )

            st.divider()

            st.markdown("### Save Optimization Run")

            st.write(
                "Save this result to Optimization History "
                "for future inspection and comparison."
            )

            if st.button(
                "Save Optimization Result",
                use_container_width=True,
                disabled=(
                    st.session_state[
                        "omnix_saved_optimization_id"
                    ] is not None
                )
            ):

                db = SessionLocal()

                try:

                    record = save_optimization_result(
                        db,
                        result
                    )

                    st.session_state[
                        "omnix_saved_optimization_id"
                    ] = record.id

                    st.success(
                        f"Saved successfully: "
                        f"{record.optimization_number}"
                    )

                except Exception as exc:

                    st.error(
                        f"Unable to save optimization: {exc}"
                    )

                finally:
                    db.close()

            saved_id = st.session_state.get(
                "omnix_saved_optimization_id"
            )

            if saved_id:

                st.success(
                    f"This optimization run is saved. "
                    f"Database record ID: {saved_id}"
                )

    # ========================================================
    # TAB 3: RECOMMENDATION DETAILS
    # ========================================================

    with tabs[2]:

        st.subheader("Recommendation Details")

        result = st.session_state.get(
            "omnix_inventory_optimization_result"
        )

        if not result:

            st.info(
                "Generate inventory recommendations first "
                "to inspect their details."
            )

        elif not result["recommendations"]:

            st.success(
                "There are no recommendations to inspect."
            )

        else:

            recommendations = result["recommendations"]

            selected_index = st.selectbox(
                "Select a recommendation",
                range(len(recommendations)),
                format_func=lambda index: (
                    f"{recommendations[index]['product_name']} "
                    f"→ "
                    f"{recommendations[index]['destination_warehouse']}"
                )
            )

            item = recommendations[selected_index]

            st.divider()

            st.markdown(
                f"### {item['product_name']} ({item['sku']})"
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Current Stock",
                item["current_stock"]
            )

            col2.metric(
                "Minimum Stock",
                item["minimum_stock"]
            )

            col3.metric(
                "Target Stock",
                item["target_stock"]
            )

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Required Quantity",
                item["required_quantity"]
            )

            col2.metric(
                "Recommended Quantity",
                item["recommended_quantity"]
            )

            col3.metric(
                "Remaining Requirement",
                item["remaining_requirement"]
            )

            st.write(
                f"**Destination Warehouse:** "
                f"{item['destination_warehouse']}"
            )

            st.write(
                f"**Priority:** {item['priority']}"
            )

            st.write(
                f"**Fulfillment Status:** {item['status']}"
            )

            st.write(
                f"**Shortage Ratio:** "
                f"{item['shortage_ratio']:.2%}"
            )

            st.divider()

            st.markdown("### Recommended Transfer Sources")

            transfers = item["planned_transfers"]

            if transfers:

                transfer_rows = []

                for transfer in transfers:

                    transfer_rows.append({
                        "Source Warehouse": transfer[
                            "source_warehouse"
                        ],
                        "Destination Warehouse": transfer[
                            "destination_warehouse"
                        ],
                        "Recommended Quantity": transfer[
                            "quantity"
                        ],
                    })

                st.dataframe(
                    pd.DataFrame(transfer_rows),
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.warning(
                    "No transferable supplier surplus was identified."
                )

            st.caption(
                "These are proposed transfer quantities only. "
                "No actual transfer has been created."
            )

    # ========================================================
    # TAB 4: OPTIMIZATION HISTORY
    # ========================================================

    with tabs[3]:

        st.subheader("Optimization History")

        db = SessionLocal()

        try:

            history = get_optimization_history(
                db,
                limit=100
            )

            if not history:

                st.info(
                    "No optimization history is available yet."
                )

            else:

                history_rows = []

                for record in history:

                    solution = json.loads(
                        record.recommended_solution
                    )

                    history_rows.append({
                        "ID": record.id,
                        "Optimization Number":
                            record.optimization_number,
                        "Type": record.optimization_type,
                        "Objective": record.objective,
                        "Recommendations": solution.get(
                            "total_recommendations", 0
                        ),
                        "Status": record.status,
                        "Created At": record.created_at,
                    })

                st.dataframe(
                    pd.DataFrame(history_rows),
                    use_container_width=True,
                    hide_index=True
                )

                st.divider()

                st.markdown("### Inspect Saved Optimization")

                selected_id = st.selectbox(
                    "Select optimization record",
                    [record.id for record in history],
                    format_func=lambda record_id: next(
                        (
                            record.optimization_number
                            for record in history
                            if record.id == record_id
                        ),
                        str(record_id)
                    )
                )

                selected_record = get_optimization_by_id(
                    db,
                    selected_id
                )

                if selected_record:

                    st.write(
                        f"**Optimization Number:** "
                        f"{selected_record.optimization_number}"
                    )

                    st.write(
                        f"**Type:** "
                        f"{selected_record.optimization_type}"
                    )

                    st.write(
                        f"**Objective:** "
                        f"{selected_record.objective}"
                    )

                    st.write(
                        f"**Created At:** "
                        f"{selected_record.created_at}"
                    )

                    solution = json.loads(
                        selected_record.recommended_solution
                    )

                    st.json(solution)

        except Exception as exc:

            st.error(
                f"Unable to load optimization history: {exc}"
            )

        finally:
            db.close()
