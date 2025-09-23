import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import AsyncBaseToolkit, register_tool


class EnhancedMemoryToolkit(AsyncBaseToolkit):
    """
    Enhanced Memory system for Orchestra Agent with complete session management.
    
    Core Features:
    1. 输入的查询词汇 - User's original query preservation
    2. 唯一id - Persistent session ID across reconnections  
    3. 时间戳 - Complete timeline tracking
    4. planer的任务规划和当前进度 - Detailed planning progress tracking
    5. 每轮对话的内容+临时文件 - Complete conversation and file management
    """
    
    def __init__(self, memory_dir: str = "./memory"):
        super().__init__()
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(exist_ok=True)
        
        # Enhanced memory structure
        self.sessions_dir = self.memory_dir / "sessions"
        self.active_dir = self.memory_dir / "active"
        self.files_dir = self.memory_dir / "files"
        
        for dir_path in [self.sessions_dir, self.active_dir, self.files_dir]:
            dir_path.mkdir(exist_ok=True)
        
        # Core files
        self.active_session_file = self.active_dir / "current_session.json"
        self.session_index_file = self.memory_dir / "session_index.json"
        
        # Current session state
        self.current_session_id = None
        self.current_session_data = None
    
    def _generate_session_id(self) -> str:
        """Generate a unique session ID that persists across reconnections."""
        return f"session_{uuid.uuid4().hex[:16]}_{int(datetime.now().timestamp())}"
    
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a specific session."""
        return self.sessions_dir / f"{session_id}.json"
    
    def _load_json(self, file_path: Path, default: Any = None) -> Any:
        """Safely load JSON file with default fallback."""
        try:
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
        return default or {}
    
    def _save_json(self, file_path: Path, data: Any) -> bool:
        """Safely save JSON file."""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except (IOError, TypeError):
            return False

    @register_tool
    async def start_session(self, 
                          user_query: str, 
                          session_context: str = "",
                          recover_from: str = None) -> str:
        """
        Start a new session or recover an existing one.
        
        Args:
            user_query: User's original query/intent
            session_context: Additional context about the session
            recover_from: Session ID to recover from (optional)
        """
        timestamp = datetime.now().isoformat()
        
        if recover_from:
            # Recover existing session
            session_file = self._get_session_file(recover_from)
            if session_file.exists():
                self.current_session_id = recover_from
                self.current_session_data = self._load_json(session_file)
                
                # Add recovery entry
                self.current_session_data['recovery_history'].append({
                    'recovered_at': timestamp,
                    'new_query': user_query,
                    'recovery_context': session_context
                })
                
                # Update active session
                active_session = {
                    'session_id': self.current_session_id,
                    'last_active': timestamp,
                    'status': 'recovered'
                }
                self._save_json(self.active_session_file, active_session)
                self._save_json(session_file, self.current_session_data)
                
                return f"Session recovered: {self.current_session_id}"
        
        # Create new session
        self.current_session_id = self._generate_session_id()
        self.current_session_data = {
            'session_id': self.current_session_id,
            'created_at': timestamp,
            'last_updated': timestamp,
            'user_query': user_query,
            'session_context': session_context,
            'status': 'active',
            
            # Core tracking data
            'planning': {
                'original_plan': None,
                'current_step': 0,
                'total_steps': 0,
                'completed_tasks': [],
                'current_task': None,
                'task_progress': {}
            },
            
            'conversation_history': [],
            'file_assets': [],
            'timeline': [
                {
                    'timestamp': timestamp,
                    'event': 'session_started',
                    'details': {'query': user_query, 'context': session_context}
                }
            ],
            
            'recovery_history': [],
            'metadata': {
                'total_tokens_used': 0,
                'total_duration_minutes': 0,
                'interruption_count': 0
            }
        }
        
        # Save session
        session_file = self._get_session_file(self.current_session_id)
        self._save_json(session_file, self.current_session_data)
        
        # Update active session
        active_session = {
            'session_id': self.current_session_id,
            'last_active': timestamp,
            'status': 'active'
        }
        self._save_json(self.active_session_file, active_session)
        
        # Update session index
        session_index = self._load_json(self.session_index_file, {'sessions': []})
        session_index['sessions'].append({
            'session_id': self.current_session_id,
            'created_at': timestamp,
            'user_query': user_query[:100] + "..." if len(user_query) > 100 else user_query,
            'status': 'active'
        })
        self._save_json(self.session_index_file, session_index)
        
        return f"New session started: {self.current_session_id}"

    @register_tool
    async def update_planning_progress(self, 
                                     original_plan: List[Dict], 
                                     current_step: int, 
                                     current_task: str,
                                     task_details: str = "") -> str:
        """
        Update planning progress with detailed task tracking.
        
        Args:
            original_plan: Complete plan from planner agent
            current_step: Current step number (0-based)
            current_task: Current task description
            task_details: Additional task details
        """
        if not self.current_session_id:
            return "No active session found"
        
        timestamp = datetime.now().isoformat()
        
        # Update planning data
        self.current_session_data['planning'].update({
            'original_plan': original_plan,
            'current_step': current_step,
            'total_steps': len(original_plan),
            'current_task': current_task,
            'last_updated': timestamp
        })
        
        # Add to timeline
        self.current_session_data['timeline'].append({
            'timestamp': timestamp,
            'event': 'planning_updated',
            'details': {
                'step': current_step,
                'total': len(original_plan),
                'current_task': current_task,
                'task_details': task_details
            }
        })
        
        self.current_session_data['last_updated'] = timestamp
        
        # Save session
        session_file = self._get_session_file(self.current_session_id)
        return "Planning progress updated" if self._save_json(session_file, self.current_session_data) else "Failed to update planning"

    @register_tool
    async def record_conversation_turn(self, 
                                     turn_type: str,
                                     agent_name: str,
                                     input_content: str,
                                     output_content: str,
                                     tool_calls: List[Dict] = None,
                                     files_generated: List[str] = None) -> str:
        """
        Record a complete conversation turn with all details.
        
        Args:
            turn_type: Type of turn (user_input, agent_response, tool_call, etc.)
            agent_name: Name of the agent handling this turn
            input_content: Input to the agent
            output_content: Output from the agent  
            tool_calls: List of tool calls made
            files_generated: Files generated in this turn
        """
        if not self.current_session_id:
            return "No active session found"
        
        timestamp = datetime.now().isoformat()
        turn_id = f"turn_{len(self.current_session_data['conversation_history'])}"
        
        conversation_turn = {
            'turn_id': turn_id,
            'timestamp': timestamp,
            'turn_type': turn_type,
            'agent_name': agent_name,
            'input_content': input_content[:1000] + "..." if len(input_content) > 1000 else input_content,
            'output_content': output_content[:1000] + "..." if len(output_content) > 1000 else output_content,
            'tool_calls': tool_calls or [],
            'files_generated': files_generated or [],
            'duration_seconds': 0  # Can be updated later
        }
        
        self.current_session_data['conversation_history'].append(conversation_turn)
        
        # Update file assets if any
        if files_generated:
            for file_path in files_generated:
                await self.register_file_asset(file_path, f"Generated in {turn_id}", turn_id)
        
        # Add to timeline
        self.current_session_data['timeline'].append({
            'timestamp': timestamp,
            'event': 'conversation_turn',
            'details': {
                'turn_id': turn_id,
                'agent': agent_name,
                'type': turn_type,
                'files_count': len(files_generated) if files_generated else 0
            }
        })
        
        self.current_session_data['last_updated'] = timestamp
        
        # Save session
        session_file = self._get_session_file(self.current_session_id)
        return f"Conversation turn recorded: {turn_id}" if self._save_json(session_file, self.current_session_data) else "Failed to record conversation"

    @register_tool
    async def register_file_asset(self, 
                                file_path: str, 
                                description: str,
                                created_by: str,
                                file_type: str = None,
                                file_size: int = None) -> str:
        """
        Register a file asset with complete metadata.
        
        Args:
            file_path: Path to the file
            description: Description of the file content/purpose
            created_by: Which turn/task created this file
            file_type: Type of file (csv, png, json, etc.)
            file_size: File size in bytes
        """
        if not self.current_session_id:
            return "No active session found"
        
        timestamp = datetime.now().isoformat()
        
        # Get file info
        try:
            if os.path.exists(file_path):
                file_size = file_size or os.path.getsize(file_path)
                file_exists = True
            else:
                file_exists = False
        except:
            file_exists = False
            file_size = 0
        
        if not file_type:
            file_type = Path(file_path).suffix.lstrip('.')
        
        file_asset = {
            'file_id': f"file_{len(self.current_session_data['file_assets'])}",
            'file_path': file_path,
            'description': description,
            'created_by': created_by,
            'file_type': file_type,
            'file_size': file_size,
            'file_exists': file_exists,
            'created_at': timestamp,
            'session_id': self.current_session_id
        }
        
        self.current_session_data['file_assets'].append(file_asset)
        
        # Add to timeline
        self.current_session_data['timeline'].append({
            'timestamp': timestamp,
            'event': 'file_created',
            'details': {
                'file_path': file_path,
                'description': description,
                'created_by': created_by,
                'file_type': file_type
            }
        })
        
        self.current_session_data['last_updated'] = timestamp
        
        # Save session
        session_file = self._get_session_file(self.current_session_id)
        return f"File asset registered: {file_path}" if self._save_json(session_file, self.current_session_data) else "Failed to register file"

    @register_tool
    async def mark_task_completed(self, task_name: str, task_result: str = "") -> str:
        """Mark a task as completed and update progress."""
        if not self.current_session_id:
            return "No active session found"
        
        timestamp = datetime.now().isoformat()
        
        completed_task = {
            'task_name': task_name,
            'completed_at': timestamp,
            'result': task_result
        }
        
        self.current_session_data['planning']['completed_tasks'].append(completed_task)
        self.current_session_data['planning']['current_step'] += 1
        
        # Add to timeline
        self.current_session_data['timeline'].append({
            'timestamp': timestamp,
            'event': 'task_completed',
            'details': {
                'task_name': task_name,
                'result': task_result[:200] + "..." if len(task_result) > 200 else task_result
            }
        })
        
        self.current_session_data['last_updated'] = timestamp
        
        # Save session
        session_file = self._get_session_file(self.current_session_id)
        return f"Task completed: {task_name}" if self._save_json(session_file, self.current_session_data) else "Failed to mark task complete"

    @register_tool
    async def get_active_session(self) -> str:
        """Get the currently active session ID."""
        active_session = self._load_json(self.active_session_file)
        if active_session and active_session.get('session_id'):
            return active_session['session_id']
        return "No active session found"

    @register_tool
    async def get_comprehensive_recovery_context(self, session_id: str = None) -> str:
        """
        Get comprehensive recovery context with all 5 core elements.
        Returns formatted context suitable for LLM recovery.
        """
        target_session_id = session_id or self.current_session_id
        if not target_session_id:
            # Try to get from active session
            active_session = self._load_json(self.active_session_file)
            target_session_id = active_session.get('session_id') if active_session else None
        
        if not target_session_id:
            return "No session available for recovery"
        
        session_file = self._get_session_file(target_session_id)
        if not session_file.exists():
            return f"Session not found: {target_session_id}"
        
        session_data = self._load_json(session_file)
        
        return f"""
