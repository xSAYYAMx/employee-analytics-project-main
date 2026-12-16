# Employee Analytics Platform

An end-to-end HR & Workforce Analytics platform built with **Python**, **MySQL**, **Streamlit**, and **Plotly**. It combines a normalized OLTP operational database, a Star Schema OLAP data warehouse (with SCD Type 2 employee history), a layered Python data-access tier, and a role-authenticated Streamlit web application.

---

## Key Features

- **Role-Based Authentication (`bcrypt`)**: Secure login with `admin` and `user` roles stored in MySQL (`users` table), plus an admin-only sidebar form and CLI utility (`scripts/create_user.py`) for user provisioning.
- **Employee Management**: Create, search, update, and delete employee records across departments.
- **Project Management**: Search projects and assign employees with allocation percentages and date ranges.
- **Performance Reviews**: Record and retrieve employee performance reviews and ratings.
- **Executive Analytics Dashboard**: Interactive Plotly visualizations for:
  - Yearly performance trends
  - Attrition by department
  - Top employees by department
  - Project allocation & bottlenecks
- **Multi-Tier Database Architecture**:
  - **Staging (`employee_staging`)**: Raw & historical employee ingestion tables.
  - **OLTP (`employee_oltp`)**: Normalized operational schema (`departments`, `employees`, `projects`, `assignments`, `reviews`, `users`).
  - **OLAP (`employee_dw`)**: Star schema (`Dim_Department`, `Dim_Employee` with SCD Type 2, `Dim_Project`, `Dim_Date`, `Fact_PerformanceReviews`) populated via stored procedures.
- **Cloud-Ready MySQL Connectivity**: Thread-safe `DatabaseConnection` singleton supporting local `.env` configuration and Streamlit Cloud `st.secrets` (including PEM SSL CA certificates for managed MySQL providers such as Aiven).

---

## Project Structure

```text
employee-analytics-cloud-fix/
├── app/
│   ├── __init__.py
│   ├── db_manager.py              # Thread-safe DatabaseConnection singleton & SSL config
│   ├── entities.py                # Validated dataclasses: Employee, Project, Review
│   ├── exceptions.py              # ApplicationError, ConfigurationError, DatabaseOperationError, ValidationError
│   └── managers.py                # EmployeeManager, ProjectManager, ReviewManager, AnalyticsManager
├── database/
│   ├── staging/
│   │   └── Phase 1 script.sql     # employee_staging schema (staging_employees, staging_employee_history)
│   ├── oltp/
│   │   ├── Phase_2_OLTP.sql       # employee_oltp schema & seed data
│   │   └── create_users_table.sql # users table for authentication
│   └── olap/
│       └── Phase_2_OLAP.sql       # employee_dw star schema & ETL stored procedures
├── diagrams/
│   ├── employee_OLTP_ER_diagram.drawio
│   └── employee_OLAP_star_schema.drawio
├── scripts/
│   ├── create_user.py             # CLI tool to create admin/user accounts
│   ├── data_synthesizer.py        # Generates 100,000 synthetic employees from IBM HR dataset
│   └── historical_generator.py    # Generates SCD Type 2 history (2022–2026)
├── streamlit_app/
│   ├── Home.py                    # App entry point, secrets loading, and login gate
│   ├── auth.py                    # bcrypt authentication and user management UI
│   ├── components/
│   │   ├── charts.py
│   │   ├── forms.py
│   │   └── metrics.py
│   ├── pages/
│   │   ├── 1_Employee_Management.py
│   │   ├── 2_Project_Management.py
│   │   ├── 3_Performance_Reviews.py
│   │   └── 4_Analytics_Dashboard.py
│   └── utils/
│       ├── employee_picker.py
│       └── helpers.py
├── phase3_test.py                 # Integration checks for Singleton & CRUD managers
├── test_db.py                     # Sample DB/manager usage script
├── Project_documentation.docx
└── requirements.txt
```

---

## Prerequisites

- **Python** 3.10+
- **MySQL** 8.0+ (local instance or managed cloud MySQL with optional SSL CA)

---

## Setup & Installation

### 1. Clone & Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Initialize the MySQL Databases

Run the SQL scripts in order against your MySQL server:

1. **Staging** (optional, if running the synthetic data pipeline):
   ```bash
   mysql -u root -p < "database/staging/Phase 1 script.sql"
   ```
2. **OLTP Schema & Seed Data**:
   ```bash
   mysql -u root -p < database/oltp/Phase_2_OLTP.sql
   mysql -u root -p < database/oltp/create_users_table.sql
   ```
3. **OLAP Data Warehouse & Stored Procedures**:
   ```bash
   mysql -u root -p < database/olap/Phase_2_OLAP.sql
   ```

### 3. Configure Environment Variables

#### Local Development (`.env`)

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=employee_oltp
DB_CONNECT_TIMEOUT=10
# Optional: path to SSL CA certificate file
# DB_SSL_CA=/path/to/ca.pem
```

#### Streamlit Cloud (`st.secrets`)

In Streamlit Cloud's Secrets settings, configure the same keys (with `DB_SSL_CA` containing the full PEM certificate text if using SSL):

```toml
DB_HOST = "your-mysql-host"
DB_PORT = "3306"
DB_USER = "your-user"
DB_PASSWORD = "your-password"
DB_NAME = "employee_oltp"
DB_CONNECT_TIMEOUT = "10"
DB_SSL_CA = """-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----"""
```

### 4. Create an Initial User

Run the interactive CLI script to create an `admin` or `user` account:

```bash
python scripts/create_user.py
```

### 5. Run the Streamlit Application

```bash
streamlit run streamlit_app/Home.py
```

---

## Data Synthesis & Verification Scripts

- **Synthetic Data Generation** (requires `data/raw/WA_Fn-UseC_-HR-Employee-Attrition.csv`):
  ```bash
  python scripts/data_synthesizer.py
  python scripts/historical_generator.py
  ```
- **Phase 3 Integration Tests** (verifies `DatabaseConnection` singleton and `EmployeeManager` / `ProjectManager` / `ReviewManager` operations against the configured MySQL database):
  ```bash
  python phase3_test.py
  ```

---

## OLTP ER Diagrams

The operational relational schema diagram is located in [`diagrams/employee_OLTP_ER_diagram.drawio`](diagrams/employee_OLTP_ER_diagram.drawio).

![OLTP diagram](image.png)

---

## OLAP ER Diagrams

The data warehouse Star Schema diagram (`Dim_Department`, `Dim_Employee`, `Dim_Project`, `Dim_Date`, and `Fact_PerformanceReviews`) is located in [`diagrams/employee_OLAP_star_schema.drawio`](diagrams/employee_OLAP_star_schema.drawio).

![OLAP diagram](image-1.png)

---

## System Architecture Diagram

The system architecture diagram is located in [`diagrams/system_architecture_diagram.drawio`](diagrams/system_architecture_diagram.drawio).

![System Architecture diagram](image-2.png)

---

## Application Screenshots

<!-- Add exported screenshots below (e.g., under assets/screenshots/) -->

### Login & Home
<!-- ![Login & Home](assets/screenshots/home.png) -->

### Employee Management
<!-- ![Employee Management](assets/screenshots/employee_management.png) -->

### Project Management
<!-- ![Project Management](assets/screenshots/project_management.png) -->

### Performance Reviews
<!-- ![Performance Reviews](assets/screenshots/performance_reviews.png) -->

### Executive Analytics Dashboard
<!-- ![Executive Analytics Dashboard](assets/screenshots/analytics_dashboard.png) -->
