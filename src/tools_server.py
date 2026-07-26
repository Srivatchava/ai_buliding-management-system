import json

# In-memory shared state for the simulation (accessed by both ep_runner and tools)
class SimulationState:
    def __init__(self):
        self.zones = ["SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1"]
        
        # State variables
        self.zone_temperatures = {z: 22.0 for z in self.zones}
        self.zone_pmvs = {z: 0.0 for z in self.zones}
        
        # Active setpoints
        self.cooling_setpoints = {z: 24.0 for z in self.zones}
        self.heating_setpoints = {z: 20.0 for z in self.zones}
        
        # Weather, Energy, and Carbon
        self.outdoor_temperature = 10.0
        self.cumulative_kwh = 0.0
        self.current_demand_kw = 0.0
        self.cumulative_kg_co2 = 0.0
        self.current_demand_kg_co2 = 0.0
        
        # Time
        self.month = 1
        self.day = 1
        self.hour = 0

# Global instance of simulation state
sim_state = SimulationState()

def get_zone_state(zone_name: str = "ALL") -> str:
    """
    Retrieves the current state of a specific zone (or 'ALL' for all zones), including temperature,
    PMV comfort index, and the active heating/cooling setpoints.
    """
    zone_name = zone_name.upper()
    if zone_name == "ALL":
        all_states = {}
        for z in sim_state.zones:
            pmv = sim_state.zone_pmvs.get(z, 0.0)
            status = "TOO COLD" if pmv < -0.5 else ("TOO WARM" if pmv > 0.5 else "COMFORTABLE")
            all_states[z] = {
                "temperature_c": round(sim_state.zone_temperatures.get(z, 22.0), 2),
                "pmv_index": round(pmv, 2),
                "pmv_status": status,
                "current_cooling_setpoint": round(sim_state.cooling_setpoints.get(z, 24.0), 2),
                "current_heating_setpoint": round(sim_state.heating_setpoints.get(z, 20.0), 2),
            }
        return json.dumps({"all_zones": all_states})
        
    if zone_name not in sim_state.zones:
        return json.dumps({"error": f"Zone '{zone_name}' not found. Available zones: {sim_state.zones}"})
        
    pmv = sim_state.zone_pmvs.get(zone_name, 0.0)
    status = "TOO COLD" if pmv < -0.5 else ("TOO WARM" if pmv > 0.5 else "COMFORTABLE")
    state = {
        "zone_name": zone_name,
        "temperature_c": round(sim_state.zone_temperatures.get(zone_name, 22.0), 2),
        "pmv_index": round(pmv, 2),
        "pmv_status": status,
        "current_cooling_setpoint": round(sim_state.cooling_setpoints.get(zone_name, 24.0), 2),
        "current_heating_setpoint": round(sim_state.heating_setpoints.get(zone_name, 20.0), 2),
    }
    return json.dumps(state)

def get_energy_summary() -> str:
    """
    Retrieves the total building electricity consumption (cumulative kWh),
    current demand (kW), and estimated carbon emissions (kg CO2).
    """
    summary = {
        "cumulative_kwh": round(sim_state.cumulative_kwh, 4),
        "current_demand_kw": round(sim_state.current_demand_kw, 2),
        "cumulative_kg_co2": round(sim_state.cumulative_kg_co2, 4),
        "current_demand_kg_co2": round(sim_state.current_demand_kg_co2, 2),
        "sim_time": f"Month {sim_state.month:02d}, Day {sim_state.day:02d}, Hour {sim_state.hour:02d}:00"
    }
    return json.dumps(summary)

def get_weather_forecast() -> str:
    """
    Retrieves the current outdoor dry-bulb temperature.
    """
    forecast = {
        "current_outdoor_temp_c": round(sim_state.outdoor_temperature, 2),
        "sim_time": f"Month {sim_state.month:02d}, Day {sim_state.day:02d}, Hour {sim_state.hour:02d}:00"
    }
    return json.dumps(forecast)

def set_zone_setpoint(zone_name: str, cooling_setpoint: float, heating_setpoint: float) -> str:
    """
    Sets the cooling and heating temperature setpoints for a specific zone (or 'ALL' for all 5 zones).
    Enforces absolute safety clamping (Cooling: 20-28C, Heating: 16-22C) and deadband >= 0.5C.
    """
    zone_name = zone_name.upper()
    
    try:
        cooling_setpoint = float(cooling_setpoint)
        heating_setpoint = float(heating_setpoint)
    except (ValueError, TypeError):
        return json.dumps({"error": "Setpoints must be valid numeric values."})

    # Absolute Safety Clamping
    cooling_setpoint = max(20.0, min(28.0, cooling_setpoint))
    heating_setpoint = max(16.0, min(22.0, heating_setpoint))
        
    if cooling_setpoint <= heating_setpoint:
        return json.dumps({"error": f"Cooling setpoint ({cooling_setpoint}C) must be strictly greater than heating setpoint ({heating_setpoint}C)."})
        
    if cooling_setpoint - heating_setpoint < 0.5:
        return json.dumps({"error": f"Deadband between cooling ({cooling_setpoint}C) and heating ({heating_setpoint}C) must be at least 0.5C."})
        
    if zone_name == "ALL":
        for z in sim_state.zones:
            sim_state.cooling_setpoints[z] = cooling_setpoint
            sim_state.heating_setpoints[z] = heating_setpoint
        return json.dumps({
            "success": True,
            "message": f"Setpoints for ALL zones updated. Cooling={cooling_setpoint}C, Heating={heating_setpoint}C"
        })
        
    if zone_name not in sim_state.zones:
        return json.dumps({"error": f"Zone '{zone_name}' not found. Available zones: {sim_state.zones}"})
        
    # Update local state cache
    sim_state.cooling_setpoints[zone_name] = cooling_setpoint
    sim_state.heating_setpoints[zone_name] = heating_setpoint
    
    return json.dumps({
        "success": True,
        "message": f"Setpoints for {zone_name} updated. Cooling={cooling_setpoint}C, Heating={heating_setpoint}C"
    })

