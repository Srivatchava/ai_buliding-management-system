import requests
import json
import logging

logger = logging.getLogger("eco_loop")

class LLMClient:
    """
    Handles communication with Ollama's chat endpoint, providing the tool schemas
    and parsing model responses for tool calls.
    """
    def __init__(self, url: str = "http://localhost:11434/api/chat", model: str = "qwen2.5:3b"):
        self.url = url
        self.model = model
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "set_zone_setpoint",
                    "description": "Sets the cooling and heating temperature setpoints for a specific zone.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "zone_name": {
                                "type": "string",
                                "description": "Name of the zone (SPACE1-1, SPACE2-1, SPACE3-1, SPACE4-1, or SPACE5-1)."
                            },
                            "cooling_setpoint": {
                                "type": "number",
                                "description": "The cooling setpoint temperature in degrees C. Must be higher than the heating setpoint by at least 0.5C."
                            },
                            "heating_setpoint": {
                                "type": "number",
                                "description": "The heating setpoint temperature in degrees C. Must be lower than the cooling setpoint by at least 0.5C."
                            }
                        },
                        "required": ["zone_name", "cooling_setpoint", "heating_setpoint"]
                    }
                }
            }
        ]

    def get_decisions(self, system_prompt: str, user_prompt: str) -> list:
        """
        Sends the current simulation state prompts to Ollama and returns any parsed tool calls.
        """
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False,
            "tools": self.tools
        }
        
        try:
            logger.info("Sending prompt to Ollama...")
            response = requests.post(self.url, json=payload, timeout=60)
            
            if response.status_code != 200:
                logger.error(f"Ollama API error: Status code {response.status_code}. Response: {response.text}")
                return []
                
            data = response.json()
            message = data.get("message", {})
            tool_calls = message.get("tool_calls", [])
            
            if tool_calls:
                logger.info(f"Ollama returned {len(tool_calls)} tool calls.")
                return tool_calls
            else:
                logger.warning(f"Ollama response contained no tool calls. Content: {message.get('content', '')}")
                return []
                
        except Exception as e:
            logger.error(f"Error querying Ollama API: {e}", exc_info=True)
            return []
