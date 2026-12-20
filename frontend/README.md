# Monster API Workbench

The workbench uses plain HTML, CSS and JavaScript. It reads the backend's OpenAPI schema to build request forms.

## Run locally

From the repository root, start the backend with `docker compose up --build`.
In a second terminal run

```powershell
python -m http.server 5173 --directory frontend
```

Open http://localhost:5173. The default API address is http://localhost:8000.
Use **Backend server** in the sidebar to change the address. The browser saves it locally.

## CORS

The API allows http://localhost:5173 and http://127.0.0.1:5173 by default.
For another frontend origin, set the comma-separated `CORS_ORIGINS` environment variable before starting the API.

```powershell
$env:CORS_ORIGINS = "http://localhost:5173,https://your-frontend.example"
docker compose up --build
```

Use the exact origin including scheme and port. Restart the API after changing the setting.
Video processing can take several minutes. ZIP responses, including encoding ladders, are downloadable.