**🔄 COMPREHENSIVE RECOVERY CONTEXT**

**1. 查询词汇 (Original Query):**
{session_data.get('user_query', 'Unknown')}

**2. 唯一ID (Session ID):**
{session_data.get('session_id', 'Unknown')}

**3. 时间戳 (Timeline):**
- Created: {session_data.get('created_at', 'Unknown')}
- Last Updated: {session_data.get('last_updated', 'Unknown')}
- Duration: {session_data.get('metadata', {}).get('total_duration_minutes', 0)} minutes

**4. 任务规划和进度 (Planning Progress):**
- Current Step: {session_data.get('planning', {}).get('current_step', 0)} / {session_data.get('planning', {}).get('total_steps', 0)}
- Current Task: {session_data.get('planning', {}).get('current_task', 'None')}
- Completed Tasks: {len(session_data.get('planning', {}).get('completed_tasks', []))}
- Original Plan: {json.dumps(session_data.get('planning', {}).get('original_plan', []), ensure_ascii=False)[:500]}...

**5. 对话内容和文件 (Conversation & Files):**
- Conversation Turns: {len(session_data.get('conversation_history', []))}
- Generated Files: {len(session_data.get('file_assets', []))}

**Generated Files List:**
{chr(10).join([f"- {file['file_path']} ({file['description']})" for file in session_data.get('file_assets', [])])}

