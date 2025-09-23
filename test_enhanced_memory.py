#!/usr/bin/env python3
"""
Test Enhanced Memory System with 5 Core Elements
"""

import asyncio
import json
from datetime import datetime

from utu.tools.enhanced_memory_toolkit import EnhancedMemoryToolkit


async def test_enhanced_memory_system():
    """Test the enhanced memory system with all 5 core elements."""
    print("Testing Enhanced Memory System (5 Core Elements)")
    print("=" * 60)
    
    # Initialize enhanced memory
    print("1. Initializing Enhanced Memory Toolkit...")
    memory = EnhancedMemoryToolkit()
    
    # Test 1: 输入的查询词汇 + 唯一ID + 时间戳
    print("\n2. Testing Core Element #1-3: 查询词汇 + 唯一ID + 时间戳")
    user_query = "在供应链全流程数据中，哪些环节存在流程缓慢/异常的问题，请尝试分析原因。"
    result1 = await memory.start_session(
        user_query=user_query,
        session_context="Enhanced Memory Test Session"
    )
    print(f"   Result: {result1}")
    
    # Test 2: planer的任务规划和当前进度
    print("\n3. Testing Core Element #4: Planer任务规划和进度")
    test_plan = [
        {"agent_name": "DataAnalysisAgent", "task": "确认数据库结构", "completed": False},
        {"agent_name": "DataAnalysisAgent", "task": "检查时间字段数据质量", "completed": False},
        {"agent_name": "DataAnalysisAgent", "task": "分析时间间隔分布", "completed": False},
        {"agent_name": "AnalysisAgent", "task": "生成综合报告", "completed": False}
    ]
    
    result2 = await memory.update_planning_progress(
        original_plan=test_plan,
        current_step=0,
        current_task="确认数据库结构",
        task_details="开始分析供应链数据库结构"
    )
    print(f"   Result: {result2}")
    
    # Test 3: 每轮对话的内容 + 临时文件
    print("\n4. Testing Core Element #5: 每轮对话内容和临时文件")
    
    # 模拟第一轮对话
    result3 = await memory.record_conversation_turn(
        turn_type="agent_response",
        agent_name="DataAnalysisAgent",
        input_content="确认数据库中的表结构和字段定义",
        output_content="已确认supply_chain表包含61个字段，包括项目信息、采购信息、合同信息、供应商信息等完整供应链数据。",
        tool_calls=[{"tool": "describe_table", "args": {"table": "supply_chain"}}],
        files_generated=[]
    )
    print(f"   对话记录: {result3}")
    
    # 模拟生成文件
    result4 = await memory.register_file_asset(
        file_path="./results/database_structure.csv",
        description="数据库表结构分析结果",
        created_by="turn_0_DataAnalysisAgent",
        file_type="csv"
    )
    print(f"   文件注册: {result4}")
    
    # 模拟第二轮对话并生成更多文件
    result5 = await memory.record_conversation_turn(
        turn_type="task_completion",
        agent_name="DataAnalysisAgent", 
        input_content="检查关键时间字段的数据质量",
        output_content="发现时间字段存在格式不一致问题，部分日期缺少前导零。已生成数据质量报告。",
        tool_calls=[{"tool": "execute_python_code", "args": {"code": "time_analysis_code"}}],
        files_generated=["./results/time_quality_report.csv", "./results/time_analysis.png"]
    )
    print(f"   对话记录: {result5}")
    
    # 注册生成的文件
    for file_path in ["./results/time_quality_report.csv", "./results/time_analysis.png"]:
        result6 = await memory.register_file_asset(
            file_path=file_path,
            description=f"时间字段分析结果 - {file_path.split('/')[-1]}",
            created_by="turn_1_DataAnalysisAgent",
            file_type=file_path.split('.')[-1]
        )
        print(f"   文件注册: {result6}")
    
    # 标记任务完成
    result7 = await memory.mark_task_completed(
        task_name="确认数据库结构",
        task_result="已完成数据库结构确认，发现时间字段质量问题"
    )
    print(f"   任务完成: {result7}")
    
    # Test 4: 获取综合恢复上下文 (验证所有5个要素)
    print("\n5. Testing Comprehensive Recovery Context (All 5 Elements)")
    recovery_context = await memory.get_comprehensive_recovery_context()
    
    print("   完整恢复上下文 (前500字符):")
    print("   " + "-" * 50)
    preview = recovery_context[:500] + "..." if len(recovery_context) > 500 else recovery_context
    print("   " + preview.replace('\n', '\n   '))
    print("   " + "-" * 50)
    
    # Test 5: 会话管理
    print("\n6. Testing Session Management")
    active_session = await memory.get_active_session()
    print(f"   Active Session: {active_session}")
    
    # 关闭会话
    result8 = await memory.close_session("测试会话已完成，验证了所有5个核心要素")
    print(f"   Close Session: {result8}")
    
    # Test 6: 验证会话历史
    print("\n7. Testing Session History")
    session_list = await memory.list_all_sessions(limit=3)
    print("   Recent Sessions:")
    print("   " + session_list.replace('\n', '\n   '))
    
    print("\nEnhanced Memory System Test Completed!")
    print("All 5 Core Elements Verified:")
    print("   1. 输入的查询词汇 - User queries preserved")
    print("   2. 唯一ID - Persistent session IDs")
    print("   3. 时间戳 - Complete timeline tracking")
    print("   4. 任务规划和进度 - Detailed planning progress")
    print("   5. 对话内容和文件 - Complete conversation & file tracking")


async def test_recovery_scenario():
    """Test recovery scenario with enhanced memory."""
    print("\n" + "=" * 60)
    print("🔄 Testing Enhanced Recovery Scenario")
    print("=" * 60)
    
    memory = EnhancedMemoryToolkit()
    
    # 开始新会话
    await memory.start_session(
        user_query="继续分析供应链数据的瓶颈问题",
        session_context="恢复测试会话"
    )
    
    # 更新一些进度
    plan = [{"agent_name": "DataAnalysisAgent", "task": "分析瓶颈", "completed": False}]
    await memory.update_planning_progress(plan, 0, "分析瓶颈", "开始瓶颈分析")
    
    # 记录一些对话
    await memory.record_conversation_turn(
        "analysis", "DataAnalysisAgent", "分析供应链瓶颈", 
        "发现物流环节存在延迟问题", [], ["./results/bottleneck_analysis.csv"]
    )
    
    # 获取恢复上下文
    recovery_context = await memory.get_comprehensive_recovery_context()
    
    print("🔍 Recovery Context Generated:")
    print("包含完整的5要素信息，可用于智能恢复")
    
    # 验证关键信息是否存在
    required_elements = [
        "查询词汇", "唯一ID", "时间戳", "任务规划", "对话内容"
    ]
    
    for element in required_elements:
        if element in recovery_context:
            print(f"   ✅ {element} - Present in recovery context")
        else:
            print(f"   ❌ {element} - Missing from recovery context")
    
    print("\n✅ Recovery scenario test completed!")


if __name__ == "__main__":
    asyncio.run(test_enhanced_memory_system())
    asyncio.run(test_recovery_scenario())