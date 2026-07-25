import sys
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.ep_runner import EnergyPlusRunner

# Global state to keep track of handles and time
handles = {}
api_data_printed = False

def callback_function(state_ptr):
    global api_data_printed, handles
    
    runner_api = runner.api
    exchange = runner_api.exchange
    
    # 1. Skip if API data is not fully ready
    if not exchange.api_data_fully_ready(state_ptr):
        return
        
    # 2. Skip if in warmup
    if exchange.warmup_flag(state_ptr):
        return
        
    # 3. Print available exchange points once to inspect variables and actuators
    if not api_data_printed:
        api_data_printed = True
        print("\n=== Printing a sample of available API Data points ===")
        points = exchange.get_api_data(state_ptr)
        actuators = [p for p in points if p.what == "Actuator"]
        variables = [p for p in points if p.what == "OutputVariable"]
        
        print(f"Total Actuators: {len(actuators)}")
        print("Sample Actuators:")
        for act in actuators[:15]:
            print(f"  Component: {act.name}, Control: {act.type}, Key: {act.key}")
            
        print(f"\nTotal Variables: {len(variables)}")
        print("Sample Variables:")
        for var in variables[:15]:
            print(f"  Name: {var.name}, Key: {var.key}")
            
        # Let's resolve the handles we need
        print("\nResolving handles...")
        zones = ["SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1"]
        handles["zone_temp"] = {}
        handles["zone_pmv"] = {}
        handles["cool_actuator"] = {}
        handles["heat_actuator"] = {}
        
        for zone in zones:
            handles["zone_temp"][zone] = exchange.get_variable_handle(
                state_ptr, "Zone Air Temperature", zone
            )
            handles["zone_pmv"][zone] = exchange.get_variable_handle(
                state_ptr, "Zone Thermal Comfort Fanger Model PMV", zone
            )
            handles["cool_actuator"][zone] = exchange.get_actuator_handle(
                state_ptr, "Zone Temperature Control", "Cooling Setpoint", zone
            )
            handles["heat_actuator"][zone] = exchange.get_actuator_handle(
                state_ptr, "Zone Temperature Control", "Heating Setpoint", zone
            )
            
        handles["outdoor_temp"] = exchange.get_variable_handle(
            state_ptr, "Site Outdoor Air Drybulb Temperature", "Environment"
        )
        handles["elec_meter"] = exchange.get_meter_handle(
            state_ptr, "Electricity:Facility"
        )
        
        print(f"Resolved Handles Summary:")
        print(f"  Outdoor Temp Handle: {handles['outdoor_temp']}")
        print(f"  Electricity Meter Handle: {handles['elec_meter']}")
        for zone in zones:
            print(f"  {zone} -> Temp: {handles['zone_temp'][zone]}, PMV: {handles['zone_pmv'][zone]}, CoolAct: {handles['cool_actuator'][zone]}, HeatAct: {handles['heat_actuator'][zone]}")
        print("====================================================\n")
        
    # 4. Hourly logging & actuation test
    minutes = exchange.minutes(state_ptr)
    # We log at minute 0 of each hour
    if minutes == 0:
        hour = exchange.hour(state_ptr)
        day = exchange.day_of_month(state_ptr)
        month = exchange.month(state_ptr)
        
        # Stop after 2 days
        if month == 1 and day >= 3:
            print("Stopping simulation after 2 days of testing.")
            runner_api.runtime.stop_simulation(state_ptr)
            return
            
        outdoor_t = exchange.get_variable_value(state_ptr, handles["outdoor_temp"])
        elec_kwh = exchange.get_meter_value(state_ptr, handles["elec_meter"]) / 3600000.0 # convert Joules to kWh
        
        space1_t = exchange.get_variable_value(state_ptr, handles["zone_temp"]["SPACE1-1"])
        space1_pmv = exchange.get_variable_value(state_ptr, handles["zone_pmv"]["SPACE1-1"])
        
        print(f"[Sim Time {month:02d}-{day:02d} {hour:02d}:00] Outdoor Temp: {outdoor_t:.2f}C | Elec: {elec_kwh:.4f} kWh")
        print(f"  SPACE1-1 Temp: {space1_t:.2f}C | PMV: {space1_pmv:.2f}")
        
        # Test actuation (Phase 3): Let's offset the cooling setpoint to 26C during hours 12-18, otherwise 22C
        target_cool_sp = 26.0 if 12 <= hour < 18 else 22.0
        target_heat_sp = 19.0
        
        # Apply the actuators
        for zone in ["SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1"]:
            cool_h = handles["cool_actuator"][zone]
            heat_h = handles["heat_actuator"][zone]
            if cool_h != -1:
                exchange.set_actuator_value(state_ptr, cool_h, target_cool_sp)
            if heat_h != -1:
                exchange.set_actuator_value(state_ptr, heat_h, target_heat_sp)
                
        print(f"  Applied Setpoints -> Cooling: {target_cool_sp}C | Heating: {target_heat_sp}C for all zones")

def main():
    idf_path = os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_test_instrumentation")
    
    global runner
    runner = EnergyPlusRunner(output_dir)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        callback_function
    )
    
    # Run the simulation for a brief period or the full period
    # To run it quickly, we can let it run. It will execute the full Chicago weather simulation.
    print("Starting instrumentation test run...")
    runner.run(idf_path, epw_path)

if __name__ == "__main__":
    main()
