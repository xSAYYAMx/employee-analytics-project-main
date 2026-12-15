"""Data Access Layer managers for OLTP and OLAP operations."""

from decimal import Decimal
from typing import Optional

from .db_manager import DatabaseConnection
from .entities import Employee, Project, Review
from .exceptions import DatabaseOperationError, ValidationError


class BaseManager(DatabaseConnection):
    """Shared DAL base class. Inherits connection lifecycle from DatabaseConnection."""

    def __init__(self, config: Optional[dict] = None):
        # DatabaseConnection is singleton; manager objects themselves are not.
        super().__init__(config)

    def _run(self, sql: str, params: tuple = (), fetch: bool = False, many: bool = False):
        """Execute one parameterized statement with cleanup and error translation."""
        try:
            with self.connection(commit=not fetch) as conn:
                cursor = conn.cursor(dictionary=True)
                try:
                    cursor.execute(sql, params)
                    if fetch:
                        return cursor.fetchall()
                    return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
                finally:
                    cursor.close()
        except (ValidationError, DatabaseOperationError):
            raise
        except Exception as exc:
            raise DatabaseOperationError(f"Database operation failed: {exc}") from exc


class EmployeeManager(BaseManager):
    """CRUD operations for employee_oltp.employees."""

    def create_employee(self, employee: Employee) -> int:
        if not isinstance(employee, Employee):
            raise ValidationError("create_employee expects an Employee object.")
        sql = ("INSERT INTO employees (employee_number, first_name, last_name, email, hire_date, "
               "department_id, job_role, salary) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)")
        employee.employee_id = self._run(sql, tuple(employee.to_record().values()))
        return employee.employee_id

    def get_employee(self, employee_id: int) -> Optional[dict]:
        rows = self._run("SELECT * FROM employees WHERE employee_id = %s", (employee_id,), fetch=True)
        return rows[0] if rows else None


    def get_employee_by_number(self, employee_number: str) -> Optional[dict]:

        sql = """
            SELECT
                e.*,
                d.department_name,
                CONCAT(
                    e.first_name,
                    ' ',
                    COALESCE(e.last_name, '')
                ) AS full_name

            FROM employees e

            LEFT JOIN departments d
                ON e.department_id = d.department_id

            WHERE e.employee_number = %s
        """

        rows = self._run(sql,(str(employee_number).strip(),),fetch=True)

        return rows[0] if rows else None


    def list_employees(self, limit: int = 100, offset: int = 0) -> list:
        if limit <= 0 or offset < 0:
            raise ValidationError("Limit must be positive and offset cannot be negative.")
        return self._run("SELECT * FROM employees ORDER BY employee_id LIMIT %s OFFSET %s", (limit, offset), fetch=True)

    def search_employees(self, search_term: str, limit: int = 100):
        """
        Search employees directly from the database.

        Supports:
        - Employee Number
        - First Name
        - Last Name
        - Full Name
        """

        search_term = str(search_term or "").strip()

        if not search_term:
            return []

        if limit <= 0:
            raise ValidationError("Search limit must be positive.")

        search_pattern = f"%{search_term}%"

        sql = """
            SELECT
                e.employee_id,
                e.employee_number,
                e.first_name,
                e.last_name,
                e.department_id,
                d.department_name,
                CONCAT(
                    e.first_name,
                    ' ',
                    COALESCE(e.last_name, '')
                ) AS full_name

            FROM employees e

            LEFT JOIN departments d
                ON e.department_id = d.department_id

            WHERE
                e.employee_number LIKE %s
                OR e.first_name LIKE %s
                OR e.last_name LIKE %s
                OR CONCAT(
                    e.first_name,
                    ' ',
                    COALESCE(e.last_name, '')
                ) LIKE %s

            ORDER BY
                e.first_name,
                e.last_name,
                e.employee_number

            LIMIT %s
        """

        return self._run(
            sql,
            (
                search_pattern,
                search_pattern,
                search_pattern,
                search_pattern,
                limit
            ),
            fetch=True
        )

    def update_employee(self, employee_id: int, **fields) -> int:
        allowed = {"first_name", "last_name", "email", "hire_date", "department_id", "job_role", "salary"}
        if not fields or set(fields) - allowed:
            raise ValidationError(f"Provide valid fields to update: {', '.join(sorted(allowed))}.")
        if "email" in fields and fields["email"] and "@" not in fields["email"]:
            raise ValidationError("Please provide a valid email address.")
        if "salary" in fields and fields["salary"] is not None:
            if Decimal(str(fields["salary"])) <= 0:
                raise ValidationError("Salary must be greater than zero.")
        if "department_id" in fields and fields["department_id"] is not None:
            fields["department_id"] = int(fields["department_id"])
        assignments = ", ".join(f"{column} = %s" for column in fields)
        return self._run(f"UPDATE employees SET {assignments} WHERE employee_id = %s", (*fields.values(), employee_id))

    def delete_employee(self, employee_id: int) -> int:
        return self._run("DELETE FROM employees WHERE employee_id = %s", (employee_id,))

    def list_departments(self) -> list:
        return self._run("SELECT department_id, department_name FROM departments ORDER BY department_name", fetch=True)