**Recent Conversation (Last 3 turns):**
{chr(10).join([f"Turn {turn['turn_id']}: {turn['agent_name']} - {turn['output_content'][:100]}..." for turn in session_data.get('conversation_history', [])[-3:]])}

**Recent Timeline (Last 5 events):**
{chr(10).join([f"{event['timestamp']}: {event['event']} - {event['details']}" for event in session_data.get('timeline', [])[-5:]])}

**Recovery Instructions:**
Based on this context, continue from step {session_data.get('planning', {}).get('current_step', 0)} of {session_data.get('planning', {}).get('total_steps', 0)}. 
Current task: {session_data.get('planning', {}).get('current_task', 'Unknown')}
Skip completed tasks and leverage existing files where appropriate.
"""

    @register_tool
    async def list_all_sessions(self, limit: int = 10) -> str:
        """List all sessions with basic info."""
        session_index = self._load_json(self.session_index_file, {'sessions': []})
        recent_sessions = session_index['sessions'][-limit:]
        
        return f"""
**SESSION HISTORY**

{chr(10).join([f"- {session['session_id']}: {session['user_query']} ({session['created_at']})" for session in recent_sessions])}

Total Sessions: {len(session_index['sessions'])}
"""

    @register_tool
    async def close_session(self, session_summary: str = "") -> str:
        """Close the current session with summary."""
        if not self.current_session_id:
            return "No active session to close"
        
        timestamp = datetime.now().isoformat()
        
        # Update session status
        self.current_session_data['status'] = 'completed'
        self.current_session_data['completed_at'] = timestamp
        self.current_session_data['session_summary'] = session_summary
        
        # Add to timeline
        self.current_session_data['timeline'].append({
            'timestamp': timestamp,
            'event': 'session_closed',
            'details': {'summary': session_summary}
        })
        
        # Save final session state
        session_file = self._get_session_file(self.current_session_id)
        self._save_json(session_file, self.current_session_data)
        
        # Clear active session
        if self.active_session_file.exists():
            self.active_session_file.unlink()
        
        session_id = self.current_session_id
        self.current_session_id = None
        self.current_session_data = None
        
        return f"Session closed: {session_id}"