from mcp.server.fastmcp import FastMCP
import json

# Initialize the FastMCP server
mcp = FastMCP("eco_loop_mcp_server")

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
        
        # Weather and Energy
        self.outdoor_temperature = 10.0
        self.cumulative_kwh = 0.0
        self.current_demand_kw = 0.0
        
        # Time
        self.month = 1
        self.day = 1
        self.hour = 0
        
        # Actuator action queue (setpoints to be written to EnergyPlus)
        self.pending_actions = {}

# Global instance of simulation state
sim_state = SimulationState()

@mcp.tool()
def get_zone_state(zone_name: str) -> str:
    """
    Retrieves the current state of a specific zone, including temperature,
    PMV comfort index, and the active heating/cooling setpoints.
    """
    # Normalize zone name to match uppercase
    zone_name = zone_name.upper()
    if zone_name not in sim_state.zones:
        return json.dumps({"error": f"Zone '{zone_name}' not found. Available zones: {sim_state.zones}"})
        
    state = {
        "zone_name": zone_name,
        "temperature_c": round(sim_state.zone_temperatures.get(zone_name, 22.0), 2),
        "pmv_index": round(sim_state.zone_pmvs.get(zone_name, 0.0), 2),
        "current_cooling_setpoint": round(sim_state.cooling_setpoints.get(zone_name, 24.0), 2),
        "current_heating_setpoint": round(sim_state.heating_setpoints.get(zone_name, 20.0), 2),
    }
    return json.dumps(state)

@mcp.tool()
def get_energy_summary() -> str:
    """
    Retrieves the total building electricity consumption (cumulative kWh)
    and the current building demand rate (kW).
    """
    summary = {
        "cumulative_kwh": round(sim_state.cumulative_kwh, 4),
        "current_demand_kw": round(sim_state.current_demand_kw, 2),
        "sim_time": f"Month {sim_state.month:02d}, Day {sim_state.day:02d}, Hour {sim_state.hour:02d}:00"
    }
    return json.dumps(summary)

@mcp.tool()
def get_weather_forecast() -> str:
    """
    Retrieves the current outdoor dry-bulb temperature.
    """
    forecast = {
        "current_outdoor_temp_c": round(sim_state.outdoor_temperature, 2),
        "sim_time": f"Month {sim_state.month:02d}, Day {sim_state.day:02d}, Hour {sim_state.hour:02d}:00"
    }
    return json.dumps(forecast)

@mcp.tool()
def set_zone_setpoint(zone_name: str, cooling_setpoint: float, heating_setpoint: float) -> str:
    """
    Sets the cooling and heating temperature setpoints for a specific zone.
    The cooling setpoint must be higher than the heating setpoint by at least 0.5 degrees C.
    """
    zone_name = zone_name.upper()
    if zone_name not in sim_state.zones:
        return json.dumps({"error": f"Zone '{zone_name}' not found. Available zones: {sim_state.zones}"})
        
    if cooling_setpoint <= heating_setpoint:
        return json.dumps({"error": "Cooling setpoint must be strictly greater than heating setpoint."})
        
    if cooling_setpoint - heating_setpoint < 0.5:
        return json.dumps({"error": "Deadband between cooling and heating setpoint must be at least 0.5 degrees C."})
        
    # Queue the action for the next simulation timestep
    sim_state.pending_actions[zone_name] = {
        "cooling_setpoint": cooling_setpoint,
        "heating_setpoint": heating_setpoint
    }
    
    # Update local state cache as well
    sim_state.cooling_setpoints[zone_name] = cooling_setpoint
    sim_state.heating_setpoints[zone_name] = heating_setpoint
    
    return json.dumps({
        "success": True,
        "message": f"Setpoints for {zone_name} queued. Cooling: {cooling_setpoint}C, Heating: {heating_setpoint}C"
    })
