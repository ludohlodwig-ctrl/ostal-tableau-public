"""Plan interactif : composant Streamlit (HTML + JavaScript, sans dépendance) pour déplacer les symboles à la souris."""
from __future__ import annotations

import base64
import io
from pathlib import Path

import streamlit.components.v1 as components

_composant = components.declare_component("ostal_plan", path=str(Path(__file__).with_name("composant_plan")))

LARGEUR_MAX_FOND = 1600


def plan_interactif(donnees: dict, positions: dict, key: str) -> dict | None:
    """Affiche le plan ; renvoie {"positions": {...}} après un déplacement, sinon None."""
    return _composant(donnees=donnees, positions=positions, key=key, default=None)


def preparer_fond(contenu: bytes) -> dict:
    """Photo ou scan du plan (PNG, JPEG, PDF d'une page non géré) → image réduite encodée en data URL."""
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(contenu))
    im = ImageOps.exif_transpose(im).convert("RGB")
    if im.width > LARGEUR_MAX_FOND:
        im = im.resize((LARGEUR_MAX_FOND, round(im.height * LARGEUR_MAX_FOND / im.width)))
    sortie = io.BytesIO()
    im.save(sortie, "JPEG", quality=82)
    return {"donnees": "data:image/jpeg;base64," + base64.b64encode(sortie.getvalue()).decode(),
            "largeur": im.width, "hauteur": im.height}
