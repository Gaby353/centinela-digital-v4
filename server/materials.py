"""Biblioteca pública de documentos de apoyo, separada de las evidencias privadas."""

from pathlib import Path

from flask import Blueprint, abort, request, send_from_directory


materials = Blueprint("materials", __name__)
MATERIAL_DIR = Path(__file__).resolve().parent.parent / "frontend/static/materiales"
DOCUMENTS = (
    {
        "id": "infografia",
        "title": "Violencia, metabolismo y equilibrio homeostático",
        "description": "Infografía del equipo sobre violencia, respuesta de estrés y equilibrio del organismo.",
        "filename": "infografia-apoyo.pdf",
        "original_name": "Copia de Infografía creatividad moderno halftone collage amarillo.pdf",
    },
    {
        "id": "investigacion-estres-violencia",
        "title": "El estrés crónico derivado de una situación de violencia",
        "description": "Investigación del equipo sobre estrés crónico, violencia y sus consecuencias físicas y psicológicas.",
        "filename": "investigacion-estres-violencia.pdf",
        "original_name": "Investigación_EstresViolencia_20261119_162548_0000.pdf",
    },
)


@materials.get("/api/materials")
def catalog():
    """Lista documentos sin requerir cuenta ni conexión a MySQL."""
    return {"items": [
        {**doc, "size_bytes": (MATERIAL_DIR / doc["filename"]).stat().st_size,
         "url": f'/materiales/{doc["id"]}',
         "download_url": f'/materiales/{doc["id"]}?descargar=1'}
        for doc in DOCUMENTS
    ]}


@materials.get("/materiales/<document_id>")
def document(document_id):
    """Sirve solo los PDF catalogados, para lectura o descarga explícita."""
    doc = next((item for item in DOCUMENTS if item["id"] == document_id), None)
    if doc is None:
        abort(404)
    return send_from_directory(
        MATERIAL_DIR, doc["filename"], mimetype="application/pdf",
        as_attachment=request.args.get("descargar") == "1",
        download_name=doc["original_name"], conditional=True,
    )