class ProjectManager(BaseManager):
    """CRUD operations for projects and employee-project assignments."""

    def create_project(self, project: Project) -> int:
        if not isinstance(project, Project):
            raise ValidationError(
                "create_project expects a Project object."
            )

        from .entities import normalize_project_name

        project.project_name = normalize_project_name(
            project.project_name
        )

        # Case-insensitive duplicate check
        existing = self._run(
            """
            SELECT project_id
            FROM projects
            WHERE LOWER(TRIM(project_name)) = LOWER(%s)
            """,
            (project.project_name,),
            fetch=True
        )

        if existing:
            raise ValidationError(
                "A project with this name already exists."
            )

        sql = """
            INSERT INTO projects (
                project_name,
                description,
                start_date,
                end_date,
                status
            )
            VALUES (%s, %s, %s, %s, %s)
        """

        params = (
            project.project_name,
            project.description,
            project.start_date,
            project.end_date,
            project.status
        )

        try:
            project.project_id = self._run(sql, params)

        except DatabaseOperationError as exc:

            # Handle duplicate-key errors, including concurrent requests.
            if "1062" in str(exc):
                raise ValidationError(
                    "A project with this name already exists."
                ) from exc

            raise

        return project.project_id

    def get_project(self, project_id: int) -> Optional[dict]:
        rows = self._run("SELECT * FROM projects WHERE project_id = %s", (project_id,), fetch=True)
        return rows[0] if rows else None

    def list_projects(self, status: Optional[str] = None) -> list:
        if status:
            return self._run("SELECT * FROM projects WHERE status = %s ORDER BY start_date DESC", (status,), fetch=True)
        return self._run("SELECT * FROM projects ORDER BY start_date DESC", fetch=True)

    def update_project(self, project_id: int, **fields) -> int:
        allowed = {"project_name", "description", "start_date", "end_date", "status"}
        if not fields or set(fields) - allowed:
            raise ValidationError(f"Provide valid project fields: {', '.join(sorted(allowed))}.")
        assignments = ", ".join(f"{column} = %s" for column in fields)
        return self._run(f"UPDATE projects SET {assignments} WHERE project_id = %s", (*fields.values(), project_id))

    def delete_project(self, project_id: int) -> int:
        return self._run("DELETE FROM projects WHERE project_id = %s", (project_id,))

    def assign_employee(self,employee_id: int,project_id: int,allocation_percentage: float = 100.0,assigned_date=None,end_date=None) -> int:
        if not 0 < float(allocation_percentage) <= 100:
            raise ValidationError(
                "Allocation percentage must be greater than 0 "
                "and at most 100."
            )

        # Check if this employee is already assigned
        existing = self._run(
            """
            SELECT assignment_id
            FROM assignments
            WHERE employee_id = %s
            AND project_id = %s
            LIMIT 1
            """,
            (employee_id, project_id),
            fetch=True
        )

        if existing:
            raise ValidationError(
                "Employee is already assigned to this project"
            )

        sql = """
            INSERT INTO assignments (
                employee_id,
                project_id,
                assigned_date,
                end_date,
                allocation_percentage
            )
            VALUES (
                %s,
                %s,
                COALESCE(%s, CURDATE()),
                %s,
                %s
            )
        """

        try:
            return self._run(
                sql,
                (
                    employee_id,
                    project_id,
                    assigned_date,
                    end_date,
                    allocation_percentage
                )
            )

        except DatabaseOperationError as exc:

            if "1062" in str(exc):
                raise ValidationError(
                    "Employee is already assigned to this project"
                ) from exc

            raise

    def list_assignments(self, employee_id: Optional[int] = None) -> list:
        sql = ("SELECT a.*, e.employee_number, CONCAT(e.first_name, ' ', COALESCE(e.last_name,'')) AS employee_name, "
               "p.project_name FROM assignments a JOIN employees e ON a.employee_id=e.employee_id "
               "JOIN projects p ON a.project_id=p.project_id")
        if employee_id is not None:
            return self._run(sql + " WHERE a.employee_id=%s ORDER BY a.assigned_date DESC", (employee_id,), fetch=True)
        return self._run(sql + " ORDER BY a.assigned_date DESC", fetch=True)

    
    def list_duplicate_assignments(self) -> list:
        """
        Find employees assigned to the same project more than once.
        Does not delete or modify any records.
        """
        sql = """
            SELECT
                a.employee_id,
                e.employee_number,
                CONCAT(e.first_name, ' ', COALESCE(e.last_name, '')) AS employee_name,
                a.project_id,
                p.project_name,
                COUNT(*) AS assignment_count,
                GROUP_CONCAT(a.assignment_id ORDER BY a.assignment_id) AS assignment_ids
            FROM assignments a
            JOIN employees e
                ON a.employee_id = e.employee_id
            JOIN projects p
                ON a.project_id = p.project_id
            GROUP BY
                a.employee_id,
                e.employee_number,
                e.first_name,
                e.last_name,
                a.project_id,
                p.project_name
            HAVING COUNT(*) > 1
            ORDER BY p.project_name, employee_name
        """

        return self._run(sql, fetch=True)



