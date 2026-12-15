
from pathlib import Path
import sys

import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

# Load Streamlit Cloud Secrets into environment variables.
try:
    secrets = st.secrets

    for key in (
        "DB_HOST",
        "DB_PORT",
        "DB_USER",
        "DB_PASSWORD",
        "DB_NAME",
        "DB_CONNECT_TIMEOUT",
    ):
        if key in secrets:
            os.environ[key] = str(secrets[key])

    # Streamlit Cloud stores the CA certificate as PEM text.
    ssl_ca_content = secrets.get("DB_SSL_CA")
    if ssl_ca_content:
        ca_path = Path(tempfile.gettempdir()) / "aiven_ca.pem"
        ca_path.write_text(str(ssl_ca_content).strip() + "\n")
        os.environ["DB_SSL_CA"] = str(ca_path)

except Exception:
    # Local development continues using the .env file.
    pass

from streamlit_app.auth import (
    is_authenticated,
    show_login,
    require_login
)

st.set_page_config(
    page_title="Employee Analytics",
    page_icon="📊",
    layout="centered"
)

# Show login screen if user is not authenticated
if not is_authenticated():
    show_login()
    st.stop()

# Protect the Home page
require_login()

st.title("Employee Analytics Platform")

st.write(
    "Manage employee records, projects, "
    "performance reviews, and workforce analytics."
)

st.markdown(
    """
    **Use the sidebar to open:**

    - Employee Management — add, find, update, and delete employees.
    - Project Management — create projects and assign employees.
    - Performance Reviews — record and retrieve reviews.
    - Executive Analytics — view performance, attrition, and allocation summaries.
    """
)

st.success(
    f"Welcome, {st.session_state['username']}!"
)
