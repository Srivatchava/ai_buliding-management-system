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
        
    print("\n=== Testing Meter Resolution ===")
    
    # 1. Wrapper call (which does .upper())
    h_wrapper = exchange.get_meter_handle(state_ptr, "Electricity:Facility")
    print(f"Wrapper get_meter_handle('Electricity:Facility'): {h_wrapper}")
    
    # 2. Direct C function call with case-preserved name
    h_direct_proper = exchange.api.getMeterHandle(state_ptr, b"Electricity:Facility")
    print(f"Direct getMeterHandle(b'Electricity:Facility'): {h_direct_proper}")
    
    # 3. Direct C function call with uppercase name
    h_direct_upper = exchange.api.getMeterHandle(state_ptr, b"ELECTRICITY:FACILITY")
    print(f"Direct getMeterHandle(b'ELECTRICITY:FACILITY'): {h_direct_upper}")
    
    # Test PMV resolution with correct key
    h_pmv_correct = exchange.get_variable_handle(state_ptr, "Zone Thermal Comfort Fanger Model PMV", "SPACE1-1 PEOPLE 1")
    print(f"PMV handle (key='SPACE1-1 PEOPLE 1'): {h_pmv_correct}")
    
    # Test Electricity variable resolution
    h_elec_var = exchange.get_variable_handle(state_ptr, "Facility Total Purchased Electricity Energy", "WHOLE BUILDING")
    print(f"Electricity variable handle (Facility Total Purchased Electricity Energy): {h_elec_var}")
    
    runner_api.runtime.stop_simulation(state_ptr)

def main():
    idf_path = os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_test_meter")
    
    global runner
    runner = EnergyPlusRunner(output_dir)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        callback_function
    )
    runner.run(idf_path, epw_path)

if __name__ == "__main__":
    main()
