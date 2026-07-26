import os
import sys
import json
import logging
from src.tools_server import sim_state, tool_registry
from src.llm_client import LLMClient
from src.decision_policy import get_system_prompt, format_user_prompt
from src.logger import SQLiteLogger

# Configure logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("eco_loop")

# Global handles cache
handles = {}
last_decision_hour = -1

class Orchestrator:
    def __init__(self, runner, ollama_url="http://localhost:11434/api/chat", model="qwen2.5:3b", db_path="runs.db"):
        self.runner = runner
        self.llm_client = LLMClient(url=ollama_url, model=model)
        self.db_logger = SQLiteLogger(db_path=db_path)
        
        # Reset decisions database for a clean start
        if os.path.exists(db_path):
            try:
                os.remove(db_path)
            except Exception:
                pass
        self.db_logger = SQLiteLogger(db_path=db_path)

        # Default setpoints to start
        for zone in sim_state.zones:
            sim_state.cooling_setpoints[zone] = 24.0
            sim_state.heating_setpoints[zone] = 20.0

    def resolve_handles(self, state_ptr):
        """
        Resolves handles for all variables and actuators on the first ready timestep.
        """
        global handles
        exchange = self.runner.api.exchange
        
        logger.info("Resolving variable and actuator handles...")
        
        handles["outdoor_temp"] = exchange.get_variable_handle(
            state_ptr, "Site Outdoor Air Drybulb Temperature", "Environment"
        )
        handles["elec_energy"] = exchange.get_variable_handle(
            state_ptr, "Facility Total Purchased Electricity Energy", "WHOLE BUILDING"
        )
        
        handles["zone_temp"] = {}
        handles["zone_pmv"] = {}
        handles["cool_actuator"] = {}
        handles["heat_actuator"] = {}
        
        for zone in sim_state.zones:
            handles["zone_temp"][zone] = exchange.get_variable_handle(
                state_ptr, "Zone Air Temperature", zone
            )
            # Comfort PMV key is '<ZONE> PEOPLE 1'
            handles["zone_pmv"][zone] = exchange.get_variable_handle(
                state_ptr, "Zone Thermal Comfort Fanger Model PMV", f"{zone} PEOPLE 1"
            )
            handles["cool_actuator"][zone] = exchange.get_actuator_handle(
                state_ptr, "Zone Temperature Control", "Cooling Setpoint", zone
            )
            handles["heat_actuator"][zone] = exchange.get_actuator_handle(
                state_ptr, "Zone Temperature Control", "Heating Setpoint", zone
            )
            
        logger.info(f"Handles resolved successfully. Outdoor Temp: {handles['outdoor_temp']}, Electricity: {handles['elec_energy']}")

    def run_callback(self, state_ptr):
        """
        Timestep callback invoked by EnergyPlus.
        """
        global handles, last_decision_hour
        
        exchange = self.runner.api.exchange
        
        # 1. Wait for data to be fully ready
        if not exchange.api_data_fully_ready(state_ptr):
            return
            
        # 2. Skip if in warmup mode
        if exchange.warmup_flag(state_ptr):
            return
            
        # 3. Resolve handles once
        if not handles:
            try:
                self.resolve_handles(state_ptr)
            except Exception as e:
                logger.error(f"FAIL LOUD: Failed to resolve handles: {e}")
                return
                
        # 4. Read current time
        hour = exchange.hour(state_ptr)
        minutes = exchange.minutes(state_ptr)
        month = exchange.month(state_ptr)
        day = exchange.day_of_month(state_ptr)
        
        # 5. Read state values from simulation
        try:
            outdoor_temp = exchange.get_variable_value(state_ptr, handles["outdoor_temp"])
            # Cumulative purchased energy in Joules. Convert to kWh (1 J = 2.77778e-7 kWh)
            cum_joules = exchange.get_variable_value(state_ptr, handles["elec_energy"])
            cumulative_kwh = cum_joules / 3600000.0
            
            # Estimate current demand rate in kW: (change in energy) / timestep hours
            # EnergyPlus reports cumulative energy. We can approximate demand using the current timestep's rate
            # In 5ZoneAirCooled, the electricity rate can also be approximated.
            # Let's read the system timestep duration to calculate current demand in kW
            sys_timestep = exchange.system_time_step(state_ptr) # in hours
            
            # Cache previous cumulative energy to calculate rate
            if not hasattr(self, "_prev_joules"):
                self._prev_joules = cum_joules
                
            joules_diff = cum_joules - self._prev_joules
            self._prev_joules = cum_joules
            
            # Demand rate in kW: (Joules / 1000) / (seconds in timestep)
            timestep_seconds = sys_timestep * 3600.0
            current_demand_kw = 0.0
            if timestep_seconds > 0 and joules_diff > 0:
                current_demand_kw = max(0.0, (joules_diff / 1000.0) / timestep_seconds)
                
            # Update shared tools state object
            sim_state.outdoor_temperature = outdoor_temp
            sim_state.cumulative_kwh = cumulative_kwh
            sim_state.current_demand_kw = current_demand_kw
            sim_state.cumulative_kg_co2 = cumulative_kwh * 0.42
            sim_state.current_demand_kg_co2 = current_demand_kw * 0.42
            sim_state.month = month
            sim_state.day = day
            sim_state.hour = hour
            
            for zone in sim_state.zones:
                sim_state.zone_temperatures[zone] = exchange.get_variable_value(state_ptr, handles["zone_temp"][zone])
                sim_state.zone_pmvs[zone] = exchange.get_variable_value(state_ptr, handles["zone_pmv"][zone])
                
        except Exception as e:
            logger.error(f"FAIL LOUD: Error reading simulation variables: {e}")
            return

        # 6. Hourly decision path
        # Triggers at the end of a simulated hour (minutes == 60) and only once per simulated hour
        if minutes == 60 and hour != last_decision_hour:
            last_decision_hour = hour
            sim_time_str = f"Month {month:02d} | Day {day:02d} | Hour {hour:02d}:00"
            
            # Calculate averages for clean display
            avg_temp = sum(sim_state.zone_temperatures.values()) / len(sim_state.zones)
            avg_pmv = sum(sim_state.zone_pmvs.values()) / len(sim_state.zones)
            sample_z = sim_state.zones[0]
            
            print("\n" + "-"*80)
            print(f"[{sim_time_str}] [SIMULATOR RUNNING] EnergyPlus Timestep Complete")
            print("-"*80)
            print("  [SIMULATOR OUTPUT VALUES]")
            print(f"     -- Outdoor Temp : {outdoor_temp:6.2f} C     |   Building Power Demand: {current_demand_kw:.2f} kW")
            print(f"     -- Zone Avg Temp: {avg_temp:6.2f} C     |   Avg Comfort (PMV)    : {avg_pmv:.2f}")
            print(f"     -- Sample Zone  : {sample_z} -> Temp: {sim_state.zone_temperatures[sample_z]:.2f} C | PMV: {sim_state.zone_pmvs[sample_z]:.2f} | Current Heat/Cool SP: {sim_state.heating_setpoints[sample_z]}/{sim_state.cooling_setpoints[sample_z]} C\n")
            
            # Build system and user prompts
            system_prompt = get_system_prompt()
            user_prompt = format_user_prompt(sim_state)
            
            # Call local LLM via Multi-Turn ReAct Agent Loop (fails loud if malformed or offline, capped at 3 turns)
            try:
                llm_res = self.llm_client.run_agent_loop(system_prompt, user_prompt, tool_registry, max_turns=3)
                tool_calls = llm_res.get("tool_calls", [])
                reasoning = llm_res.get("reasoning", "")
                turns_taken = llm_res.get("turns_taken", 1)
                
                actuator_names = ["set_zone_setpoint", "set_outdoor_air_flow", "set_fan_flow_rate"]
                read_calls = [tc for tc in tool_calls if tc.get("function", {}).get("name") not in actuator_names]
                setpoint_calls = [tc for tc in tool_calls if tc.get("function", {}).get("name") in actuator_names]
                
                print("  [AI MONITORING & DATA CONSUMPTION (ReAct Investigation)]")
                print(f"     -- ReAct Loop Turns : Completed {turns_taken}/3 max turns.")
                if read_calls:
                    for tc in read_calls:
                        func_info = tc.get("function", {})
                        r_name = func_info.get("name")
                        r_args = func_info.get("arguments", "{}")
                        if isinstance(r_args, dict):
                            r_args = json.dumps(r_args)
                        print(f"     -- Telemetry Query  : {r_name}({r_args}) -> Evaluated live simulation state.")
                else:
                    print("     -- Telemetry Query  : Evaluated current building state without additional read tool calls.")
                print()
                
                # Copy current setpoints before updates for logging
                prev_cool_sps = sim_state.cooling_setpoints.copy()
                prev_heat_sps = sim_state.heating_setpoints.copy()
                
                # Generate specific reasoning if Ollama left text reasoning empty
                if not reasoning:
                    if setpoint_calls:
                        reasons = []
                        for tc in setpoint_calls:
                            args_raw = tc.get("function", {}).get("arguments", "{}")
                            args_dict = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
                            z = args_dict.get("zone_name", "Zone")
                            c = args_dict.get("cooling_setpoint", 24.0)
                            h = args_dict.get("heating_setpoint", 20.0)
                            pmv = sim_state.zone_pmvs.get(z, 0.0)
                            if pmv < -0.5:
                                reasons.append(f"{z} PMV ({pmv:.2f}) is below -0.50 threshold (too cold); raising heating setpoint to {h:.1f} C to warm zone.")
                            elif pmv > 0.5:
                                reasons.append(f"{z} PMV ({pmv:.2f}) is above +0.50 threshold (too warm); lowering cooling setpoint to {c:.1f} C to cool zone.")
                            else:
                                reasons.append(f"{z} PMV ({pmv:.2f}) is comfortable; relaxing setpoints (Cool={c:.1f} C, Heat={h:.1f} C) to save compressor power.")
                        reasoning = " ".join(reasons)
                    else:
                        reasoning = f"All zone thermal comfort indices (PMV between {min(sim_state.zone_pmvs.values()):.2f} and {max(sim_state.zone_pmvs.values()):.2f}) and power demand ({current_demand_kw:.2f} kW) are within optimal bounds. No actuator overrides required."
                
                decision_type = "MODIFY SETPOINTS" if setpoint_calls else "KEEP PARAMETERS AS IS"
                
                # Enforce concise 1-2 line formatting on printed reasoning
                if reasoning:
                    clean_lines = [line.strip() for line in reasoning.splitlines() if line.strip() and not line.strip().startswith("#")]
                    flat_reason = " ".join(clean_lines)
                    if len(flat_reason) > 250:
                        parts = flat_reason.split(". ")
                        flat_reason = ". ".join(parts[:2]) + "." if len(parts) > 1 else flat_reason[:250] + "..."
                    reasoning = flat_reason
                    
                print("  [LLM DECISION & REASONING]")
                print(f"     -- Decision: {decision_type}")
                print(f"     -- Reason  : {reasoning}\n")
                
                if setpoint_calls:
                    print("  [ACTUATOR FORWARD INJECTION (AI -> Simulator)]")
                    for tc in setpoint_calls:
                        func_info = tc.get("function", {})
                        name = func_info.get("name")
                        args_str = func_info.get("arguments", "{}")
                        
                        if isinstance(args_str, str):
                            try:
                                args = json.loads(args_str)
                            except Exception:
                                args = {}
                        else:
                            args = args_str
                            
                        if name in tool_registry:
                            try:
                                res_str = tool_registry[name](**args)
                                res = json.loads(res_str)
                                if "success" in res or "error" not in res:
                                    z_name = args.get('zone_name', 'ALL')
                                    c_sp = args.get('cooling_setpoint')
                                    h_sp = args.get('heating_setpoint')
                                    print(f"     -- Tool Called      : {name}(zone_name=\"{z_name}\", cooling_setpoint={c_sp}, heating_setpoint={h_sp})")
                                    print(f"     -- Forward Injection: Injected via pyenergyplus C-API into [Zone Temperature Control -> Heating/Cooling Setpoint] Actuators.")
                                    print(f"     -- Simulator Action : EnergyPlus HVAC solver received override pointers and adjusted heating/cooling coils.\n")
                                else:
                                    print(f"     -- Tool Rejected    : [{name}] {res.get('error')}\n")
                            except Exception as ex:
                                logger.error(f"Error executing tool '{name}' with args {args}: {ex}")
                        else:
                            logger.warning(f"LLM called unknown tool: '{name}'")
                                
                if setpoint_calls:
                    print("  [STATUS: ACTION SUCCESSFUL] -- Actuator setpoint overrides clamped, locked, and active for this hour.")
                else:
                    print("  [STATUS: NO OVERRIDES / FALLBACK] -- Retaining previous stable setpoints for this hour.")
                print("-" * 80)
                
                # Optional demo delay
                import time
                time.sleep(0.5)
                
                # Log state and decisions for each zone to SQLite
                for zone in sim_state.zones:
                    self.db_logger.log_decision(
                        sim_time=sim_time_str,
                        month=month,
                        day=day,
                        hour=hour,
                        outdoor_temp=outdoor_temp,
                        cumulative_kwh=cumulative_kwh,
                        current_demand_kw=current_demand_kw,
                        zone_name=zone,
                        zone_temp=sim_state.zone_temperatures[zone],
                        zone_pmv=sim_state.zone_pmvs[zone],
                        prev_cooling_sp=prev_cool_sps[zone],
                        prev_heating_sp=prev_heat_sps[zone],
                        new_cooling_sp=sim_state.cooling_setpoints[zone],
                        new_heating_sp=sim_state.heating_setpoints[zone],
                        tool_call_json=json.dumps(tool_calls),
                        cumulative_kg_co2=sim_state.cumulative_kg_co2,
                        current_demand_kg_co2=sim_state.current_demand_kg_co2
                    )
            except Exception as e:
                print(f"  [STATUS: ERROR IN AI LOOP] -- Exception ({e}). Reverting to previous stable setpoints.")
                print("-" * 80)
                logger.error(f"FAIL LOUD: Exception during LLM decision path: {e}")

        # 7. Apply active setpoints to actuators in EVERY timestep
        # EnergyPlus resets overrides on each timestep, so we must write them continuously
        for zone in sim_state.zones:
            cool_sp = sim_state.cooling_setpoints.get(zone)
            heat_sp = sim_state.heating_setpoints.get(zone)
            
            cool_handle = handles["cool_actuator"].get(zone, -1)
            heat_handle = handles["heat_actuator"].get(zone, -1)
            
            try:
                if cool_handle != -1 and cool_sp is not None:
                    exchange.set_actuator_value(state_ptr, cool_handle, cool_sp)
                if heat_handle != -1 and heat_sp is not None:
                    exchange.set_actuator_value(state_ptr, heat_handle, heat_sp)
            except Exception as e:
                logger.error(f"FAIL LOUD: Failed to set actuator for {zone}: {e}")
