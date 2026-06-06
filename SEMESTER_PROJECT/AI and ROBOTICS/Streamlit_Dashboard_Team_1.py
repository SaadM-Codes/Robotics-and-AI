# This is the google drive link where screen recordings of the dashboard in action can be found:
# https://drive.google.com/file/d/1KyMgQvLaQCaV6e8Cz6rQl-23xUQD7X2g/view?usp=drive_link








# Importing the required libraries for th e dashboard application. 
# This includes pandas for data manipulation, 
# streamlit for building the web app,
# matplotlib for plotting charts, and SQLAlchemy for database interaction.

import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from sqlalchemy import create_engine, inspect
from streamlit_autorefresh import st_autorefresh


# Set up the Streamlit page configuration with a title, icon, and layout. 
# This will define how the dashboard looks when accessed.
st.set_page_config(
    page_title="Rover Telemetry Dashboard",
    page_icon="🚙",
    layout="wide",
)

# Auto-refresh every 3 seconds 
# to keep the dashboard updated with the latest telemetry data.
st_autorefresh(interval=3000, key="rover_dashboard_refresh")


# ------------------------------------------------------------
# Helpers for database access, data loading, and chart drawing
# ------------------------------------------------------------

# This function checks if a passkey is required and 
# validates it against the value stored in Streamlit secrets.
def require_passkey() -> bool:
    required_passkey = st.secrets.get("APP_PASSKEY")

    if not required_passkey:
        st.error("APP_PASSKEY is missing in Streamlit secrets.")
        return False

    if "auth_ok" not in st.session_state:
        st.session_state.auth_ok = False

    with st.sidebar:
        st.subheader("🔐 Access") 
        
        # Input field for the user to enter the passkey, which will be hidden as they type.
        entered_passkey = st.text_input("Enter passkey", type="password") 
        if st.button("Unlock", use_container_width=True):
            if entered_passkey == required_passkey:
                st.session_state.auth_ok = True
                st.success("Access granted")
            else:
                st.error("Wrong passkey")

    return st.session_state.auth_ok


# This function establishes a connection to the PostgreSQL database using SQLAlchemy.
@st.cache_resource(show_spinner=False)
def get_engine():
    db = st.secrets["db"]

    database_url = (
        f"postgresql+psycopg2://{db['user']}:{db['password']}"
        f"@{db['host']}:{db['port']}/{db['dbname']}"
        "?sslmode=require&options=-csearch_path=public"
    )

    return create_engine(database_url, pool_pre_ping=True)


# This function retrieves the list of tables from 
# the connected database and caches the result for 2 seconds to improve performance.
@st.cache_data(ttl=2, show_spinner=False)
def list_tables():
    engine = get_engine()
    inspector = inspect(engine)
    return sorted(inspector.get_table_names(schema="public"))


# This function loads data from the specified table in the database,
# applying a limit to the number of rows retrieved. 
# The result is cached for 2 seconds
@st.cache_data(ttl=2, show_spinner=False)
def load_table(table_name: str, limit: int = 3000):
    engine = get_engine()

    safe_table = "".join(ch for ch in table_name if ch.isalnum() or ch == "_")
    safe_limit = int(limit)

    query = f'SELECT * FROM public."{safe_table}" ORDER BY 1 DESC LIMIT {safe_limit}'

    with engine.connect() as conn:
        df = pd.read_sql_query(query, conn)

    return df


# This function attempts to detect a time-related column in the DataFrame 
# by checking for common timestamp column names.
def detect_time_column(df: pd.DataFrame):
    candidates = ["timestamp", "created_at", "recorded_at", "time", "ts", "datetime"]
    lower_map = {col.lower(): col for col in df.columns}

    for candidate in candidates:
        if candidate in lower_map:
            return lower_map[candidate]

    return None


