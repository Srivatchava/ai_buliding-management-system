import requests
import json
import logging
from src.tools_server import TOOL_SCHEMAS

logger = logging.getLogger("eco_loop")

class LLMClient:
    """
    Handles communication with Ollama's chat endpoint, providing the tool schemas
    and parsing model responses for tool calls.
    """
    def __init__(self, url: str = "http://localhost:11434/api/chat", model: str = "qwen2.5:3b"):
        self.url = url
        self.model = model
        self.tools = TOOL_SCHEMAS

    def get_decisions(self, system_prompt: str, user_prompt: str) -> dict:
        """
        Sends the current simulation state prompts to Ollama and returns parsed tool calls and reasoning text.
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
            logger.debug("Sending prompt to Ollama...")
            response = requests.post(self.url, json=payload, timeout=60)
            
            if response.status_code != 200:
                logger.error(f"Ollama API error: Status code {response.status_code}. Response: {response.text}")
                return {"tool_calls": [], "reasoning": ""}
                
            data = response.json()
            message = data.get("message", {})
            tool_calls = message.get("tool_calls", [])
            content_text = message.get("content", "").strip()
            
            if tool_calls:
                logger.debug(f"Ollama returned {len(tool_calls)} tool calls.")
            else:
                logger.debug(f"Ollama response contained no tool calls. Content: {content_text}")
                
            return {
                "tool_calls": tool_calls,
                "reasoning": content_text
            }
                
        except Exception as e:
            logger.warning(f"Ollama API Error/Timeout ({e}) - Retaining previous setpoints.")
            return {"tool_calls": [], "reasoning": ""}

    def run_agent_loop(self, system_prompt: str, user_prompt: str, tool_registry: dict, max_turns: int = 3) -> dict:
        """
        Executes a multi-turn ReAct autonomous agent loop with Ollama.
        The agent can call read-only telemetry tools, observe their output in the conversation history,
        and subsequently call actuator tools (set_zone_setpoint).
        Bounded by max_turns (default 3) to prevent infinite loops and manage latency.
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        all_tool_calls = []
        final_reasoning = ""
        turns_taken = 0
        setpoint_modified = False
        
        while turns_taken < max_turns and not setpoint_modified:
            turns_taken += 1
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "tools": self.tools
            }
            
            try:
                logger.debug(f"Executing ReAct turn {turns_taken}/{max_turns}...")
                response = requests.post(self.url, json=payload, timeout=60)
                
                if response.status_code != 200:
                    logger.error(f"Ollama API error on turn {turns_taken}: Status {response.status_code}. Text: {response.text}")
                    break
                    
                data = response.json()
                message = data.get("message", {})
                tool_calls = message.get("tool_calls", [])
                content_text = message.get("content", "").strip()
                
                if content_text:
                    final_reasoning = content_text
                    
                # Append assistant message to history so the model knows what it said/called
                messages.append(message)
                
                if not tool_calls:
                    # Model chose not to call any tools this turn (terminated reasoning / optimal state)
                    logger.debug(f"Turn {turns_taken}: No tool calls emitted. Ending ReAct loop.")
                    break
                    
                for tc in tool_calls:
                    all_tool_calls.append(tc)
                    func_info = tc.get("function", {})
                    name = func_info.get("name")
                    args_raw = func_info.get("arguments", "{}")
                    
                    if isinstance(args_raw, str):
                        try:
                            args = json.loads(args_raw)
                        except Exception:
                            args = {}
                    else:
                        args = args_raw
                        
                    if name == "set_zone_setpoint":
                        setpoint_modified = True
                        
                    if name in tool_registry:
                        try:
                            res_str = tool_registry[name](**args)
                            # Feed tool result back into chat history for next ReAct turn
                            messages.append({
                                "role": "tool",
                                "content": res_str
                            })
                        except Exception as ex:
                            err_msg = json.dumps({"error": f"Tool execution error: {ex}"})
                            messages.append({"role": "tool", "content": err_msg})
                            logger.error(f"Error executing tool '{name}' on turn {turns_taken}: {ex}")
                    else:
                        messages.append({"role": "tool", "content": json.dumps({"error": f"Unknown tool '{name}'"})})
                        logger.warning(f"LLM called unknown tool: '{name}'")
                        
            except Exception as e:
                logger.warning(f"Ollama API Error/Timeout on ReAct turn {turns_taken} ({e}) - Breaking loop.")
                break
                
        return {
            "tool_calls": all_tool_calls,
            "reasoning": final_reasoning,
            "turns_taken": turns_taken,
            "setpoint_modified": setpoint_modified
        }
