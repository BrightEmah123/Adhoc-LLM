from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine 

from adhoc.connectors.base import QueryResult 
from adhoc.core.exceptions import (
    DatabaseConnectionError,
    MetaDataError,
    QueryExecutionError
)


class DuckDBConnector:
    def __init__(
        self,
        url: str = "duckdb:///:memory:",
        max_rows: int = 1000,
        read_only: bool = False,
    ):
        self.url = url
        self.max_rows = max_rows
        self.read_only = read_only
        self._engine: Engine | None = None

    @property
    def dialect(self) -> str:
        return "duckdb"

    def connect(self) -> None:
        """Create the SQLAlchemy engine and establish a connection."""
        if self._engine is not None:
            return

        connect_args = {}

        if self.read_only and ":memory:" not in self.url:
            connect_args["read_only"] = True

        try:
            self._engine = create_engine(
                self.url,
                connect_args=connect_args,
            )

            with self._engine.connect():
                pass

        except Exception as exc:
            self.close()
            raise DatabaseConnectionError(
                f"Could not connect to DuckDB: {exc}"
            ) from exc

    def get_schema(self) -> dict[str, Any]:
        """
        Discover DuckDB tables, columns, primary keys and foreign keys.

        Uses DuckDB's native metadata functions because some SQLAlchemy
        Inspector reflection operations are not supported reliably by
        the installed DuckDB dialect.
        """
        if self._engine is None:
            self.connect()

        try:
            with self._engine.connect() as connection:

                # 1. Discover tables.
                table_rows = connection.execute(
                    text("""
                        SELECT
                            table_catalog,
                            table_schema,
                            table_name
                        FROM information_schema.tables
                        WHERE table_type = 'BASE TABLE'
                          AND table_schema NOT IN (
                              'information_schema',
                              'pg_catalog'
                          )
                        ORDER BY
                            table_catalog,
                            table_schema,
                            table_name
                    """)
                ).mappings().all()

                schemas: dict[str, dict[str, Any]] = {}
                table_lookup: dict[tuple[str, str], dict[str, Any]] = {}

                for row in table_rows:
                    catalog_name = row["table_catalog"]
                    schema_name = row["table_schema"]
                    table_name = row["table_name"]

                    full_schema_name = f"{catalog_name}.{schema_name}"

                    if full_schema_name not in schemas:
                        schemas[full_schema_name] = {
                            "name": full_schema_name,
                            "tables": [],
                        }

                    table = {
                        "name": table_name,
                        "schema_name": full_schema_name,
                        "columns": [],
                        "primary_key": [],
                        "foreign_keys": [],
                    }

                    schemas[full_schema_name]["tables"].append(table)

                    table_lookup[
                        (full_schema_name, table_name)
                    ] = table

                # 2. Discover columns.
                column_rows = connection.execute(
                    text("""
                        SELECT
                            table_catalog,
                            table_schema,
                            table_name,
                            column_name,
                            data_type,
                            is_nullable,
                            column_default
                        FROM information_schema.columns
                        ORDER BY
                            table_catalog,
                            table_schema,
                            table_name,
                            ordinal_position
                    """)
                ).mappings().all()

                for row in column_rows:
                    full_schema_name = (
                        f"{row['table_catalog']}.{row['table_schema']}"
                    )

                    table = table_lookup.get(
                        (full_schema_name, row["table_name"])
                    )

                    if table is None:
                        continue

                    table["columns"].append({
                        "name": row["column_name"],
                        "type": row["data_type"],
                        "nullable": row["is_nullable"] == "YES",
                        "default": row["column_default"],
                        "primary_key": False,
                    })

                # 3. Discover primary and foreign key constraints.
                constraint_rows = connection.execute(
                    text("""
                        SELECT
                            database_name,
                            schema_name,
                            table_name,
                            constraint_type,
                            constraint_column_names,
                            referenced_table,
                            referenced_column_names
                        FROM duckdb_constraints()
                        WHERE constraint_type IN (
                            'PRIMARY KEY',
                            'FOREIGN KEY'
                        )
                    """)
                ).mappings().all()

                for row in constraint_rows:
                    full_schema_name = (
                        f"{row['database_name']}.{row['schema_name']}"
                    )

                    table = table_lookup.get(
                        (full_schema_name, row["table_name"])
                    )

                    if table is None:
                        continue

                    constrained_columns = list(
                        row["constraint_column_names"] or []
                    )

                    if row["constraint_type"] == "PRIMARY KEY":
                        table["primary_key"] = constrained_columns

                        # Mark primary-key columns individually.
                        for column in table["columns"]:
                            if column["name"] in constrained_columns:
                                column["primary_key"] = True

                    elif row["constraint_type"] == "FOREIGN KEY":
                        table["foreign_keys"].append({
                            "constrained_columns": constrained_columns,
                            "referred_schema": None,
                            "referred_table": row["referenced_table"],
                            "referred_columns": list(
                                row["referenced_column_names"] or []
                            ),
                        })

            return {
                "dialect": self.dialect,
                "schemas": list(schemas.values()),
            }

        except Exception as exc:
            raise MetaDataError(
                f"DuckDB schema discovery failed: {exc}"
            ) from exc

    def execute(
        self,
        query: str,
        parameters: dict[str, Any] | None = None,
    ) -> QueryResult:
        """Execute a SQL statement and return a standardized result."""
        if self._engine is None:
            self.connect()

        try:
            with self._engine.begin() as connection:
                result = connection.execute(
                    text(query),
                    parameters or {},
                )

                columns = list(result.keys())

                rows = result.mappings().fetchmany(
                    self.max_rows + 1
                )

                truncated = len(rows) > self.max_rows

                if truncated:
                    rows = rows[:self.max_rows]

                return QueryResult(
                    columns=columns,
                    rows=[dict(row) for row in rows],
                    row_count=len(rows),
                    truncated=truncated,
                )

        except Exception as exc:
            raise QueryExecutionError(
                f"DuckDB query execution failed: {exc}"
            ) from exc

    def close(self) -> None:
        """Dispose of the SQLAlchemy engine."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
