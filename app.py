import os
import json
from pathlib import Path
from io import BytesIO

import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium

try:
    from pymongo import MongoClient
except Exception:
    MongoClient = None

try:
    import boto3
except Exception:
    boto3 = None

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
IMAGE_DIR = BASE_DIR / "images"

st.set_page_config(page_title="Strategic Fusion Dashboard", layout="wide")
st.title("Strategic Fusion Dashboard")
st.caption("Prototype for CYBERJOAR Problem Statement 1: Multi-Source Intelligence Fusion Dashboard")

REQUIRED_COLUMNS = ["id", "source", "title", "description", "latitude", "longitude", "image"]


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename_map = {c: c.strip().lower() for c in df.columns}
    df = df.rename(columns=rename_map)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = None
    df = df[REQUIRED_COLUMNS]
    df["source"] = df["source"].fillna("UNKNOWN").astype(str).str.upper()
    df["title"] = df["title"].fillna("Untitled")
    df["description"] = df["description"].fillna("No description available")
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"])
    return df


def read_local_files() -> pd.DataFrame:
    frames = []
    for file in DATA_DIR.glob("*.csv"):
        try:
            frames.append(normalize_columns(pd.read_csv(file)))
        except Exception as e:
            st.warning(f"Could not read {file.name}: {e}")
    for file in DATA_DIR.glob("*.xlsx"):
        try:
            frames.append(normalize_columns(pd.read_excel(file)))
        except Exception as e:
            st.warning(f"Could not read {file.name}: {e}")
    for file in DATA_DIR.glob("*.json"):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
            frames.append(normalize_columns(pd.DataFrame(data)))
        except Exception as e:
            st.warning(f"Could not read {file.name}: {e}")
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=REQUIRED_COLUMNS)


def read_uploaded_structured(uploaded_files) -> pd.DataFrame:
    frames = []
    for up in uploaded_files:
        try:
            if up.name.lower().endswith(".csv"):
                frames.append(normalize_columns(pd.read_csv(up)))
            elif up.name.lower().endswith(".xlsx"):
                frames.append(normalize_columns(pd.read_excel(up)))
            elif up.name.lower().endswith(".json"):
                frames.append(normalize_columns(pd.DataFrame(json.load(up))))
        except Exception as e:
            st.warning(f"Could not read uploaded file {up.name}: {e}")
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=REQUIRED_COLUMNS)


def save_uploaded_images(uploaded_images):
    saved = []
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for img in uploaded_images:
        path = IMAGE_DIR / img.name
        with open(path, "wb") as f:
            f.write(img.getbuffer())
        saved.append(path)
    return saved


def try_load_mongodb() -> pd.DataFrame:
    uri = os.getenv("MONGODB_URI", "")
    db_name = os.getenv("MONGODB_DB", "")
    coll_name = os.getenv("MONGODB_COLLECTION", "")
    if not all([uri, db_name, coll_name, MongoClient]):
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        coll = client[db_name][coll_name]
        docs = list(coll.find({}, {"_id": 0}))
        if not docs:
            return pd.DataFrame(columns=REQUIRED_COLUMNS)
        return normalize_columns(pd.DataFrame(docs))
    except Exception as e:
        st.info(f"MongoDB not loaded: {e}")
        return pd.DataFrame(columns=REQUIRED_COLUMNS)


def try_load_s3() -> pd.DataFrame:
    bucket = os.getenv("S3_BUCKET", "")
    prefix = os.getenv("S3_PREFIX", "")
    if not bucket or boto3 is None:
        return pd.DataFrame(columns=REQUIRED_COLUMNS)
    try:
        s3 = boto3.client("s3")
        listing = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
        frames = []
        for obj in listing.get("Contents", []):
            key = obj["Key"]
            if key.endswith(".csv"):
                data = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
                frames.append(normalize_columns(pd.read_csv(BytesIO(data))))
            elif key.endswith(".json"):
                data = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
                frames.append(normalize_columns(pd.DataFrame(json.loads(data))))
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=REQUIRED_COLUMNS)
    except Exception as e:
        st.info(f"S3 not loaded: {e}")
        return pd.DataFrame(columns=REQUIRED_COLUMNS)


def marker_color(source: str) -> str:
    source = str(source).upper()
    return {
        "OSINT": "blue",
        "HUMINT": "green",
        "IMINT": "red",
    }.get(source, "gray")


