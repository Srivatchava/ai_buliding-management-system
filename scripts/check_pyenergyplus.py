import sys
import os

# Define the EnergyPlus install path
EP_PATH = r"C:\Users\sriva\EnergyPlusV26-1-0"

# Inject into sys.path so python can find the pyenergyplus folder
if EP_PATH not in sys.path:
    sys.path.insert(0, EP_PATH)

try:
    from pyenergyplus.api import EnergyPlusAPI
    print("Successfully imported pyenergyplus.api!")
    
    # Initialize the API
    api = EnergyPlusAPI()
    print(f"EnergyPlus API instantiated successfully. API Version: {api.api_version()}")
    sys.exit(0)
except Exception as e:
    print(f"FAILED to load pyenergyplus: {e}")
    sys.exit(1)
