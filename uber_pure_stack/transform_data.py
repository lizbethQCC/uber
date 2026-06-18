import pandas as pd

def transform_data(df):
    """
    Transforms the raw TLC yellow taxi dataset into a 100% Uber-themed Star Schema.
    Maps old taxi codes to Uber products (UberX, UberXL) and Uber payment types (Uber Cash, Credit Card).
    """
    print("Starting Uber data transformation...")
    
    # Drop duplicates and reset index to create a unique ID for each ride record
    df = df.drop_duplicates().reset_index(drop=True)
    df['ride_id'] = df.index

    # 1. Datetime Dimension
    df['tpep_pickup_datetime'] = pd.to_datetime(df['tpep_pickup_datetime'])
    df['tpep_dropoff_datetime'] = pd.to_datetime(df['tpep_dropoff_datetime'])
    
    datetime_dim = df[['tpep_pickup_datetime', 'tpep_dropoff_datetime']].reset_index(drop=True)
    datetime_dim['pickup_time'] = datetime_dim['tpep_pickup_datetime'].dt.strftime("%Y-%m-%d %H:%M:%S")
    datetime_dim['pick_hour'] = datetime_dim['tpep_pickup_datetime'].dt.hour
    datetime_dim['pick_day'] = datetime_dim['tpep_pickup_datetime'].dt.day
    datetime_dim['pick_weekday'] = datetime_dim['tpep_pickup_datetime'].dt.weekday
    datetime_dim['pick_month'] = datetime_dim['tpep_pickup_datetime'].dt.month
    datetime_dim['pick_year'] = datetime_dim['tpep_pickup_datetime'].dt.year

    datetime_dim['dropoff_time'] = datetime_dim['tpep_dropoff_datetime'].dt.strftime("%Y-%m-%d %H:%M:%S")
    datetime_dim['drop_hour'] = datetime_dim['tpep_dropoff_datetime'].dt.hour
    datetime_dim['drop_day'] = datetime_dim['tpep_dropoff_datetime'].dt.day
    datetime_dim['drop_weekday'] = datetime_dim['tpep_dropoff_datetime'].dt.weekday
    datetime_dim['drop_month'] = datetime_dim['tpep_dropoff_datetime'].dt.month
    datetime_dim['drop_year'] = datetime_dim['tpep_dropoff_datetime'].dt.year

    datetime_dim['datetime_id'] = datetime_dim.index
    datetime_dim = datetime_dim[['datetime_id', 'pickup_time', 'pick_hour', 'pick_day', 'pick_month', 'pick_year', 'pick_weekday',
                                 'dropoff_time', 'drop_hour', 'drop_day', 'drop_month', 'drop_year', 'drop_weekday']]

    # 2. Passenger Count Dimension
    passenger_count_dim = df[['passenger_count']].reset_index(drop=True)
    passenger_count_dim['passenger_count_id'] = passenger_count_dim.index
    passenger_count_dim = passenger_count_dim[['passenger_count_id', 'passenger_count']]

    # 3. Trip Distance Dimension
    trip_distance_dim = df[['trip_distance']].reset_index(drop=True)
    trip_distance_dim['trip_distance_id'] = trip_distance_dim.index
    trip_distance_dim.rename(columns={'trip_distance': 'trip_distance_miles'}, inplace=True)
    trip_distance_dim = trip_distance_dim[['trip_distance_id', 'trip_distance_miles']]

    # 4. Uber Category Dimension (Standard, Airport, VIP, VIP XL, etc.)
    category_type = {
        1: 'UberX (Standard)',
        2: 'Uber Airport (JFK)',
        3: 'Uber Airport (Newark)',
        4: 'Uber Out of Town',
        5: 'Uber VIP (Negotiated)',
        6: 'Uber Share (Group)'
    }
    category_dim = df[['RatecodeID']].reset_index(drop=True)
    category_dim['category_id'] = category_dim.index
    category_dim['uber_category_name'] = category_dim['RatecodeID'].map(category_type)
    category_dim['uber_category_name'] = category_dim['uber_category_name'].fillna('UberX (Standard)')
    category_dim = category_dim[['category_id', 'RatecodeID', 'uber_category_name']]

    # 5. Pickup Location Dimension
    pickup_location_dim = df[['pickup_latitude', 'pickup_longitude']].reset_index(drop=True)
    pickup_location_dim['pickup_location_id'] = pickup_location_dim.index
    pickup_location_dim = pickup_location_dim[['pickup_location_id', 'pickup_latitude', 'pickup_longitude']]

    # 6. Dropoff Location Dimension
    dropoff_location_dim = df[['dropoff_latitude', 'dropoff_longitude']].reset_index(drop=True)
    dropoff_location_dim['dropoff_location_id'] = dropoff_location_dim.index
    dropoff_location_dim = dropoff_location_dim[['dropoff_location_id', 'dropoff_latitude', 'dropoff_longitude']]

    # 7. Payment Method Dimension
    payment_method_map = {
        1: 'Credit Card',
        2: 'Uber Cash (Wallet)',
        3: 'PayPal',
        4: 'Promo Discount',
        5: 'Unknown',
        6: 'Voided Trip'
    }
    payment_method_dim = df[['payment_type']].reset_index(drop=True)
    payment_method_dim['payment_method_id'] = payment_method_dim.index
    payment_method_dim['payment_method_name'] = payment_method_dim['payment_type'].map(payment_method_map)
    payment_method_dim['payment_method_name'] = payment_method_dim['payment_method_name'].fillna('Credit Card')
    payment_method_dim = payment_method_dim[['payment_method_id', 'payment_type', 'payment_method_name']]

    # 8. Uber Service Type Mapping (Vendor 1 -> UberX, 2 -> UberXL)
    df['uber_service_type'] = df['VendorID'].map({1: 'UberX', 2: 'UberXL'}).fillna('UberX')

    # 9. Fact Table (joining the dimension IDs back to the main dataframe)
    fact_table = df.merge(passenger_count_dim, left_on='ride_id', right_on='passenger_count_id') \
        .merge(trip_distance_dim, left_on='ride_id', right_on='trip_distance_id') \
        .merge(category_dim, left_on='ride_id', right_on='category_id') \
        .merge(pickup_location_dim, left_on='ride_id', right_on='pickup_location_id') \
        .merge(dropoff_location_dim, left_on='ride_id', right_on='dropoff_location_id')\
        .merge(datetime_dim, left_on='ride_id', right_on='datetime_id') \
        .merge(payment_method_dim, left_on='ride_id', right_on='payment_method_id')

    # Rename fare columns to match Uber terms
    fact_table.rename(columns={
        'fare_amount': 'base_fare',
        'tip_amount': 'driver_tip',
        'improvement_surcharge': 'surcharge'
    }, inplace=True)

    fact_table = fact_table[[
        'ride_id', 'uber_service_type', 'datetime_id', 'passenger_count_id',
        'trip_distance_id', 'category_id', 'store_and_fwd_flag', 'pickup_location_id', 'dropoff_location_id',
        'payment_method_id', 'base_fare', 'extra', 'mta_tax', 'driver_tip', 'tolls_amount',
        'surcharge', 'total_amount'
    ]]

    print("Uber data transformation completed successfully.")
    
    return {
        "uber_datetime_dim": datetime_dim,
        "uber_passenger_count_dim": passenger_count_dim,
        "uber_trip_distance_dim": trip_distance_dim,
        "uber_category_dim": category_dim,
        "uber_pickup_location_dim": pickup_location_dim,
        "uber_dropoff_location_dim": dropoff_location_dim,
        "uber_payment_method_dim": payment_method_dim,
        "uber_rides_fact": fact_table
    }

if __name__ == "__main__":
    # Test transformer
    raw_df = pd.read_csv("data/uber_data.csv", nrows=100)
    transformed = transform_data(raw_df)
    for table_name, table_df in transformed.items():
        print(f"Table '{table_name}' shape: {table_df.shape}")
