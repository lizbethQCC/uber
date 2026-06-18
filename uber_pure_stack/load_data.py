import os
import pandas as pd
import requests

def load_data(csv_path="data/uber_data.csv"):
    """
    Loads Uber trip data from local file or falls back to downloading it from GCS.
    """
    if os.path.exists(csv_path):
        print(f"Loading data locally from {csv_path}...")
        return pd.read_csv(csv_path)
    
    url = 'https://storage.googleapis.com/uber-data-engineering-project-merwin/uber_data.csv'
    print(f"Local file not found. Downloading data from {url}...")
    response = requests.get(url)
    
    # Ensure data directory exists
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    with open(csv_path, 'w', encoding='utf-8') as f:
        f.write(response.text)
        
    return pd.read_csv(csv_path)

if __name__ == "__main__":
    df = load_data()
    print(f"Loaded DataFrame with shape: {df.shape}")
