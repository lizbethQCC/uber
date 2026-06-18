import os
import random
import time
import pandas as pd
from datetime import datetime, timedelta

class UberAPISimulator:
    """
    Simulates a live API endpoint by streaming native Uber ride records.
    It reads records from the historical dataset and translates them to pure Uber metrics.
    """
    def __init__(self, csv_path="data/uber_data.csv"):
        self.csv_path = csv_path
        self.df = None
        self.load_dataset()
        
    def load_dataset(self):
        if os.path.exists(self.csv_path):
            try:
                print(f"Uber Pure API Simulator: Loading dataset from {self.csv_path}...")
                self.df = pd.read_csv(self.csv_path)
                print(f"Uber Pure API Simulator: Loaded {len(self.df)} records.")
            except Exception as e:
                print(f"Uber Pure API Simulator Error: Could not load local CSV: {e}")
                self.df = None
        else:
            print("Uber Pure API Simulator: Local CSV not found. Real-time stream will use generated mock data.")
            self.df = None

    def generate_single_ride(self, country="US"):
        """
        Generates or selects a single ride record, updating times to the current time,
        shifting coordinates and fares to match the selected country's parameters,
        and outputting pure Uber keys.
        """
        now = datetime.now()
        
        # Country configuration: coordinates offset, currency, and multiplier rate
        country_configs = {
            "US": {"lat_offset": 0.0, "lng_offset": 0.0, "currency": "$", "rate": 1.0, "city": "New York"},
            "ES": {"lat_offset": -0.33, "lng_offset": 70.28, "currency": "€", "rate": 0.92, "city": "Madrid"},
            "MX": {"lat_offset": -21.32, "lng_offset": -25.15, "currency": "MX$", "rate": 17.5, "city": "Ciudad de México"},
            "AR": {"lat_offset": -75.35, "lng_offset": 15.60, "currency": "ARS$", "rate": 900.0, "city": "Buenos Aires"},
            "CO": {"lat_offset": -36.04, "lng_offset": -0.09, "currency": "COP$", "rate": 4000.0, "city": "Bogotá"},
            "BR": {"lat_offset": -64.30, "lng_offset": 27.35, "currency": "R$", "rate": 5.5, "city": "São Paulo"},
            "GB": {"lat_offset": 10.76, "lng_offset": 73.85, "currency": "£", "rate": 0.78, "city": "Londres"},
            "IN": {"lat_offset": -21.67, "lng_offset": 146.86, "currency": "₹", "rate": 83.0, "city": "Mumbai"},
            "DE": {"lat_offset": 11.77, "lng_offset": 87.38, "currency": "€", "rate": 0.92, "city": "Berlín"},
            "JP": {"lat_offset": -5.07, "lng_offset": 213.63, "currency": "¥", "rate": 155.0, "city": "Tokio"},
            "EC": {"lat_offset": -40.93, "lng_offset": -4.49, "currency": "$", "rate": 1.0, "city": "Quito"},
            "PE": {"lat_offset": -52.80, "lng_offset": -3.06, "currency": "S/.", "rate": 3.74, "city": "Lima"}
        }
        
        cfg = country_configs.get(country, country_configs["US"])
        
        category_type = {
            1: 'UberX (Standard)',
            2: 'Uber Airport (JFK)',
            3: 'Uber Airport (Newark)',
            4: 'Uber Out of Town',
            5: 'Uber VIP (Negotiated)',
            6: 'Uber Share (Group)'
        }
        
        payment_method_map = {
            1: 'Credit Card',
            2: 'Uber Cash (Wallet)',
            3: 'PayPal',
            4: 'Promo Discount',
            5: 'Unknown',
            6: 'Voided Trip'
        }
        
        if self.df is not None and len(self.df) > 0:
            # Pick a random record from the dataset
            idx = random.randint(0, len(self.df) - 1)
            row = self.df.iloc[idx]
            
            passenger_count = int(row.get('passenger_count', random.choice([1, 2, 3])))
            trip_distance = float(row.get('trip_distance', round(random.uniform(0.5, 15.0), 2)))
            rate_code_id = int(row.get('RatecodeID', 1))
            vendor_id = int(row.get('VendorID', random.choice([1, 2])))
            payment_type = int(row.get('payment_type', random.choice([1, 2])))
            
            # Map parameters
            uber_service_type = 'UberXL' if vendor_id == 2 else 'UberX'
            uber_category_name = category_type.get(rate_code_id, 'UberX (Standard)')
            payment_method_name = payment_method_map.get(payment_type, 'Credit Card')
            
            base_fare = float(row.get('fare_amount', round(trip_distance * 2.5 + 2.5, 2))) * cfg["rate"]
            extra = float(row.get('extra', 0.5)) * cfg["rate"]
            mta_tax = float(row.get('mta_tax', 0.5)) * cfg["rate"]
            driver_tip = float(row.get('tip_amount', round(base_fare * random.choice([0.1, 0.15, 0.2]), 2) if payment_type == 1 else 0.0))
            tolls_amount = float(row.get('tolls_amount', 0.0)) * cfg["rate"]
            surcharge = float(row.get('improvement_surcharge', 0.3)) * cfg["rate"]
            total_amount = base_fare + extra + mta_tax + driver_tip + tolls_amount + surcharge
            
            duration_minutes = max(2, int(trip_distance * 4 + random.uniform(-2, 5)))
            pickup_time = now - timedelta(minutes=duration_minutes)
            dropoff_time = now
            
            p_lat = float(row.get('pickup_latitude', 40.748817)) + cfg["lat_offset"]
            p_lng = float(row.get('pickup_longitude', -73.985428)) + cfg["lng_offset"]
            d_lat = float(row.get('dropoff_latitude', 40.758912)) + cfg["lat_offset"]
            d_lng = float(row.get('dropoff_longitude', -73.984219)) + cfg["lng_offset"]
            
            ride = {
                "uber_service_type": uber_service_type,
                "pickup_time": pickup_time.strftime("%Y-%m-%d %H:%M:%S"),
                "dropoff_time": dropoff_time.strftime("%Y-%m-%d %H:%M:%S"),
                "passenger_count": passenger_count,
                "trip_distance_miles": trip_distance,
                "uber_category_name": uber_category_name,
                "store_and_fwd_flag": str(row.get('store_and_fwd_flag', 'N')),
                "pickup_longitude": p_lng,
                "pickup_latitude": p_lat,
                "dropoff_longitude": d_lng,
                "dropoff_latitude": d_lat,
                "payment_method_name": payment_method_name,
                "base_fare": round(base_fare, 2),
                "extra": round(extra, 2),
                "mta_tax": round(mta_tax, 2),
                "driver_tip": round(driver_tip, 2),
                "tolls_amount": round(tolls_amount, 2),
                "surcharge": round(surcharge, 2),
                "total_amount": round(total_amount, 2),
                "country": country,
                "currency": cfg["currency"],
                "city": cfg["city"]
            }
        else:
            # Fallback
            trip_distance = round(random.uniform(0.5, 12.0), 2)
            base_fare = round((trip_distance * 3.0 + 2.5) * cfg["rate"], 2)
            driver_tip = round(base_fare * 0.15, 2) if random.random() > 0.3 else 0.0
            total_amount = base_fare + (0.5 + 0.5 + 0.3) * cfg["rate"] + driver_tip
            
            duration_minutes = max(2, int(trip_distance * 4))
            pickup_time = now - timedelta(minutes=duration_minutes)
            
            base_coords = {
                "US": (40.75, -73.98),
                "ES": (40.41, -3.70),
                "MX": (19.43, -99.13),
                "AR": (-34.60, -58.38),
                "CO": (4.71, -74.07),
                "BR": (-23.55, -46.63),
                "GB": (51.51, -0.13),
                "IN": (19.08, 72.88),
                "DE": (52.52, 13.40),
                "JP": (35.68, 139.65),
                "EC": (-0.18, -78.47),
                "PE": (-12.05, -77.04)
            }
            b_lat, b_lng = base_coords.get(country, base_coords["US"])
            
            pickup_lat = b_lat + random.uniform(-0.05, 0.05)
            pickup_lng = b_lng + random.uniform(-0.05, 0.05)
            dropoff_lat = pickup_lat + random.uniform(-0.015, 0.015)
            dropoff_lng = pickup_lng + random.uniform(-0.015, 0.015)
            
            ride = {
                "uber_service_type": random.choice(["UberX", "UberXL"]),
                "pickup_time": pickup_time.strftime("%Y-%m-%d %H:%M:%S"),
                "dropoff_time": now.strftime("%Y-%m-%d %H:%M:%S"),
                "passenger_count": random.choice([1, 1, 1, 2, 4, 6]),
                "trip_distance_miles": trip_distance,
                "uber_category_name": random.choice(['UberX (Standard)', 'Uber Airport (JFK)', 'Uber VIP (Negotiated)']),
                "store_and_fwd_flag": "N",
                "pickup_longitude": pickup_lng,
                "pickup_latitude": pickup_lat,
                "dropoff_longitude": dropoff_lng,
                "dropoff_latitude": dropoff_lat,
                "payment_method_name": random.choice(['Credit Card', 'Uber Cash (Wallet)', 'PayPal']),
                "base_fare": base_fare,
                "extra": round(0.5 * cfg["rate"], 2),
                "mta_tax": round(0.5 * cfg["rate"], 2),
                "driver_tip": driver_tip,
                "tolls_amount": 0.0,
                "surcharge": round(0.3 * cfg["rate"], 2),
                "total_amount": round(total_amount, 2),
                "country": country,
                "currency": cfg["currency"],
                "city": cfg["city"]
            }
            
        return ride

if __name__ == "__main__":
    simulator = UberAPISimulator()
    for _ in range(3):
        print(simulator.generate_single_ride("ES"))
        time.sleep(0.1)
