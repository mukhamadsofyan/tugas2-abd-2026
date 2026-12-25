"""Unduh data sumber dari HuggingFace (myudak/pavana) pada revisi yang dikunci."""
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download

REPO_ID = "myudak/pavana"
REVISION = "561c950e53753fe09e323ba5625ae3a4e3520496"  # commit hash dataset
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

FILES = {
    "processed/hotspot_kalimantan.parquet": "raw/hotspot_kalimantan.parquet",
    "raw/open_meteo/cams_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet": "cams_kubu_raya.parquet",
    "raw/open_meteo/weather_kubu_raya_sungai_raya_2024-01-01_2026-10-14.parquet": "weather_kubu_raya.parquet",
    "pm25/pm25_observasi_kalimantan.parquet": "pm25_observasi_kalimantan.parquet",
    "prakiraan/prakiraan_cuaca_kalimantan.parquet": "prakiraan_cuaca_kalimantan.parquet",
}


def main() -> None:
    for remote, local in FILES.items():
        target = DATA_DIR / local
        if target.exists():
            print("skip", local)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        path = hf_hub_download(repo_id=REPO_ID, repo_type="dataset", filename=remote, revision=REVISION)
        shutil.copy(path, target)
        print("selesai", local)


if __name__ == "__main__":
    main()