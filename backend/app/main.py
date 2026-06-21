from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.matching_engine import score_pair, rank_candidates

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "sample_records.csv"

app = FastAPI(
    title="Police Name-Matching Engine",
    description=(
        "Fuzzy logic + phonetic (Soundex/Metaphone) + probabilistic "
        "record-linkage API for matching names across spelling variations."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory dataset, loaded at startup and replaceable via /upload-dataset
_dataset: list[dict] = []


def _load_default_dataset():
    global _dataset
    if not DATA_PATH.exists():
        from app.generate_data import generate
        generate(n=250, out_path=str(DATA_PATH))
    df = pd.read_csv(DATA_PATH, dtype=str).fillna("")
    _dataset = df.to_dict(orient="records")


@app.on_event("startup")
def startup():
    _load_default_dataset()


class SearchRequest(BaseModel):
    name: str
    dob: Optional[str] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    id_number: Optional[str] = None
    top_n: int = 15


class PairRequest(BaseModel):
    name_a: str
    name_b: str


@app.get("/health")
def health():
    return {"status": "ok", "records_loaded": len(_dataset)}


@app.get("/dataset/sample")
def dataset_sample(limit: int = 20):
    return {"count": len(_dataset), "records": _dataset[:limit]}


@app.post("/search")
def search(req: SearchRequest):
    if not req.name or not req.name.strip():
        raise HTTPException(400, "name is required")
    query = req.model_dump(exclude={"top_n"})
    results = rank_candidates(query, _dataset, top_n=req.top_n)
    return {
        "query": query,
        "result_count": len(results),
        "results": [r.__dict__ for r in results],
    }


@app.post("/compare")
def compare(req: PairRequest):
    """Score a single pair of names directly (no dataset lookup)."""
    result = score_pair({"name": req.name_a}, {"name": req.name_b})
    return result.__dict__


@app.post("/upload-dataset")
async def upload_dataset(file: UploadFile = File(...)):
    """Replace the in-memory dataset with an uploaded CSV.
    Required column: 'name'. Optional: dob, gender, address, id_number."""
    if not file.filename.endswith(".csv"):
        raise HTTPException(400, "Please upload a .csv file")
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content), dtype=str).fillna("")
    except Exception as e:
        raise HTTPException(400, f"Could not parse CSV: {e}")
    if "name" not in df.columns:
        raise HTTPException(400, "CSV must contain a 'name' column")
    global _dataset
    _dataset = df.to_dict(orient="records")
    return {"status": "ok", "records_loaded": len(_dataset)}


@app.post("/reset-dataset")
def reset_dataset():
    _load_default_dataset()
    return {"status": "ok", "records_loaded": len(_dataset)}
