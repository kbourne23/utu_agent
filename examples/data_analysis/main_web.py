import asyncio
import pathlib

from examples.data_analysis.planner import DAPlannerAgent
from utu.agents import OrchestraAgent
from utu.config import ConfigLoader
from utu.tools import MemoryToolkit
from utu.ui import ExampleConfig
from utu.ui.webui_chatbot import WebUIChatbot
from utu.utils import get_logger

logger = get_logger(__name__)


async def check_recovery_status():
    """Check if there's any recovery context and provide user info."""
    try:
        memory = MemoryToolkit()
        context = await memory.get_short_term_memory()
        if context and "No recovery context available" not in context:
            print("=" * 60)
            print("🔄 RECOVERY CONTEXT DETECTED")
            print("=" * 60)
            print("It looks like a previous session was interrupted.")
            print("You have two options:")
            print("1. Continue in this web UI (recovery context will be ignored)")
            print("2. Use the recovery script: python -m examples.data_analysis.recover_session")
            print("=" * 60)
            return True
    except Exception as e:
        logger.warning(f"Could not check recovery status: {e}")
    return False


def main():
    env_and_args = ExampleConfig()
    
    # Check for recovery context
    recovery_available = asyncio.run(check_recovery_status())
    
    # Set up the agent with memory enabled
    config = ConfigLoader.load_agent_config("examples/data_analysis")
    config.planner_config["examples_path"] = pathlib.Path(__file__).parent / "planner_examples_data.json"
    config.reporter_config["template_path"] = pathlib.Path(__file__).parent / "web_reporter_sp.j2"
    
    # Enable memory system for Orchestra Agent
    runner = OrchestraAgent(config, enable_memory=True)
    planner = DAPlannerAgent(config)
    runner.set_planner(planner)

    # Run the agent with a sample question
    # Data will be loaded from SQLite database with supply chain data
    question = "请问有多少项目编码？"
    
    ui = WebUIChatbot(runner, example_query=question)

    print("\n🚀 Starting Data Analysis Web UI with Memory Support")
    print("💾 Memory system: ENABLED")
    print("🔄 Recovery available via: python -m examples.data_analysis.recover_session")
    print("⚠️  Press Ctrl+C to interrupt (progress will be saved)\n")

    ui.launch(port=env_and_args.port, ip=env_and_args.ip, autoload=env_and_args.autoload)


if __name__ == "__main__":
    main()