class ReviewManager(BaseManager):
    """CRUD operations for performance reviews."""

    def create_review(self, review: Review) -> int:
        if not isinstance(review, Review):
            raise ValidationError("create_review expects a Review object.")
        sql = ("INSERT INTO reviews (employee_id, reviewer_id, review_date, performance_score, "
               "performance_rating, comments) VALUES (%s,%s,%s,%s,%s,%s)")
        params = (review.employee_id, review.reviewer_id, review.review_date, review.performance_score, review.performance_rating, review.comments)
        review.review_id = self._run(sql, params)
        return review.review_id

    def get_review(self, review_id: int) -> Optional[dict]:
        rows = self._run("SELECT * FROM reviews WHERE review_id=%s", (review_id,), fetch=True)
        return rows[0] if rows else None

    def list_reviews(self, employee_id: Optional[int] = None, limit: int = 100) -> list:
        if limit <= 0:
            raise ValidationError("Limit must be positive.")
        sql = ("SELECT r.*, CONCAT(e.first_name,' ',COALESCE(e.last_name,'')) AS employee_name, "
               "CONCAT(rv.first_name,' ',COALESCE(rv.last_name,'')) AS reviewer_name "
               "FROM reviews r JOIN employees e ON r.employee_id=e.employee_id "
               "JOIN employees rv ON r.reviewer_id=rv.employee_id")
        if employee_id is not None:
            return self._run(sql + " WHERE r.employee_id=%s ORDER BY r.review_date DESC LIMIT %s", (employee_id, limit), fetch=True)
        return self._run(sql + " ORDER BY r.review_date DESC LIMIT %s", (limit,), fetch=True)

    def update_review(self, review_id: int, **fields) -> int:
        allowed = {"review_date", "performance_score", "performance_rating", "comments", "reviewer_id"}
        if not fields or set(fields) - allowed:
            raise ValidationError(f"Provide valid review fields: {', '.join(sorted(allowed))}.")
        if "performance_score" in fields and not 0 <= Decimal(str(fields["performance_score"])) <= 5:
            raise ValidationError("Performance score must be between 0 and 5.")
        assignments = ", ".join(f"{column} = %s" for column in fields)
        return self._run(f"UPDATE reviews SET {assignments} WHERE review_id=%s", (*fields.values(), review_id))

    def delete_review(self, review_id: int) -> int:
        return self._run("DELETE FROM reviews WHERE review_id=%s", (review_id,))


