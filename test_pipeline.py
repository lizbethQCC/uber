import sqlite3
import os

def test_pure_uber_db(db_path="data/uber_pure.db"):
    """
    Test suite to verify the pure Uber database schema and integrity.
    """
    assert os.path.exists(db_path), f"Database file {db_path} does not exist!"
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Verify all expected tables exist
    expected_tables = {
        "uber_datetime_dim",
        "uber_passenger_count_dim",
        "uber_trip_distance_dim",
        "uber_category_dim",
        "uber_pickup_location_dim",
        "uber_dropoff_location_dim",
        "uber_payment_method_dim",
        "uber_rides_fact"
    }
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = {row[0] for row in cursor.fetchall()}
    
    print("Found tables in DB:", tables)
    for table in expected_tables:
        assert table in tables, f"Expected table '{table}' missing from database!"
    
    # 2. Check schema of fact table (make sure no taxi names like VendorID or fare_amount exist)
    cursor.execute("PRAGMA table_info(uber_rides_fact);")
    columns = {row[1] for row in cursor.fetchall()}
    print("Columns in uber_rides_fact:", columns)
    
    # Asserting pure Uber column names
    assert "uber_service_type" in columns
    assert "base_fare" in columns
    assert "driver_tip" in columns
    assert "surcharge" in columns
    assert "total_amount" in columns
    
    # Asserting no taxi column names
    assert "VendorID" not in columns
    assert "fare_amount" not in columns
    assert "tip_amount" not in columns
    assert "tpep_pickup_datetime" not in columns
    
    # 3. Test a realistic join query to compute analytics
    query = """
    SELECT 
        f.uber_service_type,
        count(f.ride_id) as total_rides,
        avg(f.base_fare) as avg_base_fare,
        avg(f.driver_tip) as avg_tip,
        avg(d.trip_distance_miles) as avg_distance
    FROM uber_rides_fact f
    JOIN uber_trip_distance_dim d ON f.trip_distance_id = d.trip_distance_id
    GROUP BY f.uber_service_type;
    """
    cursor.execute(query)
    results = cursor.fetchall()
    
    print("\n--- Analytics Query Results ---")
    for row in results:
        print(f"Service: {row[0]} | Rides: {row[1]} | Avg Fare: ${row[2]:.2f} | Avg Tip: ${row[3]:.2f} | Avg Dist: {row[4]:.2f} miles")
        assert row[1] > 0, "No rides found!"
        assert row[2] > 0, "Average fare should be positive!"
    
    conn.close()
    print("\nAll pipeline database tests passed successfully!")

if __name__ == "__main__":
    test_pure_uber_db()
