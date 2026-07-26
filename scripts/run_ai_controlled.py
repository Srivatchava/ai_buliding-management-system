import sys
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.ep_runner import EnergyPlusRunner
from src.orchestrator import Orchestrator

def main():
    idf_path = os.path.abspath("models/patched_baseline.idf") if os.path.exists("models/patched_baseline.idf") else os.path.abspath("models/baseline.idf")
    epw_path = os.path.abspath("models/Chicago.epw")
    output_dir = os.path.abspath("outputs/out_ai")
    
    print("=== Running AI-Controlled EnergyPlus Simulation ===")
    print(f"IDF: {idf_path}")
    print(f"EPW: {epw_path}")
    print(f"Output Directory: {output_dir}")
    
    # Initialize the simulation runner
    runner = EnergyPlusRunner(output_dir)
    
    # Initialize the orchestrator
    orchestrator = Orchestrator(runner, db_path="runs.db")
    
    # Register the control callback (fires every system timestep, triggers LLM hourly)
    runner.register_callback(
        "callback_begin_system_timestep_before_predictor",
        orchestrator.run_callback
    )
    
    # Start the simulation run
    exit_code = runner.run(idf_path, epw_path)
    
    if exit_code == 0:
        print("AI-controlled run completed successfully!")
    else:
        print(f"AI-controlled run failed with exit code: {exit_code}")
        sys.exit(exit_code)

if __name__ == "__main__":
    main()