# This function detects a column in the DataFrame that
# matches any of the provided candidate names, ignoring case.
def detect_column(df: pd.DataFrame, candidates):
    lower_map = {col.lower(): col for col in df.columns}

    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]

    return None


# This function converts the specified time column in the DataFrame to datetime format,
# handling any parsing errors by coercing invalid values to NaT.
def parse_time_column(df: pd.DataFrame, time_col):
    if time_col and time_col in df.columns:
        df = df.copy()
        df[time_col] = pd.to_datetime(df[time_col], errors="coerce")
    return df


# This function formats metric values for display in the dashboard,
# adding a suffix if provided and handling NaN values gracefully.
def format_metric_value(value, suffix=""):
    if pd.isna(value):
        return f"N/A{suffix}"
    if isinstance(value, float):
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


# This function displays a metric on the dashboard by detecting the appropriate column 
# from the DataFrame based on the provided options and formatting the value for display.
def show_metric(df: pd.DataFrame, label: str, column_options, suffix: str = ""):
    col = detect_column(df, column_options)
    if col and not df.empty:
        value = df.iloc[0][col]
        st.metric(label, format_metric_value(value, suffix))


# This function draws a line chart on the dashboard using the specified DataFrame, 
# title, y-axis options, and x-axis column.
def draw_line_chart(df: pd.DataFrame, title: str, y_options, x_col):
    y_col = detect_column(df, y_options)

    if x_col and y_col and x_col in df.columns and y_col in df.columns:
        chart_df = df[[x_col, y_col]].dropna().sort_values(x_col)
        if not chart_df.empty:
            st.subheader(title)
            st.line_chart(chart_df, x=x_col, y=y_col, use_container_width=True)


# This function draws a line chart for LiDAR distances (front, left, right) 
# over time or another x-axis column.
def draw_lidar_chart(df: pd.DataFrame, x_col):
    front_col = detect_column(df, ["front_mm", "front_distance", "front"])
    left_col = detect_column(df, ["left_mm", "left_distance", "left"])
    right_col = detect_column(df, ["right_mm", "right_distance", "right"])

    if x_col and any([front_col, left_col, right_col]):
        cols = [col for col in [front_col, left_col, right_col] if col]
        chart_df = df[[x_col] + cols].dropna().sort_values(x_col)

        if not chart_df.empty:
            st.subheader("LiDAR Distances")
            st.line_chart(chart_df, x=x_col, y=cols, use_container_width=True)


# This function draws a bar chart showing the distribution of obstacle decisions
def draw_decision_chart(df: pd.DataFrame):
    decision_col = detect_column(df, ["decision", "action", "obstacle_decision"])

    if decision_col:
        counts = df[decision_col].astype(str).value_counts().reset_index()
        counts.columns = [decision_col, "count"]

        st.subheader("Obstacle Decisions")
        st.bar_chart(counts.set_index(decision_col), use_container_width=True)


# This function draws a map on the dashboard using latitude and longitude columns detected in the DataFrame.
def draw_map(df: pd.DataFrame):
    lat_col = detect_column(df, ["latitude", "lat", "gps_lat"])
    lon_col = detect_column(df, ["longitude", "lon", "lng", "gps_lon"])

    if lat_col and lon_col:
        map_df = df[[lat_col, lon_col]].dropna().copy()
        map_df.columns = ["lat", "lon"]

        if not map_df.empty:
            st.subheader("GPS Path")
            st.map(map_df, use_container_width=True)


# This function displays log messages from the DataFrame by detecting 
# a column that likely contains log or message data.
def show_logs(df: pd.DataFrame):
    log_col = detect_column(df, ["log_line", "message", "log_message", "stdout", "console_output"])

    if log_col:
        st.subheader("Script Output / Logs")
        logs = df[log_col].dropna().astype(str).head(200).tolist()
        st.code("\n".join(reversed(logs)), language="text")


# This function draws a pie chart showing the distribution of detected objects 
# based on specific columns in the DataFrame.
def draw_object_detection_pie_chart(df: pd.DataFrame):
    detection_cols = ["bear", "cyclist", "fox", "reindeer", "robot", "santa"]
    available_cols = [col for col in detection_cols if col in df.columns]

    if not available_cols:
        return

    pie_data = df[available_cols].fillna(0).sum()
    pie_data = pie_data[pie_data > 0]

    st.subheader("Object Detection Pie Chart")

    if pie_data.empty:
        st.info("No object detections available yet.")
        return

    # Create a pie chart using the available detection data, showing the percentage distribution of detected objects.
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(
        pie_data.values,
        labels=pie_data.index,
        autopct="%1.1f%%",
        startangle=90,
    )
    ax.axis("equal")
    ax.set_title("Detected Object Distribution")
    st.pyplot(fig)



# This function draws a bar chart showing the total counts of detected objects 
# based on specific columns in the DataFrame.
def draw_object_detection_bar_chart(df: pd.DataFrame):
    detection_cols = ["bear", "cyclist", "fox", "reindeer", "robot", "santa"]
    available_cols = [col for col in detection_cols if col in df.columns]

    if not available_cols:
        return

    bar_data = df[available_cols].fillna(0).sum()
    bar_data = bar_data[bar_data > 0]

    if not bar_data.empty:
        st.subheader("Object Detection Counts")
        st.bar_chart(bar_data)


# ------------------------------------------------------------
# App User Interface (UI)
# ------------------------------------------------------------

st.title("🚙 Rover Telemetry Dashboard")
st.caption("Telemetry and rover status from CSC Pukki DBaaS")

if not require_passkey():
    st.info("Enter the passkey in the sidebar to continue.")
    st.stop()

try:
    tables = list_tables()
except Exception as e:
    st.error(f"Database connection failed: {e}")
    st.stop()

if not tables:
    st.warning("No tables found in the database.")
    st.stop()

# Define a list of preferred table names to check for in the database. 
# The first match will be used as the default selection in the table dropdown.
preferred_tables = [
    "rover_telemetry",
    "object_detection_log",
    "rover_logs",
    "rover_status",
    "lidar_scans",
    "system_health",
]


# Set the default table to the first one in the list, 
# but if any of the preferred tables are found in the database, use that as the default instead.
default_table = tables[0]
for table_name in preferred_tables:
    if table_name in tables:
        default_table = table_name
        break

# Create a sidebar in the Streamlit app that allows the user to select which table to load from the database,
with st.sidebar:
    st.subheader("⚙️ Dashboard Settings")
    selected_table = st.selectbox(
        "Choose table",
        tables,
        index=tables.index(default_table)
    )
    
    # A slider to allow the user to select how many rows of data to load from the database, 
    # with a range from 100 to 10,000 and a default value of 3,000.
    row_limit = st.slider("Rows to load", 100, 10000, 3000, 100)
    refresh_data = st.button("Refresh data now", use_container_width=True)

# If the user clicks the "Refresh data now" button, 
# clear the cached data to force a reload from the database on the next access.
if refresh_data:
    st.cache_data.clear()

try:
    df = load_table(selected_table, row_limit)
except Exception as e:
    st.error(f"Could not load table '{selected_table}': {e}")
    st.stop()

# If the loaded DataFrame is empty, display a warning message and 
# stop the execution of the app to avoid errors in subsequent operations that expect data.
if df.empty:
    st.warning(f"Table 'public.{selected_table}' is empty.")
    st.stop()

time_col = detect_time_column(df)
df = parse_time_column(df, time_col)

# Display a success message indicating how many rows were loaded from the selected table in the database.
st.success(f"Loaded {len(df)} rows from 'public.{selected_table}'")

# -----------------------------------------------------------------------------------------
# Top metrics to show key information at a glance, such 
# as battery percentage, speed, front distance, and current decision or total detections.
# -----------------------------------------------------------------------------------------