def image_html(image_value: str) -> str:
    if not image_value:
        return "<i>No image attached</i>"
    path = BASE_DIR / str(image_value)
    if path.exists():
        return f'<img src="data:image/jpeg;base64,{path.read_bytes().hex()}" style="display:none">'
    if Path(str(image_value)).exists():
        return f"<b>Image:</b> {image_value}"
    return f"<b>Image:</b> {image_value}"


def popup_html(row) -> str:
    img_path = BASE_DIR / str(row['image']) if pd.notna(row['image']) else None
    img_tag = "<i>No image attached</i>"
    if img_path and img_path.exists():
        import base64
        encoded = base64.b64encode(img_path.read_bytes()).decode("utf-8")
        ext = img_path.suffix.lower().replace('.', '') or 'jpeg'
        img_tag = f'<img src="data:image/{ext};base64,{encoded}" width="220">'
    return f"""
    <div style='width:230px'>
    <b>Title:</b> {row['title']}<br>
    <b>Source:</b> {row['source']}<br>
    <b>Description:</b> {row['description']}<br>
    <b>Coordinates:</b> {row['latitude']}, {row['longitude']}<br><br>
    {img_tag}
    </div>
    """


with st.sidebar:
    st.header("Ingestion Controls")
    use_local = st.checkbox("Use local sample files", value=True)
    use_mongo = st.checkbox("Load OSINT from MongoDB", value=False)
    use_s3 = st.checkbox("Load OSINT from AWS S3", value=False)
    structured_files = st.file_uploader(
        "Manual HUMINT/OSINT Upload (CSV/Excel/JSON)",
        type=["csv", "xlsx", "json"],
        accept_multiple_files=True,
    )
    image_files = st.file_uploader(
        "IMINT Upload (JPG/JPEG/PNG)",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )

frames = []
if use_local:
    frames.append(read_local_files())
if structured_files:
    frames.append(read_uploaded_structured(structured_files))
if image_files:
    saved_images = save_uploaded_images(image_files)
    st.sidebar.success(f"Saved {len(saved_images)} image(s) to images/ folder")
if use_mongo:
    frames.append(try_load_mongodb())
if use_s3:
    frames.append(try_load_s3())

frames = [f for f in frames if not f.empty]
if frames:
    df = pd.concat(frames, ignore_index=True).drop_duplicates()
else:
    df = pd.DataFrame(columns=REQUIRED_COLUMNS)

if df.empty:
    st.warning("No records available yet. Upload CSV/Excel/JSON files or enable local sample data.")
    st.stop()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Records", len(df))
col2.metric("OSINT", int((df["source"] == "OSINT").sum()))
col3.metric("HUMINT", int((df["source"] == "HUMINT").sum()))
col4.metric("IMINT", int((df["source"] == "IMINT").sum()))

with st.sidebar:
    st.header("Filters")
    selected_sources = st.multiselect("Source", sorted(df["source"].dropna().unique()), default=sorted(df["source"].dropna().unique()))
    search_term = st.text_input("Search title or description")

filtered = df[df["source"].isin(selected_sources)].copy()
if search_term:
    mask = filtered["title"].str.contains(search_term, case=False, na=False) | filtered["description"].str.contains(search_term, case=False, na=False)
    filtered = filtered[mask]

st.subheader("Unified Intelligence Records")
st.dataframe(filtered, use_container_width=True)

st.subheader("Geospatial Fusion Map")
if filtered.empty:
    st.info("No records match the active filters.")
else:
    center = [filtered["latitude"].mean(), filtered["longitude"].mean()]
    fmap = folium.Map(location=center, zoom_start=5, tiles="OpenStreetMap")
    for _, row in filtered.iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=8,
            color=marker_color(row["source"]),
            fill=True,
            fill_opacity=0.9,
            tooltip=f"{row['title']} ({row['source']})",
            popup=folium.Popup(popup_html(row), max_width=260),
        ).add_to(fmap)
    st_folium(fmap, use_container_width=True, height=520)

st.subheader("How this matches the PDF")
st.markdown(
    """
- Supports **multi-source ingestion**: local files, manual CSV/Excel/JSON uploads, optional MongoDB, optional AWS S3.
- Uses a **fixed terrain map** with geospatial markers based on latitude/longitude.
- Provides **interactive marker popups** with metadata and imagery.
- Includes **manual image upload** support for IMINT style data.
    """
)
