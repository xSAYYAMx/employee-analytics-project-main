
import sys
from pathlib import Path
from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.entities import Employee
from app.managers import EmployeeManager
from streamlit_app.utils.helpers import (
    sync_employee_to_warehouse,
    show_error,
    employee_label,
    validate_email,
)

st.set_page_config(page_title="Employees", page_icon="👥", layout="centered")

from streamlit_app.auth import require_login
require_login()

st.title("Employee Management")

# Hide the increment/decrement controls in Streamlit number inputs.
st.markdown(
    """
    <style>
    div[data-testid="stNumberInput"] button {
        display: none !important;
    }

    div[data-testid="stNumberInput"] input::-webkit-inner-spin-button,
    div[data-testid="stNumberInput"] input::-webkit-outer-spin-button {
        -webkit-appearance: none;
        margin: 0;
    }

    div[data-testid="stNumberInput"] input {
        -moz-appearance: textfield;
    }
    </style>
    """,
    unsafe_allow_html=True
)

employees = EmployeeManager()


# -------------------- COMMON FUNCTIONS --------------------

def get_employees():
    # No record-limit input is exposed in the UI.
    # The existing manager method requires a limit argument.
    return employees.list_employees(limit=1000000)


def find_employee(employee_number):
    records = get_employees()

    for record in records:
        if str(record.get("employee_number", "")).strip() == str(employee_number):
            return record

    return None


def get_department_id(department_name, department_names):
    for name, department_id in department_names.items():
        if name.strip().lower() == department_name.strip().lower():
            return department_id

    return None


def validate_employee_form(first_name, email, salary):
    if not first_name.strip():
        st.warning("First name is required.")
        return False

    if not validate_email(email):
        st.warning("Enter a valid email address.")
        return False

    if salary <= 0:
        st.warning("Salary cannot be zero or negative.")
        return False

    return True


# -------------------- LOAD DEPARTMENTS --------------------

try:
    departments = employees.list_departments()

    department_names = {
        d["department_name"]: d["department_id"]
        for d in departments
    }

    if not department_names:
        st.error("No departments found in employee_oltp.")
        st.stop()

except Exception as exc:
    show_error(exc)
    st.stop()


# -------------------- TABS --------------------

from streamlit_app.auth import is_admin

if is_admin():
    tab_add, tab_view, tab_update, tab_delete = st.tabs(
        ["Add Employee", "Find Records", "Update Employee", "Delete Employee"]
    )
else:
    tab_view = st.tabs(["Find Records"])[0]


# ==========================================================
# 1. ADD EMPLOYEE
# ==========================================================

if is_admin():
    with tab_add:

        st.subheader("Add New Employee")

        with st.form("add_employee_form", clear_on_submit=True):

            employee_number = st.text_input(
                "Employee Number *",
                placeholder="Example: 101",
                help="Enter numbers only. Characters are not accepted."
            )

            first_name = st.text_input("First Name *")
            last_name = st.text_input("Last Name")
            email = st.text_input("Email")

            hire_date = st.date_input(
                "Hire Date",
                value=date.today(),
                max_value=date.today()
            )


            department = st.selectbox(
                "Department Name *",
                options=list(department_names.keys())
            )


            job_role = st.text_input("Job Role")

            salary = st.number_input(
                "Salary",
                min_value=0.01,
                value=0.01,
                step=1000.0,
                format="%.2f"
            )

            submitted = st.form_submit_button(
                "Save Employee",
                type="primary"
            )

        if submitted:

            if not employee_number.strip().isdigit() or int(employee_number) <= 0:
                st.warning("Enter a valid positive Employee Number.")

            elif not validate_employee_form(first_name, email, salary):
                pass

            else:
                department_id = get_department_id(
                    department, department_names
                )

                if department_id is None:
                    st.error("Please select a valid department.")

                else:
                    try:
                        emp = Employee(
                            employee_number=str(int(employee_number)),
                            first_name=first_name.strip(),
                            last_name=last_name.strip() or None,
                            email=email.strip() or None,
                            hire_date=hire_date,
                            department_id=department_id,
                            job_role=job_role.strip() or None,
                            salary=Decimal(str(salary))
                        )

                        if not is_admin():
                            st.error("Only admins can add employees.")
                            st.stop()

                        new_id = employees.create_employee(emp)

                        st.success(
                            f"Employee created successfully. Database ID: {new_id}"
                        )

                        try:
                            sync_employee_to_warehouse()
                            st.success("Warehouse synchronization completed.")

                        except Exception as sync_exc:
                            st.warning(
                                f"Employee saved, but warehouse synchronization failed: {sync_exc}"
                            )

                    except Exception as exc:
                        show_error(exc)


# ==========================================================
# 2. FIND EMPLOYEE RECORDS
# ==========================================================

with tab_view:

    st.subheader("Find Employee Records")

    with st.form("find_employee_form"):

        first_filter = st.text_input("First Name")
        last_filter = st.text_input("Last Name")
        email_filter = st.text_input("Email")

        employee_number_filter = st.text_input("Employee Number",
            placeholder="Leave empty to include all employees",
            help="Enter an employee number to filter records."
        )

        department_options = ["All departments"] + list(department_names.keys())

        department_filter = st.selectbox(
            "Department Name",
            options=department_options
        )

        search = st.form_submit_button(
            "Search Records",
            type="primary"
        )

    employee_number_filter = employee_number_filter.strip()

    if search and employee_number_filter and not employee_number_filter.isdecimal():
        st.warning("⚠️ Invalid input. Employee Number must contain digits only.")

    elif search:

        try:
            rows = get_employees()

            # Validate optional employee number.
            if employee_number_filter.strip() and (
                not employee_number_filter.strip().isdigit()
                or int(employee_number_filter) <= 0
            ):
                st.error("Enter a valid positive Employee Number.")
                st.stop()

            # All departments means no department filtering.
            department_filter_id = None

            if department_filter != "All departments":
                department_filter_id = department_names[department_filter]

            filtered = []

            for row in rows:

                matches_first = (
                    not first_filter.strip()
                    or first_filter.strip().lower()
                    in str(row.get("first_name") or "").lower()
                )

                matches_last = (
                    not last_filter.strip()
                    or last_filter.strip().lower()
                    in str(row.get("last_name") or "").lower()
                )

                matches_email = (
                    not email_filter.strip()
                    or email_filter.strip().lower()
                    in str(row.get("email") or "").lower()
                )

                matches_number = (
                    not employee_number_filter
                    or str(row.get("employee_number"))
                    == str(int(employee_number_filter))
                )

                matches_department = (
                    department_filter_id is None
                    or row.get("department_id") == department_filter_id
                )

                if all([
                    matches_first,
                    matches_last,
                    matches_email,
                    matches_number,
                    matches_department
                ]):
                    filtered.append(row)

            if filtered:

                st.success(f"{len(filtered)} matching record(s) found.")

                st.dataframe(
                    pd.DataFrame(filtered),
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.info("No employee records match the given conditions.")

        except Exception as exc:
            show_error(exc)


# ==========================================================
# 3. UPDATE EMPLOYEE
# ==========================================================

if is_admin():
    with tab_update:

        if "update_success_message" not in st.session_state:
            st.session_state["update_success_message"] = None

        if "update_sync_warning" not in st.session_state:
            st.session_state["update_sync_warning"] = None

        # Display the success message after the successful rerun.
        if st.session_state["update_success_message"]:
            st.success(st.session_state["update_success_message"])
            st.session_state["update_success_message"] = None

        if st.session_state["update_sync_warning"]:
            st.warning(st.session_state["update_sync_warning"])
            st.session_state["update_sync_warning"] = None

        st.subheader("Update Employee Details")

        with st.form("find_update_employee_form"):

            update_number = st.number_input(
                "Enter Employee Number",
                min_value=1,
                value=1,
                step=1,
                format="%d"
            )

            find_update = st.form_submit_button("Check Employee")

        if find_update:

            st.session_state["update_success_message"] = None
            st.session_state["update_sync_warning"] = None

            try:
                record = find_employee(int(update_number))

                st.session_state["update_employee_record"] = record

                if record is None:
                    st.error("Employee record does not exist.")

                else:
                    st.success(
                        f"Employee found: {record.get('first_name')} "
                        f"{record.get('last_name') or ''}"
                    )

            except Exception as exc:
                st.session_state["update_employee_record"] = None
                show_error(exc)

        selected = st.session_state.get("update_employee_record")

        if selected:

            st.divider()
            st.write("Current Employee Details")

            st.dataframe(
                pd.DataFrame([selected]),
                use_container_width=True,
                hide_index=True
            )

            current_department = next(
                (
                    name for name, department_id in department_names.items()
                    if department_id == selected.get("department_id")
                ),
                ""
            )

            with st.form("update_employee_form"):

                upd_first = st.text_input(
                    "First Name *",
                    value=selected.get("first_name") or ""
                )

                upd_last = st.text_input(
                    "Last Name",
                    value=selected.get("last_name") or ""
                )

                upd_email = st.text_input(
                    "Email",
                    value=selected.get("email") or ""
                )

                upd_department = st.text_input(
                    "Department Name",
                    value=current_department
                )

                upd_role = st.text_input(
                    "Job Role",
                    value=selected.get("job_role") or ""
                )

                upd_salary = st.number_input(
                    "Salary",
                    min_value=0.0,
                    value=float(selected.get("salary") or 0),
                    step=1000.0
                )

                save_update = st.form_submit_button(
                    "Update Employee",
                    type="primary"
                )

            if save_update:

                department_id = get_department_id(
                    upd_department, department_names
                )

                if not validate_employee_form(
                    upd_first, upd_email, upd_salary
                ):
                    pass

                elif department_id is None:
                    st.error("Enter a valid existing department name.")

                else:

                    try:
                        # Verify that the employee still exists before updating.
                        current_record = find_employee(
                            selected["employee_number"]
                        )

                        if current_record is None:
                            st.error("Employee no longer exists. Update cancelled.")

                        else:
                            if not is_admin():
                                st.error("Only admins can add employees.")
                                st.stop()
                            employees.update_employee(
                                selected["employee_id"],
                                first_name=upd_first.strip(),
                                last_name=upd_last.strip() or None,
                                email=upd_email.strip() or None,
                                department_id=department_id,
                                job_role=upd_role.strip() or None,
                                salary=Decimal(str(upd_salary))
                            )

                            # Store success message for the next Streamlit execution.
                            st.session_state["update_success_message"] = (
                                "Employee updated successfully."
                            )

                            # Hide the employee details and update form.
                            st.session_state["update_employee_record"] = None

                            try:
                                sync_employee_to_warehouse()

                            except Exception as sync_exc:
                                st.session_state["update_sync_warning"] = (
                                    f"Employee updated, but warehouse synchronization failed: {sync_exc}"
                                )

                            # Re-render the page without the update section.
                            st.rerun()

                    except Exception as exc:
                        show_error(exc)



# ==========================================================
# 4. DELETE EMPLOYEE
# ==========================================================

if is_admin():
    with tab_delete:

        st.subheader("Delete Employee")

        # Initialize state before creating widgets
        if "delete_employee_record" not in st.session_state:
            st.session_state["delete_employee_record"] = None

        if "confirm_employee_delete" not in st.session_state:
            st.session_state["confirm_employee_delete"] = False

        if "delete_employee_status" not in st.session_state:
            st.session_state["delete_employee_status"] = None

        # Step 1: Find employee using manually entered employee number
        with st.form("find_delete_employee_form"):

            delete_number = st.number_input(
                "Enter Employee Number",
                min_value=1,
                value=1,
                step=1,
                format="%d"
            )

            find_delete = st.form_submit_button(
                "Check Employee",
                type="primary"
            )

        if find_delete:

            # Clear the previous selection before checking a new employee
            st.session_state["delete_employee_record"] = None
            st.session_state["confirm_employee_delete"] = False
            st.session_state["delete_employee_status"] = None

            try:
                record = find_employee(int(delete_number))

                if record is not None:
                    st.session_state["delete_employee_record"] = record
                else:
                    st.error("Employee record does not exist.")

            except Exception as exc:
                show_error(exc)

        # Step 2: Display deletion controls ONLY when employee exists
        selected_delete = st.session_state.get("delete_employee_record")

        if selected_delete:

            st.divider()

            st.success(
                f"Employee found: {selected_delete.get('first_name')} "
                f"{selected_delete.get('last_name') or ''}"
            )

            st.write("Employee Record to be Deleted")

            st.dataframe(
                pd.DataFrame([selected_delete]),
                use_container_width=True,
                hide_index=True
            )

            st.warning(
                "This operation permanently deletes the employee record. "
                "Related assignments or reviews may prevent deletion."
            )

            # Callback executes before the next widget instantiation
            def delete_selected_employee(record):

                try:
                    # Verify that the employee still exists
                    current_record = find_employee(
                        record["employee_number"]
                    )

                    if current_record is None:
                        st.session_state["delete_employee_status"] = (
                            "Employee no longer exists. Deletion cancelled."
                        )
                        return

                    employee_id = current_record.get("employee_id")

                    if employee_id is None:
                        raise ValueError(
                            "Employee database ID is missing. "
                            "Deletion cannot proceed."
                        )

                    if not is_admin():
                        st.error("Only admins can add employees.")
                        st.stop()

                    # Delete using the actual database employee ID
                    employees.delete_employee(employee_id)

                    st.session_state["delete_employee_status"] = (
                        "Employee deleted successfully."
                    )

                    # Clear selected record and confirmation
                    st.session_state["delete_employee_record"] = None
                    st.session_state["confirm_employee_delete"] = False

                except Exception as exc:
                    st.session_state["delete_employee_status"] = (
                        f"Unable to delete employee: {exc}"
                    )
                    st.session_state["confirm_employee_delete"] = False

            def cancel_employee_deletion():

                st.session_state["delete_employee_record"] = None
                st.session_state["confirm_employee_delete"] = False

            # Step 3: Confirmation checkbox
            st.checkbox(
                "I confirm that I want to delete this employee",
                key="confirm_employee_delete"
            )

            col1, col2 = st.columns(2)

            with col1:

                st.button(
                    "Delete Employee",
                    type="primary",
                    disabled=not st.session_state["confirm_employee_delete"],
                    on_click=delete_selected_employee,
                    args=(selected_delete,)
                )

            with col2:

                st.button(
                    "Cancel",
                    on_click=cancel_employee_deletion
                )

        # Display operation result
        status = st.session_state.get("delete_employee_status")

        if status:

            if status == "Employee deleted successfully.":
                st.success(status)
            else:
                st.error(status)

