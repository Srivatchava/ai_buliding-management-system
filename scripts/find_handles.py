import sys
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.ep_runner import EnergyPlusRunner

def callback_function(state_ptr):
    runner_api = runner.api
    exchange = runner_api.exchange
    
    if not exchange.api_data_fully_ready(state_ptr):
        return
        
    print("\n=== Diagnosing API Data Names ===")
    points = exchange.get_api_data(state_ptr)
    
    print("\nMatching Variables:")
    for p in points:
        if p.what == "OutputVariable" and ("pmv" in p.name.lower() or "comfort" in p.name.lower() or "temperature" in p.name.lower()):
            print(f"  Name: '{p.name}', Key: '{p.key}'")
            
    print("\nMatching Meters:")
    for p in points:
        if p.what == "OutputMeter" or "elec" in p.name.lower():
            print(f"  What: '{p.what}', Name: '{p.name}', Key: '{p.key}'")
            
    # Try resolving handles directly
    h_temp = exchange.get_variable_handle(state_ptr, "Zone Air Temperature", "SPACE1-1")
    h_pmv = exchange.get_variable_handle(state_ptr, "Zone Thermal Comfort Fanger Model PMV", "SPACE1-1")
    h_meter = exchange.get_meter_handle(state_ptr, "Electricity:Facility")
    
    print(f"\nDirect Resolution Test:")
    print(f"  Zone Air Temperature Handle: {h_temp}")
    print(f"  Zone Thermal Comfort Fanger Model PMV Handle: {h_pmv}")
    print(f"  Electricity:Facility Meter Handle: {h_meter}")
    
    runner_api.runtime.stop_simulation(state_ptr)

def main():
    idf_path = os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_find_handles")
    
    global runner
    runner = EnergyPlusRunner(output_dir)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        callback_function
    )
    runner.run(idf_path, epw_path)

if __name__ == "__main__":
    main()
