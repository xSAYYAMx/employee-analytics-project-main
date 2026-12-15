from pathlib import Path
import sys

import bcrypt
import streamlit as st
from dotenv import load_dotenv

# Locate project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Load local environment variables
load_dotenv(PROJECT_ROOT / ".env")

from app.db_manager import DatabaseConnection


def authenticate_user(username, password):
    """Verify username and password against MySQL."""

    db = DatabaseConnection()

    try:
        with db.connection() as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT password_hash, role, is_active
                FROM users
                WHERE username = %s
                """,
                (username,)
            )

            user = cursor.fetchone()
            cursor.close()

        if not user:
            return False, None

        password_hash, role, is_active = user

        if not is_active:
            return False, None

        if isinstance(password_hash, str):
            password_hash = password_hash.encode("utf-8")

        password_valid = bcrypt.checkpw(
            password.encode("utf-8"),
            password_hash
        )

        if password_valid:
            return True, role

        return False, None

    except Exception as e:
        st.error(f"Authentication error: {e}")
        return False, None

def create_user(username, password, role):
    """Create a new user. Returns (success, message)."""

    username = (username or "").strip()

    if not username or len(username) > 50:
        return False, "Username must contain 1-50 characters."

    if len(password) < 5:
        return False, "Password must contain at least 5 characters."

    if len(password.encode("utf-8")) > 72:
        return False, "Password must not exceed 72 bytes."

    if role not in ("admin", "user"):
        return False, "Invalid role."

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    try:
        db = DatabaseConnection()

        with db.connection(commit=True) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT INTO users
                (username, password_hash, role)
                VALUES (%s, %s, %s)
                """,
                (username, password_hash, role)
            )

            cursor.close()

        return True, f"User '{username}' created."

    except Exception as e:
        if "Duplicate entry" in str(e):
            return False, f"Username '{username}' already exists."
        return False, f"Could not create user: {e}"


def show_add_user_box():
    """Admin-only sidebar form for adding users."""

    with st.expander("➕ Add new user"):

        with st.form("add_user_form", clear_on_submit=True):

            new_username = st.text_input("Username")
            new_password = st.text_input("Password", type="password")
            confirm_password = st.text_input(
                "Confirm password",
                type="password"
            )
            new_role = st.selectbox("Role", ["user", "admin"])

            submitted = st.form_submit_button(
                "Create user",
                use_container_width=True
            )

        if submitted:
            if new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                ok, msg = create_user(new_username, new_password, new_role)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

def show_login():
    """Display the login interface."""

    st.title("Employee Analytics Platform")
    st.subheader("Welcome back")
    st.caption("Sign in to access your workspace.")

    with st.form("login_form"):

        username = st.text_input("Username")

        password = st.text_input(
            "Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Sign In",
            type="primary",
            use_container_width=True
        )

        if submitted:

            if not username.strip() or not password:
                st.warning("Enter both username and password.")

            else:
                success, role = authenticate_user(
                    username.strip(),
                    password
                )

                if success:
                    st.session_state["authenticated"] = True
                    st.session_state["username"] = username.strip()
                    st.session_state["role"] = role

                    st.rerun()

                else:
                    st.error("Invalid username or password.")


def is_authenticated():
    """Check whether the current session is authenticated."""

    return st.session_state.get("authenticated", False)


def logout():
    """Clear authentication session."""

    for key in ["authenticated", "username", "role"]:
        st.session_state.pop(key, None)

    st.rerun()

def require_login():
    """Protect a Streamlit page from unauthenticated access."""

    if not is_authenticated():
        st.warning("Please log in to access this page.")
        st.stop()

    with st.sidebar:
        st.write(f"Logged in as: **{st.session_state['username']}**")
        st.caption(f"Role: {st.session_state['role']}")

        if st.button("Logout", use_container_width=True):
            logout()
            
        if st.session_state.get("role") == "admin":
            show_add_user_box()


def is_admin():
    """Check whether the logged-in user is an admin."""
    return st.session_state.get("role") == "admin"


def require_admin():
    """Prevent non-admin users from performing admin operations."""
    require_login()

    if not is_admin():
        st.error("Access denied. Admin privileges are required.")
        st.stop()