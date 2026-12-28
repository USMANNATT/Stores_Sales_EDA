# Parquet dashboard

This copy comes from MuhammadTahirHussain-Official/PAI-Sales-DataAnalysis at 4c175da.
Use Python 3.12 in a separate environment. From the repository root run

```powershell
python -m pip install -r app/requirements.txt
python scripts/check_forecast.py
Set-Location app
python -m streamlit run streamlit_app.py
```

Starting inside app applies its own Streamlit theme. The repository root entry point remains the PostgreSQL application.

The 54 files under data/stores contain daily product sales per store. Shared aggregates and samples are under data alongside summary.json. The prediction model is lib/forecast.json. The download buttons still reference the original repository's CSV archives.

These files are a snapshot. Running the four root notebooks does not refresh them. Before rebuilding with prepare_data.py, verify that the raw files, merged CSV, matching 38-column cleaning checkpoint and model_ready_data.pkl exist. The current four-notebook workflow produced 34 cleaned columns. Build in a separate copy before replacing the snapshot.