class AnalyticsManager(BaseManager):
    """Read-only analytical queries against the existing employee_dw schema."""

    def yearly_performance_trend(self) -> list:
        sql = ("SELECT d.calendar_year, ROUND(AVG(f.performance_score),2) AS avg_score, "
               "COUNT(*) AS review_count FROM employee_dw.Fact_PerformanceReviews f "
               "JOIN employee_dw.Dim_Date d ON f.date_sk=d.date_sk "
               "GROUP BY d.calendar_year ORDER BY d.calendar_year")
        return self._run(sql, fetch=True)

    def top_employees_by_department(self,top_n: int = 10,department: Optional[str] = None) -> list:

        if top_n <= 0:
            raise ValidationError(
                "Number of rows must be positive."
            )

        sql = """
            SELECT
                de.employee_number,
                de.full_name,
                dd.department_name,

                ROUND(
                    AVG(f.performance_score),
                    2
                ) AS avg_score

            FROM employee_dw.Fact_PerformanceReviews f

            JOIN employee_dw.Dim_Employee de
                ON f.employee_sk = de.employee_sk

            JOIN employee_dw.Dim_Department dd
                ON f.department_sk = dd.department_sk

        """

        params = ()

        if department and department != "All":

            sql += """
                WHERE dd.department_name = %s
            """

            params = (department,)

        sql += """
            GROUP BY
                de.employee_number,
                de.full_name,
                dd.department_name

            ORDER BY
                avg_score DESC,
                de.full_name

            LIMIT %s
        """

        params += (top_n,)

        return self._run(
            sql,
            params,
            fetch=True
        )
    
    def attrition_by_department(self) -> list:
        """Attrition is in staging_employees in the supplied SQL, not in the OLTP/DW tables."""
        sql = ("SELECT Department AS department_name, COUNT(*) AS employee_count, "
               "SUM(CASE WHEN Attrition='Yes' THEN 1 ELSE 0 END) AS attrition_count, "
               "ROUND(100.0*SUM(CASE WHEN Attrition='Yes' THEN 1 ELSE 0 END)/COUNT(*),2) AS attrition_pct "
               "FROM employee_staging.staging_employees GROUP BY Department ORDER BY attrition_pct DESC")
        return self._run(sql, fetch=True)

    def project_allocation_summary(self) -> list:
        sql = ("SELECT p.project_id,p.project_name,p.status,COUNT(a.assignment_id) AS assigned_employees, "
               "ROUND(COALESCE(SUM(a.allocation_percentage),0),2) AS total_allocation_pct "
               "FROM employee_oltp.projects p LEFT JOIN employee_oltp.assignments a ON p.project_id=a.project_id "
               "GROUP BY p.project_id,p.project_name,p.status ORDER BY assigned_employees DESC")
        return self._run(sql, fetch=True)

    def list_analytics_departments(self):

        sql = """
            SELECT DISTINCT
                department_name

            FROM employee_dw.Dim_Department

            WHERE department_name IS NOT NULL

            ORDER BY department_name
        """

        return self._run(sql,fetch=True)