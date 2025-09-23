#!/usr/bin/env python3
"""
Orchestra Agent Recovery Script

Use this script to recover from interrupted sessions.
When you press Ctrl+C during a long analysis, run this script to continue from where you left off.

Usage:
    python -m examples.data_analysis.recover_session

Or with custom query:
    python -m examples.data_analysis.recover_session --query "请问有多少项目编码？"
"""

import argparse
import asyncio
import pathlib
import sys
from datetime import datetime

from examples.data_analysis.planner import DAPlannerAgent
from utu.agents import OrchestraAgent
from utu.config import ConfigLoader
from utu.tools import MemoryToolkit
from utu.utils import get_logger

logger = get_logger(__name__)


async def check_recovery_context():
    """Check if there's any recovery context available."""
    try:
        memory = MemoryToolkit()
        context = await memory.get_short_term_memory()
        return context
    except Exception as e:
        logger.error(f"Failed to check recovery context: {e}")
        return None


async def recover_session(original_query: str = None):
    """Recover an interrupted Orchestra session."""
    print("🔄 Orchestra Agent Recovery System")
    print("=" * 50)
    
    # Check for recovery context
    print("📋 Checking for recovery context...")
    recovery_context = await check_recovery_context()
    
    if not recovery_context or "No recovery context available" in recovery_context:
        print("❌ No recovery context found.")
        print("   Either no session was interrupted, or memory system is disabled.")
        print("   Starting a fresh session instead...")
        recovery_context = None
    else:
        print("✅ Recovery context found!")
        print("\n📄 Recovery Context Preview:")
        print("-" * 40)
        # Show first 500 characters of recovery context
        preview = recovery_context[:500] + "..." if len(recovery_context) > 500 else recovery_context
        print(preview)
        print("-" * 40)
        
        # Ask user confirmation
        confirm = input("\n🤔 Do you want to continue from where you left off? (y/n): ").lower().strip()
        if confirm not in ['y', 'yes']:
            print("🆕 Starting fresh session...")
            recovery_context = None

    # Get original query
    if not original_query:
        if recovery_context:
            # Try to extract original query from recovery context
            lines = recovery_context.split('\n')
            for line in lines:
                if 'task' in line.lower() and ('项目' in line or 'query' in line):
                    print(f"📝 Detected query from context: {line}")
                    break
        
        original_query = input("\n📝 Enter your analysis query (or press Enter for default): ").strip()
        if not original_query:
            original_query = "请问有多少项目编码？"

    # Setup Orchestra Agent
    print(f"\n🚀 Starting Orchestra Agent...")
    print(f"📝 Query: {original_query}")
    print(f"🔄 Recovery mode: {'Enabled' if recovery_context else 'Disabled'}")
    
    config = ConfigLoader.load_agent_config("examples/data_analysis")
    config.planner_config["examples_path"] = pathlib.Path(__file__).parent / "planner_examples_data.json"
    config.reporter_config["template_path"] = pathlib.Path(__file__).parent / "web_reporter_sp.j2"
    
    runner = OrchestraAgent(config, enable_memory=True)
    planner = DAPlannerAgent(config)
    runner.set_planner(planner)
    
    await runner.build()
    
    # Start execution with or without recovery
    start_time = datetime.now()
    try:
        if recovery_context:
            result = await runner.run_with_recovery(original_query, recovery_context=recovery_context)
        else:
            result = await runner.run_with_recovery(original_query)
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds() / 60
        
        print("\n✅ Analysis completed successfully!")
        print(f"⏱️  Duration: {duration:.2f} minutes")
        
        # Save session summary
        await runner.save_session_summary(result, duration_minutes=duration)
        
        print("\n📊 Final Results:")
        print("=" * 50)
        print(result.final_output)
        
    except KeyboardInterrupt:
        print("\n⚠️  Session interrupted by user (Ctrl+C)")
        print("💾 Progress has been saved to memory.")
        print("🔄 Run this script again to recover from where you left off.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error during execution: {e}")
        logger.error(f"Orchestra execution failed: {e}")
        sys.exit(1)


async def launch_web_with_recovery():
    """Launch web interface with recovery support."""
    print("\n🌐 Launching Web Interface with Recovery Support...")
    
    try:
        # Import here to avoid circular dependency
        from utu.ui import ExampleConfig
        from utu.ui.webui_chatbot import WebUIChatbot
        
        # Check for recovery context
        recovery_context = await check_recovery_context()
        
        # Setup agent
        config = ConfigLoader.load_agent_config("examples/data_analysis")
        config.planner_config["examples_path"] = pathlib.Path(__file__).parent / "planner_examples_data.json"
        config.reporter_config["template_path"] = pathlib.Path(__file__).parent / "web_reporter_sp.j2"
        
        runner = OrchestraAgent(config, enable_memory=True)
        planner = DAPlannerAgent(config)
        runner.set_planner(planner)
        
        # Create query with recovery context if available
        base_query = "在供应链全流程数据中，哪些环节存在流程缓慢/异常的问题，请尝试分析原因。"
        
        if recovery_context and "No recovery context available" not in recovery_context:
            enhanced_query = f"""**🔄 RECOVERY MODE ACTIVATED**

{recovery_context}

**📝 NEW ANALYSIS REQUEST:**
{base_query}

**⚡ RECOVERY INSTRUCTIONS:**
Based on the recovery context above, check what has been completed and continue with the new analysis, leveraging existing results where appropriate.
"""
            print("✅ Recovery context will be included in the web interface")
        else:
            enhanced_query = base_query
            print("ℹ️  No recovery context found, starting fresh")
        
        # Launch web UI
        env_and_args = ExampleConfig()
        ui = WebUIChatbot(runner, example_query=enhanced_query)
        
        print(f"\n🚀 Web Interface Starting...")
        print(f"💾 Memory system: ENABLED")
        print(f"🌐 Opening web browser...")
        
        ui.launch(port=env_and_args.port, ip=env_and_args.ip, autoload=env_and_args.autoload)
        
    except Exception as e:
        print(f"\n❌ Failed to launch web interface: {e}")
        logger.error(f"Web launch failed: {e}")


def main():
    """Main entry point for recovery script."""
    parser = argparse.ArgumentParser(description="Orchestra Agent Recovery Script")
    parser.add_argument("--query", "-q", type=str, help="Analysis query to execute")
    parser.add_argument("--clear-memory", action="store_true", help="Clear memory before starting")
    parser.add_argument("--web", "-w", action="store_true", help="Launch web interface instead of command line")
    
    args = parser.parse_args()
    
    if args.clear_memory:
        print("🗑️  Clearing memory...")
        asyncio.run(clear_memory())
        print("✅ Memory cleared.")
        return
    
    if args.web:
        # Launch web interface with recovery
        asyncio.run(launch_web_with_recovery())
    else:
        # Run command line recovery
        asyncio.run(recover_session(args.query))


async def clear_memory():
    """Clear all memory data."""
    try:
        memory = MemoryToolkit()
        await memory.clear_short_term_memory()
    except Exception as e:
        logger.error(f"Failed to clear memory: {e}")


if __name__ == "__main__":
    main()