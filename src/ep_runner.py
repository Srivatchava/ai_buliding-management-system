import sys
import os
import shutil

# Make sure EnergyPlus installation directory is in python path
EP_PATH = r"C:\Users\sriva\EnergyPlusV26-1-0"
if EP_PATH not in sys.path:
    sys.path.insert(0, EP_PATH)

from pyenergyplus.api import EnergyPlusAPI

class EnergyPlusRunner:
    """
    Wraps the EnergyPlus Python API execution, providing state initialization,
    callback registration, and clean-up.
    """
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        self.api = EnergyPlusAPI()
        self.state = None
        self.callbacks = []
        
        # Prepare output directory
        if os.path.exists(output_dir):
            shutil.rmtree(output_dir)
        os.makedirs(output_dir, exist_ok=True)

    def register_callback(self, hook_name: str, callback_fn):
        """
        Registers a callback with the EnergyPlus runtime.
        hook_name should match a callback registration method on api.runtime,
        e.g., 'callback_begin_system_timestep_before_predictor'
        """
        self.callbacks.append((hook_name, callback_fn))

    def run(self, idf_path: str, epw_path: str) -> int:
        """
        Runs the EnergyPlus simulation.
        """
        print(f"Initializing simulation state for {idf_path}...")
        self.state = self.api.state_manager.new_state()
        
        # Disable default console printing if we want to log selectively
        self.api.runtime.set_console_output_status(self.state, False)
        
        # Register any callbacks that have been queued
        for hook_name, callback_fn in self.callbacks:
            registration_method = getattr(self.api.runtime, hook_name, None)
            if registration_method:
                print(f"Registering callback on {hook_name}...")
                registration_method(self.state, callback_fn)
            else:
                print(f"WARNING: Hook {hook_name} not found on api.runtime")

        # Set up command line arguments
        cmd_args = [
            '-d', self.output_dir,
            '-w', epw_path,
            idf_path
        ]
        
        print(f"Starting EnergyPlus simulation run in {self.output_dir}...")
        try:
            exit_code = self.api.runtime.run_energyplus(self.state, cmd_args)
            print(f"EnergyPlus simulation completed. Exit code: {exit_code}")
            return exit_code
        except Exception as e:
            print(f"Exception during EnergyPlus run: {e}")
            raise e
        finally:
            if self.state:
                print("Cleaning up simulation state...")
                self.api.state_manager.delete_state(self.state)
                self.state = None
