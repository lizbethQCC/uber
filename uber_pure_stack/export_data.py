import sqlite3
import pandas as pd
import os

def export_data(tables_dict, db_path="data/uber_pure.db"):
    """
    Exports the transformed Uber tables into a SQLite database.
    """
    print(f"Exporting Uber tables to SQLite database at {db_path}...")
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    try:
        for table_name, df in tables_dict.items():
            print(f"Writing table '{table_name}' with {len(df)} rows...")
            df.to_sql(table_name, conn, if_exists='replace', index=False)
        print("All tables exported successfully.")
    except Exception as e:
        print(f"Error exporting tables: {e}")
        raise e
    finally:
        conn.close()

if __name__ == "__main__":
    from load_data import load_data
    from transform_data import transform_data
    
    # Load and transform raw data
    df = load_data("data/uber_data.csv")
    transformed = transform_data(df)
    export_data(transformed)
