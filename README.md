<<<<<<< HEAD
# cyberjoar-fusion-dashboard
A multi-source intelligence fusion dashboard integrating OSINT, HUMINT, and IMINT with interactive maps, clustering, heatmaps, and timeline visualization using Streamlit, Folium, and MongoDB.
=======
# Strategic Fusion Dashboard

Prototype implementation for **Problem Statement 1: Multi-Source Intelligence Fusion Dashboard**.

## Features
- Multi-source ingestion from:
  - Local sample files
  - Manual CSV / Excel / JSON uploads
  - Optional MongoDB ingestion through environment variables
  - Optional AWS S3 ingestion through environment variables
- Interactive geospatial visualization using Folium
- Source-wise filtering for OSINT / HUMINT / IMINT
- Clickable popups with metadata and images
- Manual image upload support for IMINT data

## Required columns
Every structured data file should contain these columns:
- `id`
- `source`
- `title`
- `description`
- `latitude`
- `longitude`
- `image`

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Optional MongoDB config
Set these environment variables before running:
- `MONGODB_URI`
- `MONGODB_DB`
- `MONGODB_COLLECTION`

## Optional AWS S3 config
Set these environment variables before running:
- `S3_BUCKET`
- `S3_PREFIX`
- AWS credentials in your environment

## Sample data
This repository includes demo data in the `data/` folder and sample images in the `images/` folder.
>>>>>>> dc4c04b (Initial commit - CyberJAR Fusion Dashboard)
