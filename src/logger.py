import sqlite3
import os
import json
from datetime import datetime

class SQLiteLogger:
    """
    Logs hourly simulation state snapshots and LLM setpoint adjustment decisions
    to a SQLite database ('runs.db') for auditing and dashboard rendering.
    """
    def __init__(self, db_path: str = "runs.db"):
        self.db_path = os.path.abspath(db_path)
        self._init_db()

    def _init_db(self):
        """
        Creates the SQLite tables if they do not exist.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Table to log general simulation conditions and decisions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                sim_time TEXT,
                month INTEGER,
                day INTEGER,
                hour INTEGER,
                outdoor_temp REAL,
                cumulative_kwh REAL,
                current_demand_kw REAL,
                cumulative_kg_co2 REAL,
                current_demand_kg_co2 REAL,
                zone_name TEXT,
                zone_temp REAL,
                zone_pmv REAL,
                prev_cooling_sp REAL,
                prev_heating_sp REAL,
                new_cooling_sp REAL,
                new_heating_sp REAL,
                tool_call_json TEXT
            )
        """)
        
        # Backwards compatibility for existing databases without CO2 columns
        try:
            cursor.execute("ALTER TABLE decisions ADD COLUMN cumulative_kg_co2 REAL")
            cursor.execute("ALTER TABLE decisions ADD COLUMN current_demand_kg_co2 REAL")
        except Exception:
            pass
            
        conn.commit()
        conn.close()

    def log_decision(self, sim_time: str, month: int, day: int, hour: int,
                     outdoor_temp: float, cumulative_kwh: float, current_demand_kw: float,
                     zone_name: str, zone_temp: float, zone_pmv: float,
                     prev_cooling_sp: float, prev_heating_sp: float,
                     new_cooling_sp: float, new_heating_sp: float, tool_call_json: str,
                     cumulative_kg_co2: float = 0.0, current_demand_kg_co2: float = 0.0):
        """
        Logs a single zone setpoint decision to the database.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO decisions (
                sim_time, month, day, hour, outdoor_temp, cumulative_kwh, current_demand_kw,
                cumulative_kg_co2, current_demand_kg_co2,
                zone_name, zone_temp, zone_pmv, prev_cooling_sp, prev_heating_sp,
                new_cooling_sp, new_heating_sp, tool_call_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            sim_time, month, day, hour, outdoor_temp, cumulative_kwh, current_demand_kw,
            cumulative_kg_co2, current_demand_kg_co2,
            zone_name, zone_temp, zone_pmv, prev_cooling_sp, prev_heating_sp,
            new_cooling_sp, new_heating_sp, tool_call_json
        ))
        
        conn.commit()
        conn.close()

