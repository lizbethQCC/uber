import os
import time
import json
import sqlite3
import threading
from queue import Queue, Empty
from flask import Flask, render_template, jsonify, Response, request

# Import our custom pipeline modules
from uber_pure_stack.load_data import load_data
from uber_pure_stack.transform_data import transform_data
from uber_pure_stack.export_data import export_data
from uber_api_stack.api_simulator import UberAPISimulator
from uber_api_stack.realtime_ingestion import ingest_live_ride, create_uber_star_schema_tables

app = Flask(__name__)

# Global state
simulation_active = False
simulation_thread = None
simulation_speed = 1.0 # seconds delay between rides
selected_country = "US" # active country code for simulation
sse_queues = [] # List of queues for active SSE connections
db_path = "data/uber_pure.db"

# Ensure data directory exists
os.makedirs("data", exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/etl-status', methods=['GET'])
def etl_status():
    """Checks if the data warehouse tables exist and count rows."""
    if not os.path.exists(db_path):
        return jsonify({"status": "uninitialized", "message": "No database found. Please run the ETL."})
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='uber_rides_fact'")
        if not cursor.fetchone():
            return jsonify({"status": "uninitialized", "message": "Star schema tables not created."})
            
        cursor.execute("SELECT COUNT(*) FROM uber_rides_fact")
        fact_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'")
        table_count = cursor.fetchone()[0]
        
        return jsonify({
            "status": "ready",
            "message": f"Uber Data Warehouse active with {table_count} tables.",
            "total_rides": fact_count
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})
    finally:
        conn.close()

@app.route('/api/run-etl', methods=['POST'])
def run_etl():
    """Triggers the full batch ETL pipeline (Project 1 with pure Uber models)."""
    logs = []
    
    def log(msg):
        logs.append(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}")
        print(f"ETL: {msg}")

    try:
        log("Phase 1: Loading raw dataset...")
        df = load_data()
        log(f"Phase 1 complete. Raw dataset shape: {df.shape}")

        log("Phase 2: Transforming data into 100% Uber star schema...")
        transformed = transform_data(df)
        log("Phase 2 complete. Dimension and Fact tables created.")

        log("Phase 3: Exporting data to local SQLite Data Warehouse (data/uber_pure.db)...")
        export_data(transformed, db_path)
        log("Phase 3 complete. SQLite Tables populated.")

        log("Phase 4: Running BigQuery analytics query simulation (flattening tables for dashboard)...")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Drop if exists
        cursor.execute("DROP TABLE IF EXISTS tbl_uber_analytics")
        
        # Recreate flattened table for analytics dashboard
        cursor.execute("""
            CREATE TABLE tbl_uber_analytics AS
            SELECT 
                f.ride_id,
                f.uber_service_type,
                d.pickup_time,
                d.dropoff_time,
                p.passenger_count,
                t.trip_distance_miles,
                r.uber_category_name,
                pick.pickup_latitude,
                pick.pickup_longitude,
                drop.dropoff_latitude,
                drop.dropoff_longitude,
                pay.payment_method_name,
                f.base_fare,
                f.extra,
                f.mta_tax,
                f.driver_tip,
                f.tolls_amount,
                f.surcharge,
                f.total_amount
            FROM uber_rides_fact f
            JOIN uber_datetime_dim d ON f.datetime_id = d.datetime_id
            JOIN uber_passenger_count_dim p ON p.passenger_count_id = f.passenger_count_id  
            JOIN uber_trip_distance_dim t ON t.trip_distance_id = f.trip_distance_id  
            JOIN uber_category_dim r ON r.category_id = f.category_id  
            JOIN uber_pickup_location_dim pick ON pick.pickup_location_id = f.pickup_location_id
            JOIN uber_dropoff_location_dim drop ON drop.dropoff_location_id = f.dropoff_location_id
            JOIN uber_payment_method_dim pay ON pay.payment_method_id = f.payment_method_id
        """)
        conn.commit()
        log("Analytical table tbl_uber_analytics created successfully.")
        
        cursor.execute("SELECT COUNT(*) FROM tbl_uber_analytics")
        row_count = cursor.fetchone()[0]
        log(f"ETL completed successfully! Total records in warehouse: {row_count}")
        conn.close()

        return jsonify({
            "success": True,
            "logs": logs,
            "total_rides": row_count
        })
        
    except Exception as e:
        log(f"ETL failed: {str(e)}")
        return jsonify({
            "success": False,
            "logs": logs,
            "error": str(e)
        }), 500

@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    """Queries aggregated metrics from the flattened analytical table (Looker Studio Simulation)."""
    if not os.path.exists(db_path):
        return jsonify({"error": "No database found. Run ETL first."}), 400
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if tbl_uber_analytics exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tbl_uber_analytics'")
        if not cursor.fetchone():
            return jsonify({"error": "Analytical tables not loaded. Run ETL."}), 400
            
        # 1. KPI Metrics
        cursor.execute("""
            SELECT 
                COUNT(*) as total_trips,
                IFNULL(SUM(total_amount), 0) as total_revenue,
                IFNULL(SUM(trip_distance_miles), 0) as total_distance,
                IFNULL(AVG(driver_tip), 0) as avg_tip,
                IFNULL(AVG(base_fare), 0) as avg_fare
            FROM tbl_uber_analytics
        """)
        kpis = cursor.fetchone()
        
        # 2. Trips by hour (Peak hours)
        cursor.execute("""
            SELECT 
                strftime('%H', pickup_time) as hour,
                COUNT(*) as count
            FROM tbl_uber_analytics 
            GROUP BY hour 
            ORDER BY hour
        """)
        hourly_data = [{"hour": row[0], "count": row[1]} for row in cursor.fetchall()]
        
        # 3. Trips by Payment Method
        cursor.execute("""
            SELECT payment_method_name, COUNT(*) as count 
            FROM tbl_uber_analytics 
            GROUP BY payment_method_name
        """)
        payment_data = [{"name": row[0], "count": row[1]} for row in cursor.fetchall()]

        # 4. Trips by Uber Category
        cursor.execute("""
            SELECT uber_category_name, COUNT(*) as count 
            FROM tbl_uber_analytics 
            GROUP BY uber_category_name
        """)
        category_data = [{"name": row[0], "count": row[1]} for row in cursor.fetchall()]

        # 5. Spatial Sample (limit to 400 records for mapping to prevent browser lag)
        cursor.execute("""
            SELECT pickup_latitude, pickup_longitude, dropoff_latitude, dropoff_longitude, total_amount, trip_distance_miles
            FROM tbl_uber_analytics 
            WHERE pickup_latitude != 0 AND pickup_longitude != 0
            ORDER BY RANDOM() 
            LIMIT 400
        """)
        spatial_data = [{
            "pick_lat": row[0], "pick_lng": row[1],
            "drop_lat": row[2], "drop_lng": row[3],
            "amount": row[4], "distance": row[5]
        } for row in cursor.fetchall()]

        return jsonify({
            "kpis": {
                "total_trips": kpis[0],
                "total_revenue": round(kpis[1], 2),
                "total_distance": round(kpis[2], 2),
                "avg_tip": round(kpis[3], 2),
                "avg_fare": round(kpis[4], 2)
            },
            "hourly": hourly_data,
            "payment": payment_data,
            "category": category_data,
            "spatial": spatial_data
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        conn.close()

# --- Project 2: Real-time Ingestion Stream ---

def run_api_simulation():
    """Background worker generating and ingesting live rides."""
    global simulation_active, simulation_speed, selected_country
    simulator = UberAPISimulator()
    
    # Ensure tables are set up
    conn = sqlite3.connect(db_path)
    create_uber_star_schema_tables(conn)
    conn.close()
    
    print("Uber Pure API Simulation Thread Started.")
    while simulation_active:
        try:
            # 1. Generate live ride
            raw_ride = simulator.generate_single_ride(selected_country)
            
            # 2. Ingest into Star Schema via Real-time Ingestion script
            processed_ride = ingest_live_ride(raw_ride, db_path)
            
            # 3. Broadcast to all active SSE clients
            payload = json.dumps(processed_ride)
            for queue in list(sse_queues):
                queue.put(payload)
                
        except Exception as e:
            print(f"Error in simulation loop: {e}")
            
        time.sleep(simulation_speed)
    print("Uber Pure API Simulation Thread Stopped.")

@app.route('/api/simulation/start', methods=['POST'])
def start_simulation():
    global simulation_active, simulation_thread, simulation_speed, selected_country
    if simulation_active:
        return jsonify({"status": "running", "message": "Simulation is already active."})
        
    data = request.json or {}
    simulation_speed = float(data.get('speed', 1.0))
    selected_country = str(data.get('country', 'US'))
    
    simulation_active = True
    simulation_thread = threading.Thread(target=run_api_simulation, daemon=True)
    simulation_thread.start()
    
    return jsonify({"status": "started", "message": "Real-time Pure Uber API simulator started."})

@app.route('/api/simulation/stop', methods=['POST'])
def stop_simulation():
    global simulation_active
    if not simulation_active:
        return jsonify({"status": "stopped", "message": "Simulation is not running."})
        
    simulation_active = False
    return jsonify({"status": "stopped", "message": "Real-time Pure Uber API simulator stopping..."})

@app.route('/api/simulation/speed', methods=['POST'])
def set_speed():
    global simulation_speed
    data = request.json or {}
    speed = float(data.get('speed', 1.0))
    simulation_speed = max(0.1, min(10.0, speed))
    return jsonify({"status": "success", "speed": simulation_speed})

@app.route('/api/live-stream')
def live_stream():
    """SSE Route streaming live-ingested Uber rides to the browser."""
    def event_stream():
        q = Queue()
        sse_queues.append(q)
        print(f"SSE Client Connected. Total clients: {len(sse_queues)}")
        
        try:
            yield f"data: {json.dumps({'message': 'Connected to Pure Uber Live API Stream'})}\n\n"
            
            while True:
                try:
                    data = q.get(timeout=30)
                    yield f"data: {data}\n\n"
                except Empty:
                    yield ": ping\n\n"
        except GeneratorExit:
            pass
        finally:
            sse_queues.remove(q)
            print(f"SSE Client Disconnected. Total clients: {len(sse_queues)}")
            
    return Response(event_stream(), mimetype="text/event-stream")

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
