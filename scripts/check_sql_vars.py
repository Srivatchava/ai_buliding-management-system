import sqlite3
import os

def main():
    db_path = "outputs/out_baseline/eplusout.sql" if os.path.exists("outputs/out_baseline/eplusout.sql") else "out_baseline/eplusout.sql"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT Name, KeyValue FROM ReportDataDictionary")
    rows = cursor.fetchall()
    
    print("=== SQL Variables and Record Counts ===")
    cursor.execute("""
        SELECT rdd.Name, rdd.KeyValue, COUNT(rd.Value)
        FROM ReportData rd
        JOIN ReportDataDictionary rdd ON rd.ReportDataDictionaryIndex = rdd.ReportDataDictionaryIndex
        GROUP BY rdd.Name, rdd.KeyValue
    """)
    for row in cursor.fetchall():
        print(f"Name: '{row[0]}', Key: '{row[1]}', Count: {row[2]}")
            
    conn.close()

if __name__ == "__main__":
    main()
