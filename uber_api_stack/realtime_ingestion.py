import sqlite3
from datetime import datetime

def ingest_live_ride(ride, db_path="data/uber_pure.db"):
    """
    Ingests a single raw ride record from the simulated API,
    transforms it on-the-fly, and inserts it into the pure Uber star schema in SQLite.
    Returns the transformed tables' rows for dashboard notification.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # 1. Verify if tables exist. If they don't, create them.
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='uber_rides_fact'")
        table_exists = cursor.fetchone()
        
        if not table_exists:
            create_uber_star_schema_tables(conn)
            
        def get_next_id(table_name, id_column):
            cursor.execute(f"SELECT IFNULL(MAX({id_column}), -1) + 1 FROM {table_name}")
            return cursor.fetchone()[0]
            
        next_id = get_next_id("uber_rides_fact", "ride_id")
        
        # 2. Extract and transform Datetime Dimension
        pickup_dt = datetime.strptime(ride['pickup_time'], "%Y-%m-%d %H:%M:%S")
        dropoff_dt = datetime.strptime(ride['dropoff_time'], "%Y-%m-%d %H:%M:%S")
        
        datetime_row = (
            next_id,
            ride['pickup_time'],
            pickup_dt.hour,
            pickup_dt.day,
            pickup_dt.month,
            pickup_dt.year,
            pickup_dt.weekday(),
            ride['dropoff_time'],
            dropoff_dt.hour,
            dropoff_dt.day,
            dropoff_dt.month,
            dropoff_dt.year,
            dropoff_dt.weekday()
        )
        
        cursor.execute("""
            INSERT INTO uber_datetime_dim (
                datetime_id, pickup_time, pick_hour, pick_day, pick_month, pick_year, pick_weekday,
                dropoff_time, drop_hour, drop_day, drop_month, drop_year, drop_weekday
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, datetime_row)
        
        # 3. Passenger Count Dimension
        cursor.execute("INSERT INTO uber_passenger_count_dim (passenger_count_id, passenger_count) VALUES (?, ?)", 
                       (next_id, ride['passenger_count']))
        
        # 4. Trip Distance Dimension
        cursor.execute("INSERT INTO uber_trip_distance_dim (trip_distance_id, trip_distance_miles) VALUES (?, ?)", 
                       (next_id, ride['trip_distance_miles']))
        
        # 5. Uber Category Dimension
        # Map back some integer ratecode or just store dummy
        rate_code_map_reverse = {
            'UberX (Standard)': 1,
            'Uber Airport (JFK)': 2,
            'Uber Airport (Newark)': 3,
            'Uber Out of Town': 4,
            'Uber VIP (Negotiated)': 5,
            'Uber Share (Group)': 6
        }
        ratecode_id = rate_code_map_reverse.get(ride['uber_category_name'], 1)
        cursor.execute("INSERT INTO uber_category_dim (category_id, RatecodeID, uber_category_name) VALUES (?, ?, ?)", 
                       (next_id, ratecode_id, ride['uber_category_name']))
        
        # 6. Pickup Location Dimension
        cursor.execute("INSERT INTO uber_pickup_location_dim (pickup_location_id, pickup_latitude, pickup_longitude) VALUES (?, ?, ?)", 
                       (next_id, ride['pickup_latitude'], ride['pickup_longitude']))
                       
        # 7. Dropoff Location Dimension
        cursor.execute("INSERT INTO uber_dropoff_location_dim (dropoff_location_id, dropoff_latitude, dropoff_longitude) VALUES (?, ?, ?)", 
                       (next_id, ride['dropoff_latitude'], ride['dropoff_longitude']))
                       
        # 8. Payment Method Dimension
        payment_type_map_reverse = {
            'Credit Card': 1,
            'Uber Cash (Wallet)': 2,
            'PayPal': 3,
            'Promo Discount': 4,
            'Unknown': 5,
            'Voided Trip': 6
        }
        pay_type_id = payment_type_map_reverse.get(ride['payment_method_name'], 1)
        cursor.execute("INSERT INTO uber_payment_method_dim (payment_method_id, payment_type, payment_method_name) VALUES (?, ?, ?)", 
                       (next_id, pay_type_id, ride['payment_method_name']))
                       
        # 9. Fact Table Insertion
        fact_row = (
            next_id,
            ride['uber_service_type'],
            next_id, # datetime_id
            next_id, # passenger_count_id
            next_id, # trip_distance_id
            next_id, # category_id
            ride['store_and_fwd_flag'],
            next_id, # pickup_location_id
            next_id, # dropoff_location_id
            next_id, # payment_method_id
            ride['base_fare'],
            ride['extra'],
            ride['mta_tax'],
            ride['driver_tip'],
            ride['tolls_amount'],
            ride['surcharge'],
            ride['total_amount']
        )
        
        cursor.execute("""
            INSERT INTO uber_rides_fact (
                ride_id, uber_service_type, datetime_id, passenger_count_id, trip_distance_id, category_id,
                store_and_fwd_flag, pickup_location_id, dropoff_location_id, payment_method_id,
                base_fare, extra, mta_tax, driver_tip, tolls_amount, surcharge, total_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, fact_row)
        
        conn.commit()
        print(f"Uber Pure Real-Time Ingestion: Ingested ride ID {next_id} successfully.")
        
        return {
            "ride_id": next_id,
            "uber_service_type": ride['uber_service_type'],
            "pickup_time": ride['pickup_time'],
            "dropoff_time": ride['dropoff_time'],
            "passenger_count": ride['passenger_count'],
            "trip_distance_miles": ride['trip_distance_miles'],
            "uber_category_name": ride['uber_category_name'],
            "pickup_latitude": ride['pickup_latitude'],
            "pickup_longitude": ride['pickup_longitude'],
            "dropoff_latitude": ride['dropoff_latitude'],
            "dropoff_longitude": ride['dropoff_longitude'],
            "payment_method_name": ride['payment_method_name'],
            "base_fare": ride['base_fare'],
            "driver_tip": ride['driver_tip'],
            "total_amount": ride['total_amount'],
            "country": ride.get('country', 'US'),
            "currency": ride.get('currency', '$'),
            "city": ride.get('city', 'New York')
        }
        
    except Exception as e:
        conn.rollback()
        print(f"Uber Pure Real-Time Ingestion Error: Failed to ingest ride: {e}")
        raise e
    finally:
        conn.close()

def create_uber_star_schema_tables(conn):
    """
    Creates the necessary tables in SQLite database matching the Uber dimensional model.
    """
    cursor = conn.cursor()
    print("Initializing SQLite schemas for Uber star model...")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_datetime_dim (
        datetime_id INTEGER PRIMARY KEY,
        pickup_time TEXT,
        pick_hour INTEGER,
        pick_day INTEGER,
        pick_month INTEGER,
        pick_year INTEGER,
        pick_weekday INTEGER,
        dropoff_time TEXT,
        drop_hour INTEGER,
        drop_day INTEGER,
        drop_month INTEGER,
        drop_year INTEGER,
        drop_weekday INTEGER
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_passenger_count_dim (
        passenger_count_id INTEGER PRIMARY KEY,
        passenger_count INTEGER
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_trip_distance_dim (
        trip_distance_id INTEGER PRIMARY KEY,
        trip_distance_miles REAL
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_category_dim (
        category_id INTEGER PRIMARY KEY,
        RatecodeID INTEGER,
        uber_category_name TEXT
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_pickup_location_dim (
        pickup_location_id INTEGER PRIMARY KEY,
        pickup_latitude REAL,
        pickup_longitude REAL
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_dropoff_location_dim (
        dropoff_location_id INTEGER PRIMARY KEY,
        dropoff_latitude REAL,
        dropoff_longitude REAL
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_payment_method_dim (
        payment_method_id INTEGER PRIMARY KEY,
        payment_type INTEGER,
        payment_method_name TEXT
    )""")
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uber_rides_fact (
        ride_id INTEGER PRIMARY KEY,
        uber_service_type TEXT,
        datetime_id INTEGER,
        passenger_count_id INTEGER,
        trip_distance_id INTEGER,
        category_id INTEGER,
        store_and_fwd_flag TEXT,
        pickup_location_id INTEGER,
        dropoff_location_id INTEGER,
        payment_method_id INTEGER,
        base_fare REAL,
        extra REAL,
        mta_tax REAL,
        driver_tip REAL,
        tolls_amount REAL,
        surcharge REAL,
        total_amount REAL
    )""")
    
    conn.commit()
    print("Uber database tables initialized successfully.")
