
import sys
from pathlib import Path
from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

from streamlit_app.auth import require_login, is_admin

PROJECT_ROOT = Path(__file__).resolve().parents[2]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.entities import Review
from app.managers import EmployeeManager, ReviewManager

from streamlit_app.utils.employee_picker import (
    render_employee_picker
)

from streamlit_app.utils.helpers import (
    refresh_review_fact,
    show_error
)

st.set_page_config(
    page_title="Performance Reviews",
    page_icon="⭐",
    layout="centered"
)

from streamlit_app.auth import require_login
require_login()

st.title("Performance Reviews")

employees = EmployeeManager()
reviews = ReviewManager()

if is_admin():
    tab_add, tab_find = st.tabs(
        ["Add Review", "Find Reviews"]
    )
else:
    tab_find = st.tabs(["Find Reviews"])[0]

# ==================================================
# 1. ADD REVIEW
# ==================================================

if is_admin():
    with tab_add:

        st.subheader("Add Performance Review")

        st.caption(
            "Enter the employee's full name. "
            "You can also search using Employee Number."
        )

        selected_employee = render_employee_picker(
            employees,
            "Employee Being Reviewed",
            "add_review_employee"
        )

        st.divider()

        selected_reviewer = render_employee_picker(
            employees,
            "Reviewer",
            "add_review_reviewer"
        )

        if selected_employee and selected_reviewer:

            st.write(
                f"**Employee:** {selected_employee['full_name']}"
            )

            st.write(
                f"**Employee Number:** "
                f"{selected_employee['employee_number']}"
            )

            with st.form("add_review_form"):

                review_date = st.date_input(
                    "Review Date",
                    value=date.today(),
                    max_value=date.today()
                )

                score = st.slider(
                    "Performance Score",
                    min_value=0.0,
                    max_value=5.0,
                    value=4.0,
                    step=0.1
                )

                rating = st.selectbox(
                    "Performance Rating",
                    [
                        "Needs Improvement",
                        "Meets Expectations",
                        "Exceeds Expectations",
                        "Outstanding"
                    ]
                )

                comments = st.text_area("Comments")

                submitted = st.form_submit_button(
                    "Save Review",
                    type="primary",
                    use_container_width=True
                )

            if submitted:

                try:

                    review = Review(
                        employee_id=int(
                            selected_employee["employee_id"]
                        ),

                        reviewer_id=int(
                            selected_reviewer["employee_id"]
                        ),

                        review_date=review_date,

                        performance_score=Decimal(
                            str(score)
                        ),

                        performance_rating=rating,

                        comments=comments.strip() or None
                    )

                    review_id = reviews.create_review(review)

                    st.success(
                        "Performance review saved successfully. "
                        f"Review ID: {review_id}"
                    )

                    # Preserve existing warehouse synchronization

                    try:

                        refresh_review_fact()


                    except Exception as sync_exc:

                        st.warning(
                            "Review was saved, but warehouse refresh failed: "
                            f"{sync_exc}"
                        )

                except Exception as exc:

                    show_error(exc)

        else:

            st.info(
                "Search and select both the employee and reviewer "
                "before creating the review."
            )


# ==================================================
# 2. FIND REVIEWS
# ==================================================

with tab_find:

    st.subheader("Find Employee Reviews")

    st.write(
        "Search using the employee's full name "
        "or Employee Number."
    )

    selected_employee = render_employee_picker(
        employees,
        "Find Employee",
        "find_review_employee"
    )

    if selected_employee:

        employee_id = int(
            selected_employee["employee_id"]
        )

        employee_name = selected_employee["full_name"]

        st.success(
            f"Selected Employee: {employee_name} "
            f"({selected_employee['employee_number']})"
        )

        try:

            rows = reviews.list_reviews(
                employee_id=employee_id,
                limit=5000
            )

            if rows:

                st.write(
                    f"**Total Reviews:** {len(rows)}"
                )

                st.dataframe(
                    pd.DataFrame(rows),
                    use_container_width=True,
                    hide_index=True
                )

            else:

                st.info(
                    f"No performance reviews found for "
                    f"{employee_name}."
                )

        except Exception as exc:

            show_error(exc)
