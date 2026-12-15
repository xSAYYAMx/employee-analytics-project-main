import streamlit as st


def render_employee_picker(employee_manager, label, key):

    st.markdown(f"**{label}**")

    search = st.text_input(
        "Search by Name or Employee Number",
        placeholder="Example: Asha Rao or 100001",
        key=f"{key}_search"
    )

    if st.button(
        "Search Employees",
        key=f"{key}_button"
    ):

        st.session_state.pop(
            f"{key}_selected",
            None
        )

        if not search.strip():

            st.session_state[f"{key}_results"] = []

            st.warning(
                "Please enter a name or Employee Number."
            )

        else:
            
            try:
                search_term = search.strip()

                # If the search contains only digits,
                # search by exact Employee Number.
                if search_term.isdigit():
                    employee = employee_manager.get_employee_by_number(
                        search_term
                    )
                    results = [employee] if employee else []

                # Otherwise, search by employee name.
                else:
                    results = employee_manager.search_employees(
                        search_term,
                        limit=100
                    )

                if results:
                    st.session_state[f"{key}_selected"] = int(results[0]["employee_id"])

            except Exception as exc:
                st.error(str(exc))
                st.session_state[f"{key}_results"] = []

    results = st.session_state.get(
        f"{key}_results",
        []
    )

    if not results:
        return None

    st.write(
        f"**{len(results)} matching employee(s) found.**"
    )

    # Display all matching employees
    employee_table = []

    for employee in results:

        employee_table.append({
            "Name": employee["full_name"],
            "Employee Number": employee["employee_number"],
            "Department": employee["department_name"] or "N/A"
        })

    st.dataframe(
        employee_table,
        use_container_width=True,
        hide_index=True
    )

    # Map unique employee IDs to records
    employee_options = {
        int(employee["employee_id"]): employee
        for employee in results
    }

    def employee_format(employee_id):

        employee = employee_options[employee_id]

        return (
            f"{employee['full_name']} | "
            f"{employee['employee_number']} | "
            f"{employee['department_name'] or 'N/A'}"
        )

    selected_id = st.selectbox(
        "Select Employee",
        options=list(employee_options.keys()),
        format_func=employee_format,
        key=f"{key}_selected"
    )

    return employee_options[selected_id]