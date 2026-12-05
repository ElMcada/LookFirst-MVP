"""Reglas para armar el prompt y el negative prompt según el tipo de cambio."""
import cv2
import numpy as np

from app.shared.kernel import TipoCorte
from app.simulacion.domain.modelos import EspecificacionLook

NEG_BASE = "deformed face, distorted eyes, extra eyes, changed facial features, blurry, cartoon, painting, hat, text, watermark"
NEGATIVOS = {
    TipoCorte.CALVO: "hair, hair on scalp, wig, stubble",
    TipoCorte.CONSERVAR: "different haircut, change of hair length, bald, wig",
}


def _es_color_fantasia(hex_color: str | None) -> bool:
    if not hex_color or len(hex_color) != 7:
        return False
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    lab = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)
    return float(np.hypot(lab[1] - 128.0, lab[2] - 128.0)) >= 32.0


def prompt_final(espec: EspecificacionLook) -> str:
    refuerzos = {
        TipoCorte.LARGO: "(long voluminous hair falling past shoulders:1.35), (cascading strands framing face and neck:1.25), ",
        TipoCorte.MEDIO: "(shoulder-length medium haircut:1.3), (clean bare neck below shoulders:1.2), ",
        TipoCorte.CORTO: "(short cropped haircut above the ears:1.35), (completely bare neck and shoulders:1.3), ",
        TipoCorte.CALVO: "(completely bald head, smooth shaved scalp:1.4), (bare neck and shoulders:1.3), ",
    }
    prefijo = refuerzos.get(espec.tipo_corte, "")
    if espec.color_hex and not espec.degradado:
        extra_fantasia = (
            "(vivid vibrant dyed hair color, intense salon hair pigment:1.35), "
            if _es_color_fantasia(espec.color_hex) else ""
        )
        return (
            f"{prefijo}({espec.prompt_en}:1.4), {extra_fantasia}(solid uniform hair color from roots to ends:1.3), "
            "completely re-dyed hair, photorealistic portrait photography, natural hair strands"
        )
    return f"{prefijo}{espec.prompt_en}, photorealistic salon portrait photography, natural hair texture, realistic lighting"


def negative_prompt(tipo_corte: TipoCorte) -> str:
    return f"{NEG_BASE}, {NEGATIVOS.get(tipo_corte, 'bald, wig')}"