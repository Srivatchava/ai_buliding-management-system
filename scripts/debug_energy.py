import sqlite3
import pandas as pd
import os

def main():
    db_path = "outputs/out_baseline/eplusout.sql" if os.path.exists("outputs/out_baseline/eplusout.sql") else "out_baseline/eplusout.sql"
    conn = sqlite3.connect(db_path)
    
    # 1. Print a sample of Facility Total Purchased Electricity Energy
    query = """
        SELECT t.Month, t.Day, t.Hour, t.Interval, rd.Value
        FROM ReportData rd
        JOIN ReportDataDictionary rdd ON rd.ReportDataDictionaryIndex = rdd.ReportDataDictionaryIndex
        JOIN Time t ON rd.TimeIndex = t.TimeIndex
        WHERE UPPER(rdd.Name) = 'FACILITY TOTAL PURCHASED ELECTRICITY ENERGY'
          AND UPPER(rdd.KeyValue) = 'WHOLE BUILDING'
          AND t.WarmupFlag = 0
    """
    df = pd.read_sql_query(query, conn)
    print("=== Facility Total Purchased Electricity Energy (Baseline) ===")
    print(df.head(10))
    print(df.tail(10))
    
    # 2. Check if the values are cumulative or interval-based
    # If they are interval-based, they represents energy in Joules consumed during that hour/timestep.
    # In that case, we should SUM them, not subtract them!
    
    # 3. Print a sample of Electricity:Facility meter
    query_meter = """
        SELECT t.Month, t.Day, t.Hour, t.Interval, rd.Value
        FROM ReportData rd
        JOIN ReportDataDictionary rdd ON rd.ReportDataDictionaryIndex = rdd.ReportDataDictionaryIndex
        JOIN Time t ON rd.TimeIndex = t.TimeIndex
        WHERE UPPER(rdd.Name) = 'ELECTRICITY:FACILITY'
          AND t.WarmupFlag = 0
    """
    df_meter = pd.read_sql_query(query_meter, conn)
    print("\n=== Electricity:Facility Meter (Baseline) ===")
    print(df_meter.head(10))
    print(df_meter.tail(10))
    
    conn.close()

if __name__ == "__main__":
    main()
