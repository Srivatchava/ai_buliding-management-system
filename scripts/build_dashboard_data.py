import sqlite3
import pandas as pd
import json
import os

def query_variable_timeseries(sql_db_path, variable_name, key_value):
    """
    Extracts timeseries values for a specific output variable and key from an EnergyPlus SQL file.
    """
    if not os.path.exists(sql_db_path):
        return pd.DataFrame()
        
    conn = sqlite3.connect(sql_db_path)
    query = """
        SELECT t.Month, t.Day, t.Hour, t.Interval AS Minute, rd.Value
        FROM ReportData rd
        JOIN ReportDataDictionary rdd ON rd.ReportDataDictionaryIndex = rdd.ReportDataDictionaryIndex
        JOIN Time t ON rd.TimeIndex = t.TimeIndex
        WHERE UPPER(rdd.Name) = ? AND UPPER(rdd.KeyValue) = ? AND t.WarmupFlag = 0
        ORDER BY t.Month, t.Day, t.Hour, t.Interval
    """
    df = pd.read_sql_query(query, conn, params=(variable_name.upper(), key_value.upper()))
    conn.close()
    return df

def get_total_electricity(sql_db_path):
    """
    Calculates total electricity consumed in kWh from the SQL file.
    """
    if not os.path.exists(sql_db_path):
        return 0.0
        
    df = query_variable_timeseries(sql_db_path, "Facility Total Purchased Electricity Energy", "WHOLE BUILDING")
    if df.empty:
        # Fallback to summing up hourly values if available
        return 0.0
        
    # Energy values are hourly interval consumption in Joules. Sum them up to get total Joules.
    total_joules = df["Value"].sum()
    total_kwh = total_joules / 3600000.0
    return total_kwh

def main():
    baseline_sql = "outputs/out_baseline/eplusout.sql" if os.path.exists("outputs/out_baseline/eplusout.sql") else "out_baseline/eplusout.sql"
    ai_sql = "outputs/out_ai/eplusout.sql" if os.path.exists("outputs/out_ai/eplusout.sql") else "out_ai/eplusout.sql"
    runs_db = "runs.db"
    
    print("=== Extracting Simulation Comparison Data ===")
    
    # 1. Total Electricity Consumption
    kwh_baseline = get_total_electricity(baseline_sql)
    kwh_ai = get_total_electricity(ai_sql)
    
    print(f"Baseline Electricity: {kwh_baseline:.4f} kWh")
    print(f"AI-Controlled Electricity: {kwh_ai:.4f} kWh")
    if kwh_baseline > 0:
        savings = (kwh_baseline - kwh_ai) / kwh_baseline * 100
        print(f"Energy Savings: {savings:.2f}%")
    else:
        savings = 0.0
        
    # 2. Zone Timeseries Extraction
    zones = ["SPACE1-1", "SPACE2-1", "SPACE3-1", "SPACE4-1", "SPACE5-1"]
    
    timeseries_data = []
    
    for zone in zones:
        print(f"Extracting timeseries for {zone}...")
        # Baseline temperatures and comfort
        df_temp_base = query_variable_timeseries(baseline_sql, "Zone Air Temperature", zone)
        # In baseline, comfort might not be calculated unless Fanger is enabled.
        # But we enabled Fanger for baseline IDF as well when we ran patch_idf.py! So both have it.
        df_pmv_base = query_variable_timeseries(baseline_sql, "Zone Thermal Comfort Fanger Model PMV", f"{zone} PEOPLE 1")
        
        # AI temperatures and comfort
        df_temp_ai = query_variable_timeseries(ai_sql, "Zone Air Temperature", zone)
        df_pmv_ai = query_variable_timeseries(ai_sql, "Zone Thermal Comfort Fanger Model PMV", f"{zone} PEOPLE 1")
        
        # Check alignment and merge
        if not df_temp_base.empty and not df_temp_ai.empty:
            for i in range(min(len(df_temp_base), len(df_temp_ai))):
                row_base = df_temp_base.iloc[i]
                row_ai = df_temp_ai.iloc[i]
                
                # Fetch PMV values if available
                pmv_base = df_pmv_base.iloc[i]["Value"] if i < len(df_pmv_base) else 0.0
                pmv_ai = df_pmv_ai.iloc[i]["Value"] if i < len(df_pmv_ai) else 0.0
                
                timeseries_data.append({
                    "month": int(row_base["Month"]),
                    "day": int(row_base["Day"]),
                    "hour": int(row_base["Hour"]),
                    "minute": int(row_base["Minute"]),
                    "zone": zone,
                    "baseline_temp": float(row_base["Value"]),
                    "baseline_pmv": float(pmv_base),
                    "ai_temp": float(row_ai["Value"]),
                    "ai_pmv": float(pmv_ai),
                })
                
    # 3. Load Decision Logs from runs.db
    decisions_list = []
    if os.path.exists(runs_db):
        conn = sqlite3.connect(runs_db)
        try:
            df_dec = pd.read_sql_query("SELECT * FROM decisions ORDER BY id", conn)
            decisions_list = df_dec.to_dict(orient="records")
            print(f"Extracted {len(decisions_list)} decision log records from runs.db")
        except Exception as e:
            print(f"No decisions table found or error: {e}")
        finally:
            conn.close()
            
    # Calculate comfort compliance rates (PMV within [-0.5, 0.5])
    df_ts = pd.DataFrame(timeseries_data)
    compliance_baseline = 0.0
    compliance_ai = 0.0
    
    if not df_ts.empty:
        total_steps = len(df_ts)
        in_band_base = len(df_ts[(df_ts["baseline_pmv"] >= -0.5) & (df_ts["baseline_pmv"] <= 0.5)])
        in_band_ai = len(df_ts[(df_ts["ai_pmv"] >= -0.5) & (df_ts["ai_pmv"] <= 0.5)])
        compliance_baseline = (in_band_base / total_steps) * 100
        compliance_ai = (in_band_ai / total_steps) * 100
        print(f"Comfort Compliance (PMV in [-0.5, 0.5]):")
        print(f"  Baseline: {compliance_baseline:.2f}%")
        print(f"  AI-Controlled: {compliance_ai:.2f}%")

    # Calculate Carbon Footprint (kg CO2) using grid intensity (0.42 kg CO2 / kWh)
    co2_baseline = kwh_baseline * 0.42
    co2_ai = kwh_ai * 0.42
    co2_saved_kg = (kwh_baseline - kwh_ai) * 0.42

    # Save to aggregated JSON file
    summary_data = {
        "kwh_baseline": kwh_baseline,
        "kwh_ai": kwh_ai,
        "savings_pct": savings,
        "co2_baseline": co2_baseline,
        "co2_ai": co2_ai,
        "co2_saved_kg": co2_saved_kg,
        "compliance_baseline": compliance_baseline,
        "compliance_ai": compliance_ai,
        "timeseries": timeseries_data,
        "decisions": decisions_list
    }
    
    with open("dashboard_data.json", "w") as f:
        json.dump(summary_data, f, indent=2)
    print(f"Carbon Footprint: Baseline={co2_baseline:.2f} kg CO2 | AI-Controlled={co2_ai:.2f} kg CO2 | Saved={co2_saved_kg:.2f} kg CO2")
    print("Saved comparison summary to dashboard_data.json")

if __name__ == "__main__":
    main()