def set_outdoor_air_flow(flow_rate_m3_s: float) -> str:
    """
    Sets the minimum outdoor air flow rate (m3/s) for building economizer ventilation / free cooling.
    Clamped safely between 0.05 and 2.0 m3/s.
    """
    try:
        flow_rate = float(flow_rate_m3_s)
    except (ValueError, TypeError):
        return json.dumps({"error": "Flow rate must be a numeric value."})

    flow_rate = max(0.05, min(2.0, flow_rate))
    setattr(sim_state, "outdoor_air_flow_m3_s", flow_rate)
    return json.dumps({
        "success": True,
        "message": f"Minimum outdoor air flow rate set to {flow_rate:.2f} m3/s for economizer free cooling."
    })

def set_fan_flow_rate(flow_rate_kg_s: float) -> str:
    """
    Sets the HVAC supply fan air mass flow rate (kg/s) to optimize fan motor electricity consumption.
    Clamped safely between 0.2 and 5.0 kg/s.
    """
    try:
        flow_rate = float(flow_rate_kg_s)
    except (ValueError, TypeError):
        return json.dumps({"error": "Flow rate must be a numeric value."})

    flow_rate = max(0.2, min(5.0, flow_rate))
    setattr(sim_state, "fan_flow_rate_kg_s", flow_rate)
    return json.dumps({
        "success": True,
        "message": f"HVAC supply fan air flow rate set to {flow_rate:.2f} kg/s to optimize fan power."
    })

# Tool registry for dynamic dispatch in orchestrator
tool_registry = {
    "get_zone_state": get_zone_state,
    "get_energy_summary": get_energy_summary,
    "get_weather_forecast": get_weather_forecast,
    "set_zone_setpoint": set_zone_setpoint,
    "set_outdoor_air_flow": set_outdoor_air_flow,
    "set_fan_flow_rate": set_fan_flow_rate
}

# Explicit tool schemas exposed to the LLM client
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_zone_state",
            "description": "Retrieves current zone state: temperature, PMV comfort index, and active setpoints.",
            "parameters": {
                "type": "object",
                "properties": {
                    "zone_name": {
                        "type": "string",
                        "description": "Name of the zone ('ALL', 'SPACE1-1', 'SPACE2-1', 'SPACE3-1', 'SPACE4-1', or 'SPACE5-1')."
                    }
                },
                "required": ["zone_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_energy_summary",
            "description": "Retrieves total building electricity consumption (kWh), current demand (kW), and estimated CO2 emissions (kg).",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather_forecast",
            "description": "Retrieves the current outdoor dry-bulb temperature.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "set_zone_setpoint",
            "description": "Sets cooling and heating setpoints for a zone. Clamps cooling (20-28C) and heating (16-22C), enforcing >=0.5C deadband.",
            "parameters": {
                "type": "object",
                "properties": {
                    "zone_name": {
                        "type": "string",
                        "description": "Name of the zone ('SPACE1-1', 'SPACE2-1', 'SPACE3-1', 'SPACE4-1', or 'SPACE5-1')."
                    },
                    "cooling_setpoint": {
                        "type": "number",
                        "description": "Cooling setpoint in degrees C (clamped to 20.0 - 28.0)."
                    },
                    "heating_setpoint": {
                        "type": "number",
                        "description": "Heating setpoint in degrees C (clamped to 16.0 - 22.0)."
                    }
                },
                "required": ["zone_name", "cooling_setpoint", "heating_setpoint"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "set_outdoor_air_flow",
            "description": "Sets minimum outdoor air ventilation flow rate (m3/s) for building free cooling / economizer mode.",
            "parameters": {
                "type": "object",
                "properties": {
                    "flow_rate_m3_s": {
                        "type": "number",
                        "description": "Minimum outdoor air flow rate in m3/s (clamped to 0.05 - 2.0)."
                    }
                },
                "required": ["flow_rate_m3_s"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "set_fan_flow_rate",
            "description": "Sets HVAC supply fan air mass flow rate (kg/s) to optimize fan motor electricity consumption.",
            "parameters": {
                "type": "object",
                "properties": {
                    "flow_rate_kg_s": {
                        "type": "number",
                        "description": "Supply fan air flow rate in kg/s (clamped to 0.2 - 5.0)."
                    }
                },
                "required": ["flow_rate_kg_s"]
            }
        }
    }
]
