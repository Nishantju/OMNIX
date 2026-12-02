import streamlit as st

from database.connection import SessionLocal

from services.authentication_service import (
    authenticate_employee,
    get_authenticated_employee
)


# ============================================================
# AUTHENTICATION SESSION CONFIGURATION
# ============================================================

SESSION_EMPLOYEE_ID = "omnix_employee_id"


# ============================================================
# LOGIN INTERFACE
# ============================================================

def render_login():

    st.markdown(
        """
        <div style="text-align:center; padding-top:70px;">
            <h1 style="color:#38BDF8; font-size:48px;">
                OMNIX
            </h1>
            <p style="color:#94A3B8; font-size:16px;">
                Supply Chain Intelligence Platform
            </p>
            <p style="color:#64748B;">
                Secure Employee Authentication
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.write("")

    left, center, right = st.columns([1, 1.2, 1])

    with center:

        st.markdown("### Employee Login")

        with st.form("omnix_login_form"):

            employee_code = st.text_input(
                "Employee Code",
                max_chars=50
            )

            password = st.text_input(
                "Password",
                type="password",
                max_chars=128
            )

            submitted = st.form_submit_button(
                "Sign In",
                use_container_width=True
            )

        if submitted:

            if not employee_code.strip() or not password:

                st.error(
                    "Enter your employee code and password."
                )

            else:

                db = SessionLocal()

                try:

                    employee = authenticate_employee(
                        db,
                        employee_code,
                        password
                    )

                    if employee is None:

                        st.error(
                            "Invalid employee code or password, "
                            "or the account is inactive."
                        )

                    else:

                        # Store only the database employee ID.
                        st.session_state[SESSION_EMPLOYEE_ID] = (
                            employee.id
                        )

                        # Clear the login form's password value.
                        st.session_state.pop(
                            "omnix_login_password",
                            None
                        )

                        st.success("Login successful.")

                        st.rerun()

                except Exception:

                    db.rollback()

                    st.error(
                        "Authentication could not be completed. "
                        "Please try again."
                    )

                finally:

                    db.close()

    st.markdown(
        """
        <div style="text-align:center; margin-top:45px;
                    color:#64748B; font-size:12px;">
            OMNIX | Authorized Employees Only
        </div>
        """,
        unsafe_allow_html=True
    )


# ============================================================
# DATABASE-BACKED SESSION VALIDATION
# ============================================================

def get_current_employee():

    employee_id = st.session_state.get(
        SESSION_EMPLOYEE_ID
    )

    if employee_id is None:
        return None

    db = SessionLocal()

    try:

        employee = get_authenticated_employee(
            db,
            employee_id
        )

        if employee is None:

            st.session_state.pop(
                SESSION_EMPLOYEE_ID,
                None
            )

            return None

        return {
            "id": employee.id,
            "employee_code": employee.employee_code,
            "full_name": employee.full_name,
            "role": employee.role,
            "email": employee.email,
            "status": employee.status
        }

    except Exception:

        db.rollback()

        st.session_state.pop(
            SESSION_EMPLOYEE_ID,
            None
        )

        return None

    finally:

        db.close()


# ============================================================
# LOGOUT
# ============================================================

def logout_employee():

    st.session_state.pop(
        SESSION_EMPLOYEE_ID,
        None
    )

    st.rerun()


# ============================================================
# LOGOUT INTERFACE
# ============================================================

def render_logout():

    employee = get_current_employee()

    if employee is None:
        return

    st.sidebar.markdown("---")

    st.sidebar.markdown("### SIGNED IN")

    st.sidebar.write(
        employee["full_name"]
    )

    st.sidebar.caption(
        f'Employee: {employee["employee_code"]}'
    )

    st.sidebar.caption(
        f'Role: {employee["role"].replace("_", " ").title()}'
    )

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):

        logout_employee()
