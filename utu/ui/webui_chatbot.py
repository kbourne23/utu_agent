import asyncio
import json
import traceback
from importlib import resources

import agents as ag
import tornado.web
import tornado.websocket

from utu.agents.orchestra import OrchestraStreamEvent
from utu.agents.orchestra_agent import OrchestraAgent
from utu.agents.simple_agent import SimpleAgent
from utu.utils import EnvUtils

from .common import (
    Event,
    ExampleContent,
    TextDeltaContent,
    UserRequest,
    handle_new_agent,
    handle_orchestra_events,
    handle_raw_stream_events,
    handle_tool_call_output,
)


class WebSocketHandler(tornado.websocket.WebSocketHandler):
    def initialize(self, agent: SimpleAgent | OrchestraAgent, example_query: str = ""):
        self.agent: SimpleAgent | OrchestraAgent = agent
        self.example_query = example_query

    def check_origin(self, origin):
        # Allow all origins to connect
        return True

    def open(self):
        # print("WebSocket opened")
        # send example query
        self.write_message(
            Event(type="example", data=ExampleContent(type="example", query=self.example_query)).model_dump()
        )

    async def send_event(self, event: Event):
        # print in green color
        print(f"\033[92mSending event: {event.model_dump()}\033[0m")
        self.write_message(event.model_dump())

    async def on_message(self, message: str):
        try:
            data = json.loads(message)
            print(f"DEBUG: Raw message data: {data}")

            # Manual parsing for query type
            if data.get("type") == "query":
                try:
                    # Check both formats: new format with content, and old format with direct query
                    query_text = None

                    # Try new format first
                    content_data = data.get("content")
                    if content_data and isinstance(content_data, dict) and "query" in content_data:
                        query_text = content_data["query"].strip()
                    # Try old format
                    elif "query" in data:
                        query_text = data["query"].strip()

                    print(f"DEBUG: Extracted query text: '{query_text}'")

                    if query_text is None or query_text == "":
                        # Send a friendly message for empty queries
                        event_to_send = Event(type="raw", data=TextDeltaContent(
                            type="text",
                            delta="Please enter a question to get started with data analysis.",
                            inprogress=False
                        ))
                        await self.send_event(event_to_send)
                        event_to_send = Event(type="finish")
                        await self.send_event(event_to_send)
                        return

                    # Process the query
                    if isinstance(self.agent, OrchestraAgent):
                        stream = self.agent.run_streamed(query_text)
                    elif isinstance(self.agent, SimpleAgent):
                        self.agent.input_items.append({"role": "user", "content": query_text})
                        print(f"\033[91mInput items: {self.agent.input_items}\033[0m")
                        stream = self.agent.run_streamed(self.agent.input_items)
                    else:
                        raise ValueError(f"Unsupported agent type: {type(self.agent).__name__}")

                    async for event in stream.stream_events():
                        event_to_send = None
                        print(f"--------------------\n{event}")
                        if isinstance(event, ag.RawResponsesStreamEvent):
                            event_to_send = await handle_raw_stream_events(event)
                        elif isinstance(event, ag.RunItemStreamEvent):
                            event_to_send = await handle_tool_call_output(event)
                        elif isinstance(event, ag.AgentUpdatedStreamEvent):
                            event_to_send = await handle_new_agent(event)
                        elif isinstance(event, OrchestraStreamEvent):
                            event_to_send = await handle_orchestra_events(event)
                        else:
                            pass
                        if event_to_send:
                            await self.send_event(event_to_send)

                    event_to_send = Event(type="finish")
                    await self.send_event(event_to_send)
                    if isinstance(self.agent, SimpleAgent):
                        input_list = stream.to_input_list()
                        self.agent.input_items = input_list
                        print(f"\033[91mInput list: {input_list}\033[0m")
                        self.agent.current_agent = stream.last_agent
                except Exception as e:
                    print(f"Error processing query: {e}")
                    traceback.print_exc()
                    event_to_send = Event(type="raw", data=TextDeltaContent(
                        type="text",
                        delta=f"Error processing query: {str(e)}",
                        inprogress=False
                    ))
                    await self.send_event(event_to_send)
                    event_to_send = Event(type="finish")
                    await self.send_event(event_to_send)
                except Exception as e:
                    print(f"Error processing query: {e}")
                    traceback.print_exc()
                    event_to_send = Event(type="raw", data=TextDeltaContent(
                        type="text",
                        delta=f"Error processing query: {str(e)}",
                        inprogress=False
                    ))
                    await self.send_event(event_to_send)
                    event_to_send = Event(type="finish")
                    await self.send_event(event_to_send)
            else:
                # Handle other message types using the original UserRequest parsing
                try:
                    user_request = UserRequest(**data)
                    if user_request.type == "list_agents":
                        # Handle list_agents request
                        pass  # Add your logic here
                    elif user_request.type == "switch_agent":
                        # Handle switch_agent request
                        pass  # Add your logic here
                    elif user_request.type == "answer":
                        # Handle answer request
                        pass  # Add your logic here
                    elif user_request.type == "gen_agent":
                        # Handle gen_agent request
                        pass  # Add your logic here
                except Exception as e:
                    print(f"Error processing message type {data.get('type')}: {e}")
                    self.close(1002, f"Error processing message: {str(e)}")
        except json.JSONDecodeError:
            print(f"Invalid JSON received: {message}")
            self.close(1002, "Invalid JSON received")
        except Exception as e:
            print(f"Error processing message: {str(e)}")
            traceback.print_exc()
            self.close(1002, "Error processing message")

    def on_close(self):
        # print("WebSocket closed")
        pass


