import pandas as pd
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, Polygon
import geopandas as gpd

# Step 1: Load the CSV data
csv_file = './t2_wrf_t0_t71.csv'
df = pd.read_csv(csv_file)
df = df[df["timestamp"] == 0]
# Assuming the CSV has columns 'latitude', 'longitude', and 'temperature'
# Convert the temperature data into a 2D numpy array (raster surface)

# Define the spatial resolution and extent
# resolution = 0.05  # Approx 3 km resolution, adjust as needed
resolution = 0.04  # Approx 3 km resolution, adjust as needed
min_lon, max_lon = df['longitude'].min(), df['longitude'].max()
min_lat, max_lat = df['latitude'].min(), df['latitude'].max()
ncols = int((max_lon - min_lon) / resolution) + 1
nrows = int((max_lat - min_lat) / resolution) + 1

# Create a 2D numpy array for the raster
raster = np.full((nrows, ncols), np.nan, dtype=np.float32)

# Fill the raster with temperature values
for i, df_row in df.iterrows():
    col = int((df_row['longitude'] - min_lon) / resolution)
    row = int((max_lat - df_row['latitude']) / resolution)
    if 0 <= row < nrows and 0 <= col < ncols:
        raster[row, col] = df_row['value']

# print(raster)

# Step 2: Save the raster to a .tiff file
with rasterio.open(
        'temperature_raster.tiff', 'w',
        driver='GTiff', height=raster.shape[0], width=raster.shape[1],
        count=1, dtype=raster.dtype, crs='+proj=latlong',
        transform=rasterio.transform.from_origin(min_lon, max_lat, resolution, resolution)) as dst:
    dst.write(raster, 1)

print("Step 3")
# Step 3: Convert raster to polygons
# Read the raster back to handle shapes properly
with rasterio.open('temperature_raster.tiff') as src:
    image = src.read(1)
    results = (
        {'properties': {'temperature': value}, 'geometry': shape(geom)}
        for geom, value in shapes(image, transform=src.transform)
        if not np.isnan(value)
    )

# Create a GeoDataFrame from the results
temperature_polygons = gpd.GeoDataFrame.from_features(results)
# Step 4: Load the census tracts shapefile
census_tracts = gpd.read_file('./cb_2018_17_tract_500k.geojson')

temperature_polygons.crs = census_tracts.crs
temperature_polygons = temperature_polygons.to_crs(census_tracts.crs)

# Step 5: Perform spatial overlay analysis
intersection = gpd.overlay(census_tracts, temperature_polygons, how='intersection')

# Calculate area-weighted average temperature for each census tract
intersection['area'] = intersection.area

def area_weighted_temperature(group):
    if len(group) == 1:
        return group['temperature'].values[0]
    else:
        return np.average(group['temperature'], weights=group['area'])

area_weighted_avg = intersection.groupby('GEOID').apply(area_weighted_temperature).reset_index()
area_weighted_avg.columns = ['GEOID', 'weighted_avg_temperature']

# Merge with original census tracts to get the final result
census_tracts = census_tracts.merge(area_weighted_avg, on='GEOID', how='left')

# Ensure no census tracts have null weighted_avg_temperature values
# census_tracts['weighted_avg_temperature'] = census_tracts['weighted_avg_temperature'].ffill().bfill()#.fillna(method='bfill').fillna(method='ffill')

# Save the result to a new shapefile
# census_tracts.to_file('./census_tracts_with_temperature.geojson', driver='GeoJSON')
census_tracts.to_file('./census_tracts_with_temperature.shp')
