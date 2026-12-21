"""Retry wrapper for flaky DNS/HTTP when reading remote COGs."""
import os, time, functools
# Use rasterio's bundled PROJ database (a PostGIS install sets PROJ_LIB to an incompatible proj.db)
_pd = os.path.join(os.path.dirname(os.__file__), "..", "Lib", "site-packages", "rasterio", "proj_data")
import importlib.util as _u
_pd = os.path.join(os.path.dirname(_u.find_spec("rasterio").origin), "proj_data")
os.environ["PROJ_LIB"] = os.environ["PROJ_DATA"] = _pd
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "6"); os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "5")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR"); os.environ.setdefault("GDAL_HTTP_TIMEOUT", "120")
def retry(fn, tries=8, wait=10):
    @functools.wraps(fn)
    def w(*a, **k):
        for i in range(tries):
            try: return fn(*a, **k)
            except Exception as e:
                if i == tries-1: raise
                print(f"  retry {i+1} after: {str(e)[:90]}", flush=True); time.sleep(wait*(i+1))
    return w
