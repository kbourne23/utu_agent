#!/usr/bin/env python3
"""
Orchestra Agent Web UI with Recovery Support

This script launches the web interface with automatic recovery detection.
If a previous session was interrupted, it will show recovery options.
"""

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


async def get_recovery_context():
    """Get recovery context if available."""
    try:
        memory = MemoryToolkit()
        context = await memory.get_short_term_memory()
        if context and "No recovery context available" not in context:
            return context
    except Exception as e:
        logger.warning(f"Could not check recovery status: {e}")
    return None


async def create_recovery_enhanced_query(original_query: str):
    """Create an enhanced query with recovery context if available."""
    recovery_context = await get_recovery_context()
    
    if recovery_context:
        print("=" * 60)
        print("🔄 RECOVERY CONTEXT DETECTED")
        print("=" * 60)
        print("Previous session was interrupted. Recovery context available.")
        
        # Extract some key info from recovery context
        context_preview = recovery_context[:300] + "..." if len(recovery_context) > 300 else recovery_context
        print(f"📋 Context Preview:\n{context_preview}")
        print("=" * 60)
        
        # Create enhanced query with recovery instructions
        enhanced_query = f"""**🔄 RECOVERY MODE ACTIVATED**

{recovery_context}

**📝 NEW ANALYSIS REQUEST:**
{original_query}

**⚡ RECOVERY INSTRUCTIONS:**
Based on the recovery context above, please:
1. Check what tasks have been completed and what files have been generated
2. Skip any already completed analysis steps  
3. Continue with the new analysis request, leveraging existing results where appropriate
4. If the new request is similar to previous work, build upon those findings
"""
        
        print("🚀 Recovery mode enabled - Previous progress will be leveraged!")
        return enhanced_query, True
    else:
        print("🆕 Starting fresh session - No previous context found")
        return original_query, False


def main():
    """Main entry point for recovery-enabled web UI."""
    env_and_args = ExampleConfig()
    
    print("🔄 Orchestra Agent Web UI with Recovery Support")
    print("=" * 60)
    
    # Set up the agent with memory enabled
    config = ConfigLoader.load_agent_config("examples/data_analysis")
    config.planner_config["examples_path"] = pathlib.Path(__file__).parent / "planner_examples_data.json"
    config.reporter_config["template_path"] = pathlib.Path(__file__).parent / "web_reporter_sp.j2"
    
    # Enable memory system for Orchestra Agent
    runner = OrchestraAgent(config, enable_memory=True)
    planner = DAPlannerAgent(config)
    runner.set_planner(planner)

    # Base query for the interface
    base_query = "在供应链全流程数据中，哪些环节存在流程缓慢/异常的问题，请尝试分析原因。"
    
    # Check for recovery and enhance query if needed
    enhanced_query, has_recovery = asyncio.run(create_recovery_enhanced_query(base_query))
    
    # Create the web UI with the enhanced query
    ui = WebUIChatbot(runner, example_query=enhanced_query)

    recovery_status = "ENABLED (Previous context detected)" if has_recovery else "DISABLED (Fresh start)"
    print(f"\n🚀 Starting Web UI")
    print(f"💾 Memory system: ENABLED")
    print(f"🔄 Recovery status: {recovery_status}")
    print(f"🌐 Web interface will open shortly...")
    print("⚠️  Press Ctrl+C to interrupt (progress will be saved)\n")

    ui.launch(port=env_and_args.port, ip=env_and_args.ip, autoload=env_and_args.autoload)


if __name__ == "__main__":
    main()