import sys
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.ep_runner import EnergyPlusRunner

count = 0

def callback_function(state_ptr):
    global count
    runner_api = runner.api
    exchange = runner_api.exchange
    
    if not exchange.api_data_fully_ready(state_ptr):
        return
        
    warmup = exchange.warmup_flag(state_ptr)
    month = exchange.month(state_ptr)
    day = exchange.day_of_month(state_ptr)
    hour = exchange.hour(state_ptr)
    minutes = exchange.minutes(state_ptr)
    
    print(f"Callback {count}: Month={month}, Day={day}, Hour={hour}, Min={minutes}, Warmup={warmup}")
    
    count += 1
    if count >= 30:
        runner_api.runtime.stop_simulation(state_ptr)

def main():
    idf_path = os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_test_time")
    
    global runner
    runner = EnergyPlusRunner(output_dir)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        callback_function
    )
    runner.run(idf_path, epw_path)

if __name__ == "__main__":
    main()
