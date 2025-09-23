import pathlib
import re

from utu.agents.orchestra.common import CreatePlanResult, OrchestraTaskRecorder
from utu.agents.orchestra.planner import PlannerAgent
from utu.config import AgentConfig
from utu.tools import TabularDataToolkit
from utu.utils import get_jinja_env


class DAPlannerAgent(PlannerAgent):
    def __init__(self, config: AgentConfig):
        super().__init__(config)
        self.jinja_env = get_jinja_env(
            pathlib.Path(__file__).parent.parent.parent / "utu" / "agents" / "orchestra" / "prompts"
        )

    async def create_plan(self, task_recorder: OrchestraTaskRecorder) -> CreatePlanResult:
        background_info = await self._get_background_info(task_recorder)
        sp = self.jinja_env.get_template("planner_sp.j2").render(
            planning_examples=self._format_planner_examples(self.planner_examples)
        )
        up = self.jinja_env.get_template("planner_up.j2").render(
            available_agents=self._format_available_agents(self.available_agents),
            question=task_recorder.task,
            background_info=background_info,
        )
        messages = [{"role": "system", "content": sp}, {"role": "user", "content": up}]
        response = await self.llm.query_one(messages=messages, **self.config.planner_model.model_params.model_dump())
        return self.output_parser.parse(response)

    async def _get_background_info(self, task_recorder: OrchestraTaskRecorder) -> str:
        """Get SQL capabilities and data loading information for the task recorder."""
        info_str = ""

        # Check for available CSV files in the data directory
        data_dir = pathlib.Path(__file__).parent / "data"
        if data_dir.exists():
            csv_files = list(data_dir.glob("*.csv"))
            if csv_files:
                info_str += f"Available data directory: `{data_dir}`\n"
                info_str += "Found CSV files:\n"
                for csv_file in csv_files:
                    info_str += f"- `{csv_file.name}`\n"

                # Try to get column info from the first CSV file as an example
                try:
                    data_analysis_tool = TabularDataToolkit()
                    first_csv = csv_files[0]
                    columns_info = await data_analysis_tool.get_column_info(str(first_csv))
                    if columns_info:
                        info_str += f"\nExample data structure (from {first_csv.name}):\n{columns_info}\n"
                except Exception:
                    pass  # Skip if can't read

        # Add SQL capabilities information
        sql_info = """
**SQLite Database Capabilities Available (via MCP):**
- `read_query`: Execute SQL SELECT queries and get results
- `list_tables`: List all available tables in the database
- `describe_table`: Get detailed table structure and schema information

**Data Analysis Tools Available:**
- SQLite queries for efficient data retrieval and aggregation
- Python code execution for complex analysis and transformations
- Both tools can work together: query data with SQL, analyze with Python

**Database Status:**
- The database is pre-loaded with cat breeds data in the `cat_breeds` table
- No additional data loading is required
- You can immediately start querying the existing data

**Recommended Approach:**
1. Use `list_tables` to confirm available tables
2. Use `describe_table` to understand table structure
3. Use `read_query` for data filtering, aggregation, and analysis
4. Use Python analysis for statistical modeling, visualizations, and complex transformations
"""
        info_str += sql_info

        info_str += (
            "\n**Note**: These background information is invisible to other agents, "
            "but can help you to make better plan. So your plan should be based on the assumption "
            "that the agents is initially unaware of this information."
        )
        return info_str

    def _extract_file_path(self, task: str) -> str:
        """Extract file path from the task description."""
        match = re.search(r"`([^`]+)`", task)
        if match:
            return match.group(1).strip()
        return ""
