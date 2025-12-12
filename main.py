"""
Claude API streaming proxy with MCP integration
Returns AI SDK UIMessageStream format (newline-delimited JSON)
"""
import os
import json
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Claude MCP Streaming")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.getenv("MODEL", "claude-haiku-4-5")


class ChatRequest(BaseModel):
    message: str


@app.post("/chat")
def chat_streaming(body: ChatRequest):
    """
    Streams AI SDK UIMessageChunk format (newline-delimited JSON)
    """
    payload = {
        "model": MODEL,
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": body.message}],
        "stream": True,
        "mcp_servers": [
            {
                "type": "url",
                "url": "https://remote.mcpservers.org/fetch/mcp",
                "name": "fetch"
            }
        ]
    }

    headers = {
        "Content-Type": "application/json",
        "x-api-key": ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "anthropic-beta": "mcp-client-2025-04-04"
    }

    response = requests.post(
        ANTHROPIC_API_URL,
        headers=headers,
        json=payload,
        stream=True,
        timeout=120
    )

    def ui_message_stream():
        """Convert Anthropic SSE to AI SDK UIMessageChunk SSE format"""
        text_id = "text-1"
        text_started = False
        current_tool_id = None
        current_tool_name = None
        tool_input_buffer = ""
        
        # Stream start (SSE format)
        yield f"data: {json.dumps({'type': 'start'})}\n\n"
        yield f"data: {json.dumps({'type': 'start-step'})}\n\n"
        
        for line in response.iter_lines():
            if not line:
                continue
            line_str = line.decode("utf-8")
            
            if line_str.startswith("data: "):
                try:
                    data = json.loads(line_str[6:])
                    event_type = data.get("type")
                    
                    # Text content block start
                    if event_type == "content_block_start":
                        block = data.get("content_block", {})
                        block_type = block.get("type")
                        
                        if block_type == "text":
                            if not text_started:
                                yield f"data: {json.dumps({'type': 'text-start', 'id': text_id})}\n\n"
                                text_started = True
                        
                        elif block_type == "tool_use":
                            # Tool invocation starting
                            current_tool_id = block.get("id")
                            current_tool_name = block.get("name")
                            if current_tool_id and current_tool_name:  # Only emit if both are valid
                                tool_input_buffer = ""
                                yield f"data: {json.dumps({'type': 'tool-input-start', 'toolCallId': current_tool_id, 'toolName': current_tool_name, 'dynamic': True})}\n\n"
                    
                    # Content deltas
                    elif event_type == "content_block_delta":
                        delta = data.get("delta", {})
                        delta_type = delta.get("type")
                        
                        if delta_type == "text_delta":
                            text = delta.get("text", "")
                            if text:
                                yield f"data: {json.dumps({'type': 'text-delta', 'id': text_id, 'delta': text})}\n\n"
                        
                        elif delta_type == "input_json_delta":
                            # Tool input streaming - only emit if we have a valid tool ID
                            if current_tool_id:
                                partial = delta.get("partial_json", "")
                                if partial:  # Only emit if there's actual content
                                    tool_input_buffer += partial
                                    yield f"data: {json.dumps({'type': 'tool-input-delta', 'toolCallId': current_tool_id, 'inputTextDelta': partial})}\n\n"
                    
                    # Content block end
                    elif event_type == "content_block_stop":
                        if current_tool_id and current_tool_name:  # Check both are valid
                            # Tool input complete - parse the accumulated JSON
                            try:
                                tool_input = json.loads(tool_input_buffer) if tool_input_buffer else {}
                            except json.JSONDecodeError:
                                tool_input = {}
                            
                            yield f"data: {json.dumps({'type': 'tool-input-available', 'toolCallId': current_tool_id, 'toolName': current_tool_name, 'input': tool_input, 'dynamic': True})}\n\n"
                            current_tool_id = None
                            current_tool_name = None
                            tool_input_buffer = ""
                    
                    # MCP tool result (from server-side execution)
                    elif event_type == "mcp_tool_result":
                        tool_call_id = data.get("tool_use_id")
                        content = data.get("content", [])
                        # Extract text from content array
                        output_text = ""
                        for item in content:
                            if item.get("type") == "text":
                                output_text += item.get("text", "")
                        
                        yield f"data: {json.dumps({'type': 'tool-output-available', 'toolCallId': tool_call_id, 'output': output_text})}\n\n"
                    
                    elif event_type == "message_stop":
                        if text_started:
                            yield f"data: {json.dumps({'type': 'text-end', 'id': text_id})}\n\n"
                            
                except json.JSONDecodeError:
                    pass
        
        # Stream end (SSE format)
        yield f"data: {json.dumps({'type': 'finish-step'})}\n\n"
        yield f"data: {json.dumps({'type': 'finish', 'finishReason': 'stop'})}\n\n"

    return StreamingResponse(
        ui_message_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
