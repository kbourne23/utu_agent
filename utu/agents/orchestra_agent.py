import asyncio
import json

from agents import AgentUpdatedStreamEvent, trace
from agents._run_impl import QueueCompleteSentinel
from agents.tracing import function_span

from ..config import AgentConfig, ConfigLoader
from ..utils import AgentsUtils, get_logger
from .base_agent import BaseAgent
from .orchestra import (
    AnalysisResult,
    BaseWorkerAgent,
    CreatePlanResult,
    OrchestraStreamEvent,
    OrchestraTaskRecorder,
    PlannerAgent,
    ReporterAgent,
    SimpleWorkerAgent,
    Subtask,
    WorkerResult,
)

logger = get_logger(__name__)


class OrchestraAgent(BaseAgent):
    def __init__(self, config: AgentConfig | str, enable_memory: bool = True):
        """Initialize the orchestra agent"""
        if isinstance(config, str):
            config = ConfigLoader.load_agent_config(config)
        self.config = config
        
        # Enhanced memory system (non-intrusive)
        self.memory = None
        self.enable_memory = enable_memory
        if enable_memory:
            try:
                # Import enhanced memory system
                from ..tools.enhanced_memory_toolkit import EnhancedMemoryToolkit
                self.memory = EnhancedMemoryToolkit()
                logger.info("Enhanced Memory system enabled for Orchestra Agent")
            except Exception as e:
                logger.warning(f"Failed to initialize enhanced memory system: {e}")
                # Fallback to basic memory
                try:
                    from ..tools.memory_toolkit import MemoryToolkit
                    self.memory = MemoryToolkit()
                    logger.info("Fallback to basic Memory system")
                except Exception as e2:
                    logger.warning(f"All memory systems failed: {e}, {e2}")
                    self.memory = None
        
        # init subagents
        self.planner_agent = PlannerAgent(config)
        self.worker_agents = self._setup_workers()
        self.reporter_agent = ReporterAgent(config)

    def set_planner(self, planner: PlannerAgent):
        self.planner_agent = planner

    def _setup_workers(self) -> dict[str, BaseWorkerAgent]:
        workers = {}
        for name, config in self.config.workers.items():
            assert config.type == "simple", f"Only support SimpleAgent as worker in orchestra agent, get {config}"
            workers[name] = SimpleWorkerAgent(config=config)
        return workers

    async def build(self):
        await self.planner_agent.build()
        for worker_agent in self.worker_agents.values():
            await worker_agent.build()
        await self.reporter_agent.build()

    async def run(self, input: str, trace_id: str = None) -> OrchestraTaskRecorder:
        """Run the orchestra agent with enhanced memory tracking

        1. start session (记录查询和唯一ID)
        2. plan (记录任务规划)
        3. sequentially execute subtasks (记录每轮对话和文件)
        4. report
        5. close session
        """
        # Setup with enhanced memory
        trace_id = trace_id or AgentsUtils.gen_trace_id()
        logger.info(f"> trace_id: {trace_id}")

        # 1. 启动会话记录 (查询词汇 + 唯一ID + 时间戳)
        await self._safe_enhanced_memory_call("start_session",
            user_query=input,
            session_context=f"Orchestra Agent execution with trace_id: {trace_id}")

        task_recorder = OrchestraTaskRecorder(task=input, trace_id=trace_id)
        
        try:
            with trace(workflow_name="orchestra_agent", trace_id=trace_id):
                # 2. 规划阶段 - 记录完整的任务规划
                plan_result = await self.plan(task_recorder)
                
                # 记录规划进度 (planer的任务规划和当前进度)
                plan_data = [
                    {
                        "agent_name": task.agent_name,
                        "task": task.task,
                        "completed": task.completed
                    }
                    for task in task_recorder.plan.todo
                ]
                await self._safe_enhanced_memory_call("update_planning_progress",
                    original_plan=plan_data,
                    current_step=0,
                    current_task=task_recorder.plan.todo[0].task if task_recorder.plan.todo else "No tasks",
                    task_details=f"Planning completed with {len(task_recorder.plan.todo)} tasks")
                
                # 3. 执行阶段 - 记录每轮对话内容和文件
                for i, task in enumerate(task_recorder.plan.todo):
                    # 更新当前任务进度
                    await self._safe_enhanced_memory_call("update_planning_progress",
                        original_plan=plan_data,
                        current_step=i,
                        current_task=task.task,
                        task_details=f"Executing step {i+1}/{len(task_recorder.plan.todo)}")
                    
                    # 记录开始执行
                    await self._safe_enhanced_memory_call("record_conversation_turn",
                        turn_type="task_start",
                        agent_name=task.agent_name,
                        input_content=task.task,
                        output_content="Task started",
                        tool_calls=[],
                        files_generated=[])
                    
                    # 执行任务
                    work_result = await self.work(task_recorder, task)
                    
                    # 检测生成的文件
                    files_generated = self._extract_files_from_output(work_result.output)
                    
                    # 记录任务完成 (每轮对话的内容 + 临时文件)
                    await self._safe_enhanced_memory_call("record_conversation_turn",
                        turn_type="task_completion",
                        agent_name=task.agent_name,
                        input_content=task.task,
                        output_content=work_result.output,
                        tool_calls=[],
                        files_generated=files_generated)
                    
                    # 注册文件资产
                    for file_path in files_generated:
                        await self._safe_enhanced_memory_call("register_file_asset",
                            file_path=file_path,
                            description=f"Generated by {task.agent_name} for task: {task.task[:50]}...",
                            created_by=f"step_{i}_{task.agent_name}")
                    
                    # 标记任务完成
                    await self._safe_enhanced_memory_call("mark_task_completed",
                        task_name=task.task,
                        task_result=work_result.output[:200] + "..." if len(work_result.output) > 200 else work_result.output)
                
                # 4. 报告阶段
                result = await self.report(task_recorder)
                task_recorder.set_final_output(result.output)
                
                # 记录最终报告
                final_files = self._extract_files_from_output(result.output)
                await self._safe_enhanced_memory_call("record_conversation_turn",
                    turn_type="final_report",
                    agent_name="ReporterAgent",
                    input_content="Generate final report",
                    output_content=result.output,
                    tool_calls=[],
                    files_generated=final_files)
                
                # 5. 关闭会话
                await self._safe_enhanced_memory_call("close_session",
                    session_summary=f"Completed analysis: {input[:100]}... Generated {len(final_files)} final files.")
                    
        except Exception as e:
            # 记录错误并保持会话开放以便恢复
            await self._safe_enhanced_memory_call("record_conversation_turn",
                turn_type="error",
                agent_name="OrchestraAgent",
                input_content=input,
                output_content=f"Error occurred: {str(e)}",
                tool_calls=[],
                files_generated=[])
            logger.error(f"Orchestra execution failed: {e}")
            raise
                
        return task_recorder

    def run_streamed(self, input: str, trace_id: str = None) -> OrchestraTaskRecorder:
        trace_id = trace_id or AgentsUtils.gen_trace_id()
        logger.info(f"> trace_id: {trace_id}")

        with trace(workflow_name="orchestra_agent", trace_id=trace_id):
            task_recorder = OrchestraTaskRecorder(task=input, trace_id=trace_id)
            # Kick off the actual agent loop in the background and return the streamed result object.
            task_recorder._run_impl_task = asyncio.create_task(self._start_streaming(task_recorder))
        return task_recorder

    async def _start_streaming(self, task_recorder: OrchestraTaskRecorder):
        task_recorder._event_queue.put_nowait(AgentUpdatedStreamEvent(new_agent=self.planner_agent))
        plan = await self.plan(task_recorder)
        task_recorder._event_queue.put_nowait(OrchestraStreamEvent(name="plan", item=plan))
        for task in task_recorder.plan.todo:
            # print(f"> processing {task}")
            # DONOT send this event because Runner will send it
            # task_recorder._event_queue.put_nowait(
            #     AgentUpdatedStreamEvent(new_agent=self.worker_agents[task.agent_name])
            # )
            worker_agent = self.worker_agents[task.agent_name]
            result_streaming = worker_agent.work_streamed(task_recorder, task)
            async for event in result_streaming.stream.stream_events():
                task_recorder._event_queue.put_nowait(event)
            result_streaming.output = result_streaming.stream.final_output
            result_streaming.trajectory = AgentsUtils.get_trajectory_from_agent_result(result_streaming.stream)
            task_recorder.add_worker_result(result_streaming)
            # print(f"< processed {task}")
        task_recorder._event_queue.put_nowait(AgentUpdatedStreamEvent(new_agent=self.reporter_agent))
        result = await self.report(task_recorder)
        task_recorder.set_final_output(result.output)
        task_recorder._event_queue.put_nowait(OrchestraStreamEvent(name="report", item=result))
        task_recorder._event_queue.put_nowait(QueueCompleteSentinel())
        task_recorder._is_complete = True

    async def plan(self, task_recorder: OrchestraTaskRecorder) -> CreatePlanResult:
        """Step1: Plan"""
        with function_span("planner") as span_planner:
            plan = await self.planner_agent.create_plan(task_recorder)
            assert all(t.agent_name in self.worker_agents for t in plan.todo), (
                f"agent_name in plan.todo must be in worker_agents, get {plan.todo}"
            )
            task_recorder.set_plan(plan)
            span_planner.span_data.input = json.dumps({"input": task_recorder.task}, ensure_ascii=False)
            span_planner.span_data.output = plan.to_dict()
        return plan

    async def work(self, task_recorder: OrchestraTaskRecorder, task: Subtask) -> WorkerResult:
        """Step2: Work"""
        worker_agent = self.worker_agents[task.agent_name]
        result = await worker_agent.work(task_recorder, task)
        task_recorder.add_worker_result(result)
        return result

    async def report(self, task_recorder: OrchestraTaskRecorder) -> AnalysisResult:
        """Step3: Report"""
        with function_span("reporter") as span_fn:
            analysis_result = await self.reporter_agent.report(task_recorder)
            task_recorder.add_reporter_result(analysis_result)
            span_fn.span_data.input = json.dumps(
                {
                    "input": task_recorder.task,
                    "task_records": [{"task": r.task, "output": r.output} for r in task_recorder.task_records],
                },
                ensure_ascii=False,
            )
            span_fn.span_data.output = analysis_result.to_dict()
        return analysis_result

    async def _safe_memory_record(self, method_name: str, **kwargs) -> None:
        """Safely record to memory without affecting main workflow."""
        if self.memory:
            try:
                method = getattr(self.memory, method_name)
                await method(**kwargs)
            except Exception as e:
                # Memory errors should never crash the main workflow
                logger.warning(f"Memory recording failed ({method_name}): {e}")
    async def _safe_enhanced_memory_call(self, method_name: str, **kwargs) -> None:
        """Safely call enhanced memory methods without affecting main workflow."""
        if self.memory and hasattr(self.memory, method_name):
            try:
                method = getattr(self.memory, method_name)
                result = await method(**kwargs)
                logger.debug(f"Enhanced memory call successful ({method_name}): {result}")
            except Exception as e:
                # Memory errors should never crash the main workflow
                logger.warning(f"Enhanced memory call failed ({method_name}): {e}")

    def _extract_files_from_output(self, output: str) -> list[str]:
        """Extract file paths from agent output."""
        import re
        
        # Common patterns for file paths in output
        patterns = [
            r'(?:results?/[^\s,\)]+\.(?:csv|png|json|xlsx|txt))',  # results/file.ext
            r'(?:\./[^\s,\)]+\.(?:csv|png|json|xlsx|txt))',       # ./path/file.ext
            r'(?:generated file:\s*([^\s,\)]+\.(?:csv|png|json|xlsx|txt)))',  # "generated file: path"
            r'(?:saved\s+(?:to|as|in):\s*([^\s,\)]+\.(?:csv|png|json|xlsx|txt)))',  # "saved to: path"
        ]
        
        files = []
        for pattern in patterns:
            matches = re.findall(pattern, output, re.IGNORECASE)
            if matches:
                # Handle both string matches and tuple matches from groups
                for match in matches:
                    if isinstance(match, tuple):
                        files.extend(filter(None, match))
                    else:
                        files.append(match)
        
        # Remove duplicates and return
        return list(set(files))


    async def get_recovery_context(self) -> str:
        """Get comprehensive recovery context from enhanced memory system."""
        if self.memory and hasattr(self.memory, 'get_comprehensive_recovery_context'):
            try:
                return await self.memory.get_comprehensive_recovery_context()
            except Exception as e:
                logger.warning(f"Failed to retrieve enhanced recovery context: {e}")
                # Fallback to basic memory
                try:
                    return await self.memory.get_short_term_memory()
                except Exception as e2:
                    logger.warning(f"Failed to retrieve basic recovery context: {e2}")
        
        return "No recovery context available (memory disabled or failed)"

    async def run_with_recovery(self, input: str, trace_id: str = None,
                              recovery_context: str = None) -> OrchestraTaskRecorder:
        """
        Run orchestra agent with optional recovery context.
        If recovery_context is provided, it will be prepended to the input.
        """
        if recovery_context:
            # Prepend recovery context to the input
            enhanced_input = f"""
**RECOVERY MODE ACTIVATED**

{recovery_context}

**ORIGINAL QUERY:**
{input}

**INSTRUCTIONS:**
Based on the recovery context above, continue from where you left off.
Check what files have been generated and what tasks have been completed.
Skip already completed tasks and continue with the remaining work.
"""
            logger.info("Running in recovery mode with context from memory")
            return await self.run(enhanced_input, trace_id)
        else:
            # Clear short-term memory for new session
            await self._safe_memory_record("clear_short_term_memory")
            return await self.run(input, trace_id)

    async def save_session_summary(self, task_recorder: OrchestraTaskRecorder,
                                 duration_minutes: float = 0,
                                 tokens_used: int = 0) -> None:
        """Save session summary to long-term memory."""
        if self.memory and task_recorder:
            try:
                # Collect generated files from task records
                files_generated = []
                for record in task_recorder.task_records:
                    if hasattr(record, 'output') and 'results/' in str(record.output):
                        # Extract file paths from output
                        import re
                        file_matches = re.findall(r'results/[^\s,]+\.(csv|png|json|xlsx)', str(record.output))
                        files_generated.extend(file_matches)
                
                summary = f"Completed {len(task_recorder.task_records)} tasks. Final output: {task_recorder.final_output[:200]}..."
                
                await self.memory.save_session_summary(
                    session_id=task_recorder.trace_id,
                    query=task_recorder.task,
                    summary=summary,
                    duration_minutes=duration_minutes,
                    tokens_used=tokens_used,
                    files_generated=files_generated
                )
            except Exception as e:
                logger.warning(f"Failed to save session summary: {e}")
