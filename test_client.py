"""
Simple test client to demonstrate API usage
"""
import requests
import json
import sys


BASE_URL = "http://localhost:8000"


def test_non_streaming():
    """Test the non-streaming endpoint"""
    print("\n=== Testing Non-Streaming Endpoint ===")
    response = requests.post(
        f"{BASE_URL}/chat",
        json={"message": "What is 2+2? Answer in one sentence."},
        timeout=30
    )

    if response.status_code == 200:
        data = response.json()
        print(f"Response: {data['message']}")
    else:
        print(f"Error: {response.status_code} - {response.text}")


def test_streaming():
    """Test the streaming endpoint"""
    print("\n=== Testing Streaming Endpoint ===")
    print("Streaming response:\n")

    response = requests.post(
        f"{BASE_URL}/chat/stream",
        json={"message": "Count from 1 to 5, one number per line."},
        stream=True,
        timeout=30
    )

    for line in response.iter_lines():
        if line:
            decoded = line.decode('utf-8')
            print(decoded)

            # Parse and display text deltas for better readability
            if decoded.startswith("data:"):
                try:
                    data = json.loads(decoded[5:])
                    if data.get("type") == "content_block_delta":
                        if "delta" in data and "text" in data["delta"]:
                            text = data["delta"]["text"]
                            print(f"  -> TEXT: {repr(text)}")
                except:
                    pass


def test_streaming_simple():
    """Test streaming with simple text accumulation"""
    print("\n=== Testing Streaming (Clean Output) ===")
    print("Response: ", end="", flush=True)

    response = requests.post(
        f"{BASE_URL}/chat/stream",
        json={"message": "Say hello in 3 different languages."},
        stream=True,
        timeout=30
    )

    for line in response.iter_lines():
        if line:
            decoded = line.decode('utf-8')

            # Extract only the text content
            if decoded.startswith("data:"):
                try:
                    data = json.loads(decoded[5:])
                    if data.get("type") == "content_block_delta":
                        if "delta" in data and "text" in data["delta"]:
                            text = data["delta"]["text"]
                            print(text, end="", flush=True)
                except:
                    pass

    print("\n")  # New line after streaming


if __name__ == "__main__":
    print("Claude MCP Simple Demo - Test Client")
    print("=" * 50)

    try:
        # Test if server is running
        response = requests.get(BASE_URL, timeout=5)
        if response.status_code != 200:
            print("ERROR: Server is not responding correctly")
            sys.exit(1)

        # Run tests
        test_non_streaming()
        test_streaming_simple()
        # test_streaming()  # Uncomment for verbose SSE output

        print("\n" + "=" * 50)
        print("All tests completed!")

    except requests.exceptions.ConnectionError:
        print(f"ERROR: Could not connect to server at {BASE_URL}")
        print("Make sure the server is running: python main.py")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nTests interrupted by user")
        sys.exit(0)
