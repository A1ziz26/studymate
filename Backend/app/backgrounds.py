import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

BG_DIR = Path(__file__).resolve().parent.parent / "data" / "backgrounds"
BG_DIR.mkdir(parents=True, exist_ok=True)

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_BYTES = 15 * 1024 * 1024

router = APIRouter()


@router.get("/backgrounds")
def list_backgrounds():
    files = sorted((p for p in BG_DIR.iterdir() if p.suffix.lower() in EXTS),
                   key=lambda p: p.stat().st_mtime)
    return [{"name": p.name, "url": f"/bg/{p.name}"} for p in files]


@router.post("/backgrounds")
def add_backgrounds(files: list[UploadFile] = File(...)):
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in EXTS:
            raise HTTPException(400, f"{f.filename}: use jpg, png, webp or gif")
        data = f.file.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(400, f"{f.filename} is larger than 15 MB")
        (BG_DIR / f"{uuid.uuid4().hex}{ext}").write_bytes(data)
    return list_backgrounds()


@router.delete("/backgrounds/{name}")
def delete_background(name: str):
    path = BG_DIR / Path(name).name
    if path.exists():
        path.unlink()
    return {"deleted": name}