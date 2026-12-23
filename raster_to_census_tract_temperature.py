import pandas as pd
import geopandas as gpd
import numpy as np
import matplotlib.pyplot as plt
from shapely.geometry import Polygon
from pyproj import Transformer
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
import os

def create_grid(lat_min, long_min, lat_max, long_max, resolution_km):

    #converting coordinate system WGS84
    transformer = Transformer.from_crs("epsg:4326", "epsg:3395", always_xy=True)

    #transform latitude and logitude to meters
    xmin, ymin = transformer.transform(long_min, lat_min)
    xmax, ymax = transformer.transform(long_max, lat_max)

    #converting km resolution to m
    resolution_m = resolution_km * 1000

    #Calculates the amount of rows and columns needed for the grid calculated by resolution
    rows = int(np.ceil((ymax - ymin) / resolution_m))
    cols = int(np.ceil((xmax-xmin) / resolution_m))

    #empty set of polygon
    polygons = []

    #creates the grid by adding values of each position in the polygons set
    for i in range(cols):
        for j in range(rows):
            x0 = xmin + i * resolution_m
            x1 = xmin + (i + 1) * resolution_m
            y0 = ymin + j * resolution_m
            y1 = ymin + (j + 1) * resolution_m
            polygons.append(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
    

     # Create a GeoDataFrame
    grid = gpd.GeoDataFrame({'geometry': polygons}, crs="epsg:3395")
    
    # Convert the grid back to latitude and longitude
    grid = grid.to_crs("epsg:4326")

    return grid;

def read(csv_file,):
    df = pd.read_csv(csv_file)
    df = df[df['timestamp'] == 0]
    return df

def save_raster(df, resolution, output_file):
    # Define the spatial resolution and extent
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

    # Save the raster to a .tiff file
    with rasterio.open(
            output_file, 'w',
            driver='GTiff', height=raster.shape[0], width=raster.shape[1],
            count=1, dtype=raster.dtype, crs='+proj=latlong',
            transform=rasterio.transform.from_origin(min_lon, max_lat, resolution, resolution)) as dst:
        dst.write(raster, 1)

    return output_file

def raster_to_polygons(raster_file):
    with rasterio.open(raster_file) as src:
        image = src.read(1)
        results = (
            {'properties': {'temperature': value}, 'geometry': shape(geom)}
            for geom, value in shapes(image, transform=src.transform)
            if not np.isnan(value)
        )
    temperature_polygons = gpd.GeoDataFrame.from_features(results)
    return temperature_polygons

def area_weighted_temperature(group):
    if len(group) == 1:
        return group['temperature'].values[0]
    else:
        return np.average(group['temperature'], weights=group['area'])

xmin, ymin, xmax, ymax = -87.8412, 41.7392, -87.5515, 42.3256  # Example bounds 
resolution = 10

# Create the grid
grid = create_grid(ymin, xmin, ymax, xmax, resolution)

# Save the grid to a shapefile
grid.to_file('grid.shp')

#read file
df = read('./t2_wrf_t0_t71.csv')

# Save the raster
raster_file = save_raster(df, resolution, 'temperature_raster.tiff')

# Convert raster to polygons
temperature_polygons = raster_to_polygons(raster_file)

# Load the census tracts shapefile
census_tracts = gpd.read_file('./cb_2018_17_tract_500k.geojson')

# Ensure the CRS matches
temperature_polygons.crs = census_tracts.crs
temperature_polygons = temperature_polygons.to_crs(census_tracts.crs)

# Perform spatial overlay analysis
intersection = gpd.overlay(census_tracts, temperature_polygons, how='intersection')

# Calculate area-weighted average temperature for each census tract
intersection['area'] = intersection.area
area_weighted_avg = intersection.groupby('GEOID').apply(area_weighted_temperature).reset_index()
area_weighted_avg.columns = ['GEOID', 'weighted_avg_temperature']

# Merge with original census tracts to get the final result
census_tracts = census_tracts.merge(area_weighted_avg, on='GEOID', how='left')

# Ensure no census tracts have null weighted_avg_temperature values
census_tracts['weighted_avg_temperature'] = census_tracts['weighted_avg_temperature'].fillna(method='ffill').fillna(method='bfill')

# Save the result to a new shapefile
census_tracts.to_file('./census_tracts_with_temperature.shp')

# Plotting the grid
fig, ax = plt.subplots(figsize=(10, 10))

# Plot each polygon in the grid
for geom in grid.geometry:
    if geom.is_valid:
        x, y = geom.exterior.xy
        ax.plot(x, y, color='black')

ax.set_aspect('equal')  # Set aspect ratio to be equal
ax.set_title('Grid')
plt.xlabel('Longitude')
plt.ylabel('Latitude')
plt.show()

# Ensure the shapefile contains all necessary files
expected_files = ['grid.shp', 'grid.shx', 'grid.dbf', 'grid.prj']
missing_files = [file for file in expected_files if not os.path.isfile(file)]

if missing_files:
    print(f"Missing files: {', '.join(missing_files)}")
else:
    print("All necessary shapefile components are present.")
