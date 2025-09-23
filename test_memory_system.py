#!/usr/bin/env python3
"""
Test script for the Memory System
"""

import asyncio
import json
from datetime import datetime

from utu.tools import MemoryToolkit


async def test_memory_system():
    """Test the memory system functionality."""
    print("🧪 Testing Memory System")
    print("=" * 50)
    
    # Initialize memory toolkit
    print("1. Initializing Memory Toolkit...")
    memory = MemoryToolkit()
    
    # Clear any existing memory
    print("2. Clearing existing memory...")
    await memory.clear_short_term_memory()
    
    # Test 1: Record task progress
    print("3. Testing task progress recording...")
    result1 = await memory.record_task_progress(
        task_name="Test Analysis Task", 
        status="started", 
        details="Starting test analysis"
    )
    print(f"   Result: {result1}")
    
    # Test 2: Record file output
    print("4. Testing file output recording...")
    result2 = await memory.record_file_output(
        file_path="./test_results/analysis.csv",
        file_type="csv",
        description="Test analysis results",
        task_context="Test Analysis Task"
    )
    print(f"   Result: {result2}")
    
    # Test 3: Save execution state
    print("5. Testing execution state save...")
    result3 = await memory.save_execution_state(
        current_step=3,
        total_steps=10,
        agent_name="TestAgent",
        context={"phase": "testing", "progress": "50%"}
    )
    print(f"   Result: {result3}")
    
    # Test 4: Get short-term memory
    print("6. Testing short-term memory retrieval...")
    recovery_context = await memory.get_short_term_memory()
    print("   Recovery Context Preview:")
    print("   " + "-" * 40)
    preview = recovery_context[:300] + "..." if len(recovery_context) > 300 else recovery_context
    print("   " + preview.replace('\n', '\n   '))
    print("   " + "-" * 40)
    
    # Test 5: Save session summary
    print("7. Testing session summary save...")
    result5 = await memory.save_session_summary(
        session_id="test_session_001",
        query="Test memory system functionality",
        summary="Successfully tested all memory functions",
        duration_minutes=2.5,
        tokens_used=1500,
        files_generated=["./test_results/analysis.csv"]
    )
    print(f"   Result: {result5}")
    
    # Test 6: Get recent sessions
    print("8. Testing recent sessions retrieval...")
    recent_sessions = await memory.get_recent_sessions(limit=3)
    print("   Recent Sessions Preview:")
    print("   " + "-" * 40)
    preview = recent_sessions[:200] + "..." if len(recent_sessions) > 200 else recent_sessions
    print("   " + preview.replace('\n', '\n   '))
    print("   " + "-" * 40)
    
    print("\n✅ All memory system tests completed!")
    print("💾 Memory files should be created in ./memory/ directory")
    
    # Check if memory files exist
    import os
    memory_dir = "./memory"
    if os.path.exists(memory_dir):
        print(f"\n📁 Memory directory contents:")
        for root, dirs, files in os.walk(memory_dir):
            level = root.replace(memory_dir, '').count(os.sep)
            indent = ' ' * 2 * level
            print(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 2 * (level + 1)
            for file in files:
                print(f"{subindent}{file}")


async def test_recovery_scenario():
    """Simulate a recovery scenario."""
    print("\n" + "=" * 50)
    print("🔄 Testing Recovery Scenario")
    print("=" * 50)
    
    memory = MemoryToolkit()
    
    # Simulate interrupted session
    print("1. Simulating interrupted session...")
    await memory.record_task_progress("Data Analysis", "started", "Starting data analysis")
    await memory.save_execution_state(2, 5, "DataAnalysisAgent", {"current_task": "Load data"})
    await memory.record_file_output("./results/data_summary.csv", "csv", "Data summary", "Data Analysis")
    await memory.record_task_progress("Visualization", "in_progress", "Creating charts")
    
    # Get recovery context
    print("2. Getting recovery context...")
    context = await memory.get_short_term_memory()
    
    print("3. Recovery context retrieved successfully!")
    print("   This context would be sent to LLM to continue from where it left off.")
    
    print("\n✅ Recovery scenario test completed!")


if __name__ == "__main__":
    asyncio.run(test_memory_system())
    asyncio.run(test_recovery_scenario())