import sys
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st
import re
from streamlit_app.auth import require_login, is_admin

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.entities import Project
from app.managers import EmployeeManager, ProjectManager

from streamlit_app.utils.employee_picker import (
    render_employee_picker
)

from streamlit_app.utils.helpers import (
    get_connection,
    show_error
)

st.set_page_config(page_title="Projects", page_icon="📁", layout="centered")

from streamlit_app.auth import require_login
require_login()

st.title("Project Management")

projects = ProjectManager()
employees = EmployeeManager()

if is_admin():
    tab_create, tab_find, tab_assign = st.tabs(
        ["Create", "Find projects", "Assign employee"]
    )
else:
    tab_find = st.tabs(["Find projects"])[0]

if is_admin():
    with tab_create:
        with st.form("create_project_form", clear_on_submit=True):
            project_name = st.text_input("Project name *",
                placeholder="Example: Employee Analytics_2 & Reports",
                max_chars=50,
                help=(
                    "3–50 characters. Allowed: letters, numbers, "
                    "spaces, underscores and ampersands. "
                    "At least one letter is required."
                )
            )
            description = st.text_area("Description")
            start_date = st.date_input("Start date", value=date.today())
            end_date = st.date_input("End date (optional)", value=None)
            status = st.selectbox("Status", ["Active", "Completed", "On Hold", "Cancelled"])
            submitted = st.form_submit_button("Save project", type="primary", use_container_width=True)
        if submitted:
            if not project_name.strip():
                st.warning("Project name is required.")
            elif end_date and end_date < start_date:
                st.warning("End date cannot be earlier than start date.")
            else:
                try:
                    project = Project(
                        project_name=project_name.strip(), description=description.strip() or None,
                        start_date=start_date, end_date=end_date, status=status,
                    )
                    project_id = projects.create_project(project)
                    st.success(f"Project saved. Project ID: {project_id}")
                    try:
                        conn = get_connection()
                        cur = conn.cursor()
                        try:
                            cur.execute("CALL employee_dw.sp_load_static_dimensions()")
                            while cur.nextset():
                                pass
                            conn.commit()
                        finally:
                            cur.close()
                            conn.close()
                        st.caption("Warehouse project dimension synchronized.")
                    except Exception as sync_exc:
                        st.warning(f"Project was saved, but warehouse synchronization failed: {sync_exc}")
                except Exception as exc:
                    show_error(exc)


with tab_find:

    st.subheader("Find Projects")

    with st.form("find_projects_form"):

        status_filter = st.selectbox(
            "Project Status",
            ["All", "Active", "Completed", "On Hold", "Cancelled"]
        )

        name_filter = st.text_input("Project Name")

        fetch_projects = st.form_submit_button(
            "Fetch Projects",
            type="primary",
            use_container_width=True
        )

    if fetch_projects:

        try:
            # Fetch only project records
            rows = projects.list_projects(
                None if status_filter == "All" else status_filter
            )

            # Filter by project name
            if name_filter.strip():
                search_name = name_filter.strip().lower()

                rows = [
                    row for row in rows
                    if search_name in str(
                        row.get("project_name") or ""
                    ).lower()
                ]

            if rows:
                st.success(f"{len(rows)} project(s) found.")

                st.dataframe(
                    pd.DataFrame(rows),
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.info("No projects match the selected conditions.")

        except Exception as exc:
            show_error(exc)


if is_admin():
    with tab_assign:

        st.subheader("Assign Employee to Project")

        # ---------------------------------------
        # SHOW EXISTING DUPLICATE ASSIGNMENTS
        # ---------------------------------------

        try:

            duplicates = projects.list_duplicate_assignments()

            if duplicates:

                st.warning(
                    "Existing duplicate assignments found. "
                    "Review these records before deciding "
                    "which assignments should be retained."
                )

                st.dataframe(
                    pd.DataFrame(duplicates),
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.success(
                    "No duplicate employee assignments found."
                )

        except Exception as exc:

            show_error(exc)

        st.divider()

        # ---------------------------------------
        # EMPLOYEE SEARCH
        # ---------------------------------------

        selected_employee = render_employee_picker(
            employees,
            "Find Employee",
            "project_employee"
        )

        # ---------------------------------------
        # PROJECT SELECTION
        # ---------------------------------------

        project_rows = projects.list_projects()

        if not project_rows:

            st.info(
                "Create a project before assigning employees."
            )

        elif selected_employee:

            project_options = {
                int(p["project_id"]): p
                for p in project_rows
            }

            project_id = st.selectbox(
                "Select Project",
                options=list(project_options.keys()),
                format_func=lambda pid: (
                    f"{project_options[pid]['project_name']} "
                    f"(ID: {pid})"
                )
            )

            with st.form("assign_employee_form"):

                allocation = st.number_input(
                    "Allocation Percentage (%)",
                    min_value=0.1,
                    max_value=100.0,
                    value=50.0,
                    step=5.0
                )

                assigned_date = st.date_input(
                    "Assigned Date",
                    value=date.today()
                )

                assignment_end_date = st.date_input(
                    "Assignment End Date",
                    value=None
                )

                assign = st.form_submit_button(
                    "Assign Employee",
                    type="primary",
                    use_container_width=True
                )

            if assign:

                if (
                    assignment_end_date
                    and assignment_end_date < assigned_date
                ):

                    st.error(
                        "Assignment end date cannot be earlier "
                        "than assigned date."
                    )

                else:

                    try:

                        assignment_id = projects.assign_employee(
                            int(selected_employee["employee_id"]),
                            int(project_id),
                            allocation_percentage=allocation,
                            assigned_date=assigned_date,
                            end_date=assignment_end_date
                        )

                        st.success(
                            "Employee successfully assigned. "
                            f"Assignment ID: {assignment_id}"
                        )

                    except Exception as exc:

                        show_error(exc)

