import os
import sys
import json
import logging
from src.tools_server import sim_state, set_zone_setpoint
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

        # Clear pending action queue
        sim_state.pending_actions.clear()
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
            if timestep_seconds > 0:
                current_demand_kw = (joules_diff / 1000.0) / timestep_seconds
                
            # Update shared tools state object
            sim_state.outdoor_temperature = outdoor_temp
            sim_state.cumulative_kwh = cumulative_kwh
            sim_state.current_demand_kw = current_demand_kw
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
            sim_time_str = f"Month {month:02d}, Day {day:02d}, Hour {hour:02d}:00"
            logger.info(f"=== Triggering LLM Decision Boundary at {sim_time_str} ===")
            
            # Build system and user prompts
            system_prompt = get_system_prompt()
            user_prompt = format_user_prompt(sim_state)
            
            # Call local LLM (fails loud if malformed or offline)
            try:
                tool_calls = self.llm_client.get_decisions(system_prompt, user_prompt)
                
                # Copy current setpoints before updates for logging
                prev_cool_sps = sim_state.cooling_setpoints.copy()
                prev_heat_sps = sim_state.heating_setpoints.copy()
                
                # Reset pending actions queue and process tool calls
                sim_state.pending_actions.clear()
                
                for tc in tool_calls:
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
                        
                    if name == "set_zone_setpoint":
                        zone_name = args.get("zone_name")
                        cool_sp = args.get("cooling_setpoint")
                        heat_sp = args.get("heating_setpoint")
                        
                        if zone_name and cool_sp is not None and heat_sp is not None:
                            # Invoke the MCP tool function in-process
                            res_str = set_zone_setpoint(zone_name, cool_sp, heat_sp)
                            res = json.loads(res_str)
                            
                            if "success" in res:
                                logger.info(f"LLM Actuation Success for {zone_name}: Cool={cool_sp}C, Heat={heat_sp}C")
                            else:
                                logger.warning(f"LLM Actuation Rejected: {res.get('error')}")
                                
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
                        tool_call_json=json.dumps(tool_calls)
                    )
            except Exception as e:
                logger.error(f"FAIL LOUD: Exception during LLM decision path: {e}")
                # We skip and do not update setpoints, keeping the current ones steady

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
