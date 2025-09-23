"""
SQL Data Toolkit for database querying and analysis.
"""

import sqlite3
import pandas as pd
from typing import Any, Dict, List, Optional
import os

from ..config import ToolkitConfig
from ..utils import get_logger
from .base import AsyncBaseToolkit, register_tool

logger = get_logger(__name__)


class SQLDataToolkit(AsyncBaseToolkit):
    """SQL Data Toolkit for executing SQL queries on databases.

    Supports SQLite databases and provides tools for:
    - Executing SQL queries
    - Getting table schemas
    - Analyzing query results
    """

    def __init__(self, config: ToolkitConfig = None):
        super().__init__(config)
        self.db_path = self.config.config.get("db_path", ":memory:")
        self.connection = None

    async def __aenter__(self):
        await super().__aenter__()
        self.connection = sqlite3.connect(self.db_path)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            self.connection.close()
        await super().__aexit__(exc_type, exc_val, exc_tb)

    @register_tool
    async def execute_sql(self, query: str, params: Optional[List[Any]] = None) -> Dict[str, Any]:
        """Execute a SQL query and return results.

        Args:
            query: SQL query string
            params: Optional parameters for parameterized queries

        Returns:
            Dict containing query results and metadata
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")

        try:
            cursor = self.connection.cursor()

            # Execute the query
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            # Get column names
            columns = [desc[0] for desc in cursor.description] if cursor.description else []

            # Fetch results
            rows = cursor.fetchall()

            # Convert to DataFrame for easier handling
            df = pd.DataFrame(rows, columns=columns) if columns else pd.DataFrame()

            # Get execution info
            result = {
                "success": True,
                "query": query,
                "columns": columns,
                "row_count": len(rows),
                "data": df.to_dict('records') if not df.empty else [],
                "dataframe_shape": df.shape if not df.empty else (0, 0)
            }

            # For SELECT queries, also provide summary stats
            if query.strip().upper().startswith("SELECT") and not df.empty:
                result["summary"] = self._get_dataframe_summary(df)

            return result

        except Exception as e:
            logger.error(f"SQL execution error: {e}")
            return {
                "success": False,
                "query": query,
                "error": str(e)
            }

    @register_tool
    async def get_table_schema(self, table_name: str) -> Dict[str, Any]:
        """Get the schema information for a specific table.

        Args:
            table_name: Name of the table

        Returns:
            Dict containing table schema information
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")

        try:
            cursor = self.connection.cursor()

            # Get table info
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()

            # Get table structure
            schema_info = []
            for col in columns:
                schema_info.append({
                    "cid": col[0],
                    "name": col[1],
                    "type": col[2],
                    "notnull": bool(col[3]),
                    "default_value": col[4],
                    "primary_key": bool(col[5])
                })

            return {
                "success": True,
                "table_name": table_name,
                "columns": schema_info,
                "column_count": len(schema_info)
            }

        except Exception as e:
            logger.error(f"Schema retrieval error: {e}")
            return {
                "success": False,
                "table_name": table_name,
                "error": str(e)
            }

    @register_tool
    async def list_tables(self) -> Dict[str, Any]:
        """List all tables in the database.

        Returns:
            Dict containing list of tables
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")

        try:
            cursor = self.connection.cursor()

            # Get all tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]

            return {
                "success": True,
                "tables": tables,
                "table_count": len(tables)
            }

        except Exception as e:
            logger.error(f"Table listing error: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    @register_tool
    async def load_csv_to_table(self, csv_path: str, table_name: str, if_exists: str = "replace") -> Dict[str, Any]:
        """Load a CSV file into a database table.

        Args:
            csv_path: Path to the CSV file
            table_name: Name for the table
            if_exists: What to do if table exists ('replace', 'append', 'fail')

        Returns:
            Dict containing load operation results
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")

        try:
            # Read CSV
            df = pd.read_csv(csv_path)

            # Load to database
            df.to_sql(table_name, self.connection, if_exists=if_exists, index=False)

            return {
                "success": True,
                "csv_path": csv_path,
                "table_name": table_name,
                "rows_loaded": len(df),
                "columns": list(df.columns)
            }

        except Exception as e:
            logger.error(f"CSV loading error: {e}")
            return {
                "success": False,
                "csv_path": csv_path,
                "table_name": table_name,
                "error": str(e)
            }

    def _get_dataframe_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate summary statistics for a DataFrame."""
        summary = {
            "shape": df.shape,
            "dtypes": df.dtypes.astype(str).to_dict(),
            "null_counts": df.isnull().sum().to_dict()
        }

        # Numeric columns summary
        numeric_cols = df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            summary["numeric_summary"] = df[numeric_cols].describe().to_dict()

        # Categorical columns info
        categorical_cols = df.select_dtypes(include=['object', 'category']).columns
        if len(categorical_cols) > 0:
            cat_summary = {}
            for col in categorical_cols:
                value_counts = df[col].value_counts().head(10).to_dict()
                cat_summary[col] = {
                    "unique_count": df[col].nunique(),
                    "top_values": value_counts
                }
            summary["categorical_summary"] = cat_summary

        return summary

    async def get_tools_map(self) -> dict[str, callable]:
        """Return mapping of tool names to methods."""
        return {
            "execute_sql": self.execute_sql,
            "get_table_schema": self.get_table_schema,
            "list_tables": self.list_tables,
            "load_csv_to_table": self.load_csv_to_table,
        }