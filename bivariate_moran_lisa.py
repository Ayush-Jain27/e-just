import pandas as pd
import geopandas as gpd
from libpysal.weights import Queen
from esda.moran import Moran_BV, Moran_Local_BV
import numpy as np

def classify_lisa(row):
    
    if row['lisa_p'] > significance_level:
        return 'NS'
    elif row['lisa_q'] == 1:
        return 'HH'
    elif row['lisa_q'] == 2:
        return 'LH'
    elif row['lisa_q'] == 3:
        return 'LL'
    elif row['lisa_q'] == 4:
        return 'HL'
    else:
        return 'NS'

df1 = pd.read_csv("./temp.csv")
df2 = pd.read_csv("./rpl_theme4.csv")

df1Column = "temp_value"
df2Column = "rpl_value"

df2 = df2.rename(columns={"value": df2Column})

finalCsvFile = "./lisa_temp_rpl_theme4.csv"
finalGeojsonFile = './lisa_map_temp_rpl_theme4.geojson'

df1["GEOID"].astype(str)
df2["GEOID"].astype(str)

df = pd.merge(df1, df2, on='GEOID')

significance_level = 0.05

# Load the GeoJSON file
geojson_path = 'cb_2018_17_tract_500k.geojson'
gdf = gpd.read_file(geojson_path)


# Ensure GEOID is of type string in both DataFrames
gdf['GEOID'] = gdf['GEOID'].astype(str)
df['GEOID'] = df['GEOID'].astype(str)

# Merge the GeoDataFrame with the CSV DataFrame
merged_gdf = gdf.merge(df, on='GEOID', how='left')  # Use 'left' join to keep all geometries

# Check for NaN values in temperature and social_index columns
missing_values = merged_gdf[[df1Column, df2Column]].isnull().any(axis=1)
if missing_values.any():
    print(f"Warning: There are {missing_values.sum()} rows with missing values after merging.")

# Drop rows with NaN values (if necessary)
merged_gdf = merged_gdf.dropna(subset=[df1Column, df2Column])

# Generate spatial weights using the Queen contiguity method
w = Queen.from_dataframe(merged_gdf)

# Assume df1Column is the column name for the variable of interest
temperature = merged_gdf[df1Column]
social_index = merged_gdf[df2Column]

# Calculate Bivariate Moran's I
moran_bv = Moran_BV(temperature, social_index, w)

# Calculate Local Moran's I (assuming you want to use Moran_Local_BV)
moran_loc = Moran_Local_BV(temperature, social_index, w)

# Add LISA results to GeoDataFrame
merged_gdf['lisa_I'] = moran_loc.Is
merged_gdf['lisa_p'] = moran_loc.p_sim
merged_gdf['lisa_q'] = moran_loc.q

print(moran_bv.Is)

# merged_gdf['values'] = merged_gdf.apply(classify_lisa, axis=1)

# activeGeoIds = merged_gdf["GEOID"].to_list()

# emptyGeoIdsGdf = gdf[~gdf["GEOID"].isin(activeGeoIds)]

# finalGdf = pd.concat([emptyGeoIdsGdf, merged_gdf])

# finalGdf["values"] = finalGdf["values"].apply(lambda x: {"0": ""} if isinstance(x, float) and np.isnan(x) else {"0": x})

# final_df = finalGdf[["GEOID", "values"]]
# final_df.to_csv(finalCsvFile, index=False)

# # Save the GeoDataFrame to a GeoJSON file
# finalGdf.to_file(finalGeojsonFile, driver='GeoJSON')
