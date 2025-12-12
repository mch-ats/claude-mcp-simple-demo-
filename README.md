# Claude MCP Streaming Demo

A minimal implementation of Claude API streaming with MCP (Model Context Protocol) integration, outputting AI SDK stream format for seamless Vercel AI SDK integration.

## Why This Demo Exists

This demonstrates the **correct way** to proxy Claude's streaming API with MCP tools for Vercel AI SDK. Key features:

1. **AI SDK stream format** - Converts Anthropic SSE to AI SDK data stream protocol
2. **Tool visibility** - MCP tool calls and results visible in UI
3. **Single conversion point** - Python handles all format conversion
4. **Working MCP integration** - Uses Fetch server from mcpservers.org

## Quick Start

### 1. Install Dependencies

```bash
cd claude-mcp-simple-demo
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your actual values
```

Required environment variables:
- `ANTHROPIC_API_KEY` - Your Anthropic API key

### 3. Run the Server

```bash
python main.py
# Or with uvicorn:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

### `POST /chat` - Streaming

Server-Sent Events (SSE) stream compatible with Vercel AI SDK.

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a story"}' \
  --no-buffer
```

**AI SDK example:**

```typescript
import { streamText } from 'ai';

const result = await streamText({
  model: 'claude-haiku-4-5', // Model name doesn't matter, server uses env
  messages: [{ role: 'user', content: 'Fetch content from https://example.com' }],
  streamProtocol: 'data', // AI SDK data stream protocol
  experimental_telemetry: {
    isEnabled: true,
  },
});

// Stream will show:
// "[Using tool: fetch from fetch]"
// "[Tool input: {...}]"
// "I've successfully fetched the content..."

for await (const chunk of result.textStream) {
  process.stdout.write(chunk);
}
```

**Key difference**: This server outputs AI SDK's data stream format (`0:"text"\n`), not raw Anthropic SSE. Tool calls are converted to visible text markers.

## Stream Format

The server converts Anthropic's SSE events to AI SDK's data stream protocol:

**Anthropic SSE** → **AI SDK Data Stream**
```
event: content_block_delta      →  0:"text chunk"
data: {"delta":{"text":"hi"}}   →  0:"hi"

event: message_stop             →  d:{}
```

**Benefits of this approach:**
- ✅ Tool calls visible in UI (not hidden in metadata)
- ✅ Works with any AI SDK consumer
- ✅ Single source of truth for conversion logic
- ✅ Simpler client code

**Example output:**
```
0:"[Using tool: fetch from fetch]"
0:"[Tool input: {\"url\":\"https://example.com\"}]"
0:"I've successfully fetched the content..."
d:{}
```

## MCP Support

This demo includes working MCP (Model Context Protocol) integration using the **Fetch** server from [mcpservers.org](https://mcpservers.org/remote-mcp-servers).

**Active MCP Server:**
- **Fetch**: `https://remote.mcpservers.org/fetch/mcp` - Provides web content fetching capabilities

**Try it:**
```bash
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "fetch content from https://example.com"}' \
  --no-buffer
```

**Other available servers** (see `main.py` for examples):
- GitHub: `https://api.githubcopilot.com/mcp/` (requires auth token)
- Notion, Sentry, Linear, Figma, and more at [mcpservers.org](https://mcpservers.org/remote-mcp-servers)

**Important**: The Anthropic API only supports **URL-based MCP servers** (`type: "url"`), not stdio-based servers. Stdio transport is only available in Claude Desktop, not the remote API.

## Architecture Decisions

### ✅ What This Demo Does Right

1. **AI SDK Stream Format**
   - Converts Anthropic SSE to AI SDK data stream protocol
   - Format: `0:"text"\n` for text, `d:{}\n` for completion
   - Direct compatibility with Vercel AI SDK

2. **Tool Visibility**
   - MCP tool calls visible in stream: `[Using tool: fetch]`
   - Tool inputs shown: `[Tool input: {...}]`
   - Tool results included in response

3. **Single Conversion Point**
   - Python server handles all format conversion
   - Client just consumes standard AI SDK stream
   - No complex client-side parsing needed

4. **Latest Anthropic API**
   - Claude Haiku 4.5 (fastest, most cost-efficient model)
   - API version 2023-06-01 (current stable version)
   - MCP beta: mcp-client-2025-04-04

5. **Working MCP Integration**
   - Fetch server from mcpservers.org
   - No auth required for testing
   - Easy to add more MCP servers

### ❌ What This Demo Intentionally Skips

To keep it focused, this demo does NOT include:

- Session management / conversation history
- Redis or database persistence
- Authentication / rate limiting
- Custom response transformations
- Complex error recovery

Add these features in your production implementation as needed.

## Testing with Different Prompts

```bash
# Simple question (no tools)
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is 2+2?"}' \
  --no-buffer

# Check available tools
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What tools do you have?"}' \
  --no-buffer

# Use MCP fetch tool
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Fetch and summarize https://example.com"}' \
  --no-buffer
```

## Extending This Demo

To add features from your production app:

### Adding Session History

```python
# Before payload creation:
history = load_history_from_redis(session_id)
messages = history + [{"role": "user", "content": body.message}]

payload = {
    "messages": messages,  # Use full history
    # ... rest of config
}

# After streaming completes:
save_to_redis(session_id, messages + [{"role": "assistant", "content": full_response}])
```

### Capturing Streamed Content

```python
def event_generator():
    accumulated = ""
    for line in response.iter_lines():
        if line:
            decoded = line.decode("utf-8")

            # Parse to accumulate (optional)
            if decoded.startswith("data:"):
                try:
                    data = json.loads(decoded[5:])
                    if "delta" in data and "text" in data["delta"]:
                        accumulated += data["delta"]["text"]
                except:
                    pass

            # Always forward original
            yield decoded + "\n"

    # Save after streaming
    save_to_history(session_id, accumulated)
```

## Key Takeaways

1. **Don't transform SSE events** - forward them as-is
2. **Use proper media types** - `text/event-stream` for SSE
3. **Keep it simple** - complexity should be opt-in
4. **Test with standard tools** - curl, EventSource, AI SDK

## License

MIT - Use this as a reference for your own implementations
# claude-mcp-simple-demo-
