# HydraMind — Technical Architecture (`TECHNICAL_ARCHITECTURE.md`)

```mermaid
flowchart TB
    subgraph Sources["Multi-Source Open Data"]
        OM["Open-Meteo Weather\n(Past 7d + 48h Forecast)"]
        GF["Open-Meteo GloFAS\n(River Discharge m³/s)"]
        OSM["OpenStreetMap / OSMnx\n(Rivers, Roads, Shelters)"]
        DEM["OpenTopography SRTM\n(Elevation & Slope)"]
        SG["ISRIC SoilGrids\n(Clay %, Sand %, Permeability)"]
    end

    subgraph Validation["Data Quality & Caching"]
        DQ["DataQualityValidator\n(Bounds, Freshness, Duplicates)"]
        GC["GeoJSON Disk Grid Cache\n(backend/cache/grids)"]
        BC["BoundedTTLCache\n(LRU max=16, TTL=900s)"]
    end

    subgraph ML["Dual-Stream ML & Fusion"]
        LSTM["LSTM Forecaster (w=0.00, informational trend)\nNumPy/h5py .keras weights"]
        XGB["XGBoost Classifier (w=1.00, Platt-calibrated)\n12 shared FEATURE_COLUMNS"]
        UNET["U-Net Segmentor\n(Fallback when unet.pt absent)"]
        FUS["FloodRiskFusion (UTM CRS)\n+ DecisionEngine"]
    end

    subgraph Storage["Optional Persistence"]
        PG["PostgreSQL + PostGIS\n(15 tables, GIST indexes)"]
    end

    subgraph Clients["Client Applications"]
        REACT["React 18 + Leaflet Dashboard"]
        FLUTTER["Flutter Citizen App"]
    end

    Sources --> Validation
    Validation --> ML
    ML --> Storage
    ML --> Clients
```
