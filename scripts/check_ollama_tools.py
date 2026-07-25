import requests
import json
import sys

URL = "http://localhost:11434/api/chat"
payload = {
    "model": "qwen2.5:3b",
    "messages": [
        {
            "role": "user",
            "content": "Get the current weather details."
        }
    ],
    "stream": False,
    "tools": [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get current weather details",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        }
    ]
}

print("Sending request to Ollama chat API at http://localhost:11434/api/chat...")
try:
    response = requests.post(URL, json=payload, timeout=60)
    if response.status_code != 200:
        print(f"FAILED: Status code {response.status_code}")
        print(response.text)
        sys.exit(1)
        
    data = response.json()
    message = data.get("message", {})
    tool_calls = message.get("tool_calls", [])
    
    print("\nResponse Message Object:")
    print(json.dumps(message, indent=2))
    
    if tool_calls:
        print("\nSUCCESS: Tool calls were successfully returned by Ollama!")
        sys.exit(0)
    else:
        print("\nWARNING: No tool calls returned, but API answered. Let's make sure model is behaving.")
        # Sometimes a prompt needs to be more direct to trigger the tool
        # Let's try again with a very explicit instruction
        payload["messages"] = [
            {
                "role": "user",
                "content": "You MUST call the tool get_weather now. Do not write text."
            }
        ]
        response = requests.post(URL, json=payload, timeout=60)
        data = response.json()
        message = data.get("message", {})
        tool_calls = message.get("tool_calls", [])
        print("\nSecond attempt Response Message Object:")
        print(json.dumps(message, indent=2))
        if tool_calls:
            print("\nSUCCESS: Tool calls were successfully returned on second attempt!")
            sys.exit(0)
        else:
            print("\nFAILED: qwen2.5:3b did not produce tool calls in either attempt.")
            sys.exit(1)
            
except Exception as e:
    print(f"Exception encountered: {e}")
    sys.exit(1)