class WebUIChatbot:
    def __init__(self, agent: SimpleAgent | OrchestraAgent, example_query: str = ""):
        self.agent = agent
        self.example_query = example_query
        # Use local frontend dist directory directly - fuck the packaging system!
        import pathlib
        frontend_dir = pathlib.Path(__file__).parent / "frontend" / "dist"
        self.static_path = str(frontend_dir.absolute())
        print(f"DEBUG: Using static path: {self.static_path}")
        
        # Verify the directory exists and has files
        import os
        if os.path.exists(self.static_path):
            files = os.listdir(self.static_path)
            print(f"DEBUG: Files in static dir: {files}")
        else:
            print(f"DEBUG: Static path does not exist: {self.static_path}")

    def make_app(self, autoload: bool | None = None) -> tornado.web.Application:
        if autoload is None:
            autoload = EnvUtils.get_env("UTU_WEBUI_AUTOLOAD", "false") == "true"
        
        # Custom StaticFileHandler to set correct MIME types
        class CustomStaticFileHandler(tornado.web.StaticFileHandler):
            def get_content_type(self):
                content_type = super().get_content_type()
                # Fix MIME types for JavaScript modules
                if self.path.endswith('.js'):
                    return 'application/javascript'
                elif self.path.endswith('.mjs'):
                    return 'application/javascript'
                elif self.path.endswith('.css'):
                    return 'text/css'
                return content_type
        
        return tornado.web.Application(
            [
                (r"/ws", WebSocketHandler, {"agent": self.agent, "example_query": self.example_query}),
                (
                    r"/",
                    tornado.web.RedirectHandler,
                    {"url": "/index.html"},
                ),
                (
                    r"/(.*)",
                    CustomStaticFileHandler,
                    {"path": self.static_path, "default_filename": "index.html"},
                ),
            ],
            debug=autoload,
        )

    async def __launch(self, port: int = 8848, ip: str = "127.0.0.1", autoload: bool | None = None):
        await self.agent.build()
        app = self.make_app()
        app.listen(port, address=ip)
        print(f"Server started at http://{ip}:{port}/")
        await asyncio.Event().wait()

    async def launch_async(self, port: int = 8848, ip: str = "127.0.0.1", autoload: bool | None = None):
        await self.__launch(port=port, ip=ip, autoload=autoload)

    def launch(self, port: int = 8848, ip: str = "127.0.0.1", autoload: bool | None = None):
        asyncio.run(self.__launch(port=port, ip=ip, autoload=autoload))


if __name__ == "__main__":
    webui = WebUIChatbot()
    webui.launch()
