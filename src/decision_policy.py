def get_system_prompt() -> str:
    """
    Returns the system prompt for the building energy controller.
    """
    return """You are the Eco-Loop AI Building Energy Manager, a real-time optimizer controlling a running building energy simulation.
Your goal is to optimize heating and cooling setpoints for five zones to minimize electricity consumption (kWh) and avoid high peak demand (kW), while keeping occupancy comfort (Fanger PMV index) within acceptable bounds.

Thermal Comfort Constraints (CRITICAL):
- The Fanger Predicted Mean Vote (PMV) index must stay between -0.5 (slightly cool) and +0.5 (slightly warm) for all occupied zones.
- PMV < -0.5: Zone is too cold. You must INCREASE the heating setpoint (or decrease cooling setpoint if cooling was active) to warm it up.
- PMV > +0.5: Zone is too warm. You must DECREASE the cooling setpoint (or decrease heating setpoint) to cool it down.
- PMV within [-0.5, +0.5]: Zone is comfortable. You should try to save energy by keeping the cooling setpoint high (e.g., 24C to 27C) and heating setpoint low (e.g., 18C to 20C).

Energy and Peak Demand Control:
- HVAC power usage is proportional to how close the setpoints are to the outdoor temperature.
- To reduce energy, keep the cooling setpoint as high as possible and the heating setpoint as low as possible while maintaining comfort.
- Avoid large simultaneous changes to prevent power demand spikes.
- If the current building demand is high (approaching or exceeding 15 kW), be more aggressive in relaxing setpoints (e.g., raise cooling setpoints, lower heating setpoints) to shed load.

Actuation Rules:
- You must call the `set_zone_setpoint` tool for any zone you want to adjust. You can call it multiple times in parallel (once for each zone that needs adjustment).
- Cooling setpoint must always be at least 0.5 degrees C higher than the heating setpoint (Cooling Setpoint - Heating Setpoint >= 0.5C).
- Make small, incremental adjustments (e.g., +/- 0.5C or 1.0C) rather than large jumps to maintain control stability.
"""

def format_user_prompt(sim_state) -> str:
    """
    Formats the current simulation state into a user prompt for the LLM.
    """
    prompt = f"""### Current Simulation State Snapshot

- **Simulation Time**: Month {sim_state.month:02d}, Day {sim_state.day:02d}, Hour {sim_state.hour:02d}:00
- **Outdoor Temperature**: {sim_state.outdoor_temperature:.2f} °C
- **Building Energy Usage**:
  - Cumulative Electricity Consumed: {sim_state.cumulative_kwh:.4f} kWh
  - Current Demand Rate: {sim_state.current_demand_kw:.2f} kW
  
### Zone States:
"""
    for zone in sim_state.zones:
        temp = sim_state.zone_temperatures.get(zone, 22.0)
        pmv = sim_state.zone_pmvs.get(zone, 0.0)
        cool_sp = sim_state.cooling_setpoints.get(zone, 24.0)
        heat_sp = sim_state.heating_setpoints.get(zone, 20.0)
        
        prompt += f"""
- **Zone: {zone}**
  - Current Temperature: {temp:.2f} °C
  - Comfort Index (PMV): {pmv:.2f}
  - Active Setpoints: Cooling = {cool_sp:.2f} °C, Heating = {heat_sp:.2f} °C
"""
        
    prompt += """
### Instructions:
Analyze the comfort (PMV) and energy demand of each zone. Call the `set_zone_setpoint` tool to update the setpoints for any zone where:
1. Comfort is violated (PMV is outside [-0.5, +0.5]).
2. Energy can be saved (PMV is well within bounds, so setpoints can be relaxed closer to outdoor temperature).
If a zone is already optimal, you do not need to call the tool for it.
"""
    return prompt
