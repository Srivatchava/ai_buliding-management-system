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
        
    print("\n=== Matching variables ===")
    points = exchange.get_api_data(state_ptr)
    for p in points:
        name_lower = p.name.lower()
        key_lower = p.key.lower()
        if "pmv" in name_lower or "fanger" in name_lower or "comfort" in name_lower:
            print(f"Variable -> Name: '{p.name}', Key: '{p.key}', What: '{p.what}', Type: '{p.type}'")
            
    print("\n=== Matching meters ===")
    for p in points:
        name_lower = p.name.lower()
        key_lower = p.key.lower()
        if "electricity" in key_lower or "facility" in key_lower:
            print(f"Meter/Var -> Name: '{p.name}', Key: '{p.key}', What: '{p.what}'")
            
    # Stop simulation
    runner_api.runtime.stop_simulation(state_ptr)

def main():
    idf_path = os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_find_fanger")
    
    global runner
    runner = EnergyPlusRunner(output_dir)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        callback_function
    )
    runner.run(idf_path, epw_path)

if __name__ == "__main__":
    main()