# Create four columns in the Streamlit layout to display different metrics side by side.
col1, col2, col3, col4 = st.columns(4)

# In the first column, show the battery percentage using the show_metric function,
with col1:
    show_metric(df, "Battery", ["battery_percent", "remaining_percent"], "%")

# In the second column, show the speed using the show_metric function,
with col2:
    show_metric(df, "Speed", ["speed_m_s", "speed", "ground_speed"], " m/s")

# In the third column, show the front distance using the show_metric function,
with col3:
    show_metric(df, "Front Distance", ["front_mm", "front_distance", "front"], " mm")

# In the fourth column, attempt to show the current decision if a decision column is detected;
# if no decision column is found, show the total detections instead.
with col4:
    decision_col = detect_column(df, ["decision", "action", "obstacle_decision"])
    if decision_col:
        st.metric("Current Decision", str(df.iloc[0][decision_col]))
    else:
        total_col = detect_column(df, ["total_detections"])
        if total_col and not df.empty:
            st.metric("Total Detections", str(df.iloc[0][total_col]))

# ------------------------------------------------------------
# Main dashboard visualizations, including maps, line charts, bar charts, and logs.
# ------------------------------------------------------------

# Create two columns in the Streamlit layout, 
# where the left column will contain the main visualizations and 
# the right column will contain supplementary charts and logs.
left_col, right_col = st.columns([2, 1])


# In the left column, draw a map of the rover's path, line charts for speed and battery over time,
# a line chart for LiDAR distances, and a pie chart for object detection distribution.
with left_col:
    draw_map(df)
    draw_line_chart(df, "Speed Over Time", ["speed_m_s", "speed", "ground_speed"], time_col)
    draw_line_chart(df, "Battery Over Time", ["battery_percent", "remaining_percent", "battery_voltage", "voltage_v"], time_col)
    draw_lidar_chart(df, time_col)
    draw_object_detection_pie_chart(df)

# In the right column, draw a bar chart for obstacle decisions, a line chart for GPS satellites over time,
# and display logs or script output if available.
with right_col:
    draw_decision_chart(df)

    # Attempt to detect a GPS satellites column and if found, draw a line chart of GPS satellites over time.
    gps_col = detect_column(df, ["gps_satellites", "num_satellites", "satellites"])
    if gps_col and time_col:
        gps_df = df[[time_col, gps_col]].dropna().sort_values(time_col)
        if not gps_df.empty:
            st.subheader("GPS Satellites")
            st.line_chart(gps_df, x=time_col, y=gps_col, use_container_width=True)
    # Draw a bar chart showing the counts of detected objects if the relevant columns are available.
    draw_object_detection_bar_chart(df)

# Finally, display log messages from the DataFrame 
# if a suitable log column is detected, showing the 
# most recent 200 log entries in reverse order (newest first).
show_logs(df)

# Display the raw data from the DataFrame in a scrollable table 
# at the bottom of the dashboard for detailed inspection.
st.subheader("Raw Data")
st.dataframe(df, use_container_width=True, height=400)

# Provide an expander section that shows the expected format for the Streamlit secrets configuration,
with st.expander("Secrets format"):
    st.code(
        """
APP_PASSKEY = "your-passkey"

[db]
host = "your-host"
port = 5432
dbname = "rover"
user = "your-username"
password = "your-password"
        """.strip(),
        language="toml",
    )

# Provide an expander section that lists the recommended columns for the telemetry data,
with st.expander("Recommended table columns"):
    st.markdown(
        """
- `timestamp`
- `latitude`, `longitude`
- `speed_m_s`
- `battery_percent`
- `front_mm`, `left_mm`, `right_mm`
- `decision`
- `gps_satellites`
- `log_line`


For object detection:
- `bear`
- `cyclist`
- `fox`
- `reindeer`
- `robot`
- `santa`
- `total_detections`
- `inference_ms`
        """
    ) # End of the Dashboard.py code