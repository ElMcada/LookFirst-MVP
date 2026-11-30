"""Intérprete de respaldo por palabras clave (sin internet). Se usa si el LLM falla o tarda."""
from app.shared.kernel import TipoCorte
from app.simulacion.domain.modelos import EspecificacionLook, FuentePrompt

# Del más específico al más general: gana la primera coincidencia.
COLORES = [
    ("rubio platin", "bright platinum silver blonde", "#EAE4D7"),
    ("platinado", "bright platinum silver blonde", "#EAE4D7"),
    ("blanco", "icy platinum white blonde", "#EFECE6"),
    ("rubio ceniz", "cool ash blonde", "#C5BAA8"),
    ("ceniz", "cool ash blonde", "#C5BAA8"),
    ("rubio miel", "warm honey golden blonde", "#D4A857"),
    ("miel", "warm honey golden blonde", "#D4A857"),
    ("rubio dorad", "bright golden blonde", "#DCB86C"),
    ("dorad", "bright golden blonde", "#DCB86C"),
    ("rubio oscur", "dark dirty blonde", "#967B5A"),
    ("rubio clar", "light bright blonde", "#E2C98A"),
    ("rubi", "bright golden blonde", "#DCB86C"),  # cubre rubio, rubia, rubios
    ("cobriz", "vibrant warm copper orange-red", "#C45B28"),
    ("cobre", "vibrant warm copper orange-red", "#C45B28"),
    ("naranja", "vibrant copper tangerine orange", "#D65A24"),
    ("anaranjad", "vibrant copper tangerine orange", "#D65A24"),
    ("caoba", "rich mahogany auburn red", "#7A2822"),
    ("pelirroj", "vibrant ginger copper red", "#B8351E"),
    ("borgo", "deep burgundy wine red", "#751D32"),
    ("burdeos", "deep burgundy wine red", "#751D32"),
    ("vino", "deep burgundy wine red", "#751D32"),
    ("cereza", "vibrant cherry red", "#B81D33"),
    ("rojo intens", "vivid bright crimson red", "#CC1F26"),
    ("roj", "vivid crimson red", "#C41E24"),  # cubre rojo, roja, rojizo
    ("castaño clar", "light caramel chestnut brown", "#865D3B"),
    ("castaño oscur", "dark espresso brown", "#2E1D16"),
    ("chocolate", "rich chocolate brown", "#4E2F22"),
    ("caramel", "warm caramel brown", "#966038"),
    ("avellan", "warm hazelnut brown", "#7D5335"),
    ("casta", "rich chestnut brown", "#5E3C28"),
    ("marr", "rich chestnut brown", "#5E3C28"),  # marrón, marron
    ("negro azulad", "glossy blue-black", "#101420"),
    ("azabache", "deep glossy jet black", "#120E0D"),
    ("negr", "deep glossy jet black", "#120E0D"),
    ("rosa pastel", "soft pastel pink", "#EC9EB5"),
    ("fucsia", "vibrant hot magenta pink", "#CC2470"),
    ("magent", "vibrant hot magenta pink", "#CC2470"),
    ("rosad", "vibrant rose pink", "#E37B9B"),
    ("rosa", "vibrant rose pink", "#E37B9B"),
    ("morad", "rich deep violet purple", "#622E8F"),
    ("violet", "vibrant lavender violet", "#8864B0"),
    ("lila", "soft pastel lilac purple", "#B89CD0"),
    ("purpur", "rich royal purple", "#622E8F"),
    ("azul celest", "bright sky blue", "#4A90D9"),
    ("celest", "bright sky blue", "#4A90D9"),
    ("azul marin", "deep navy midnight blue", "#1E3F7A"),
    ("azul", "vibrant sapphire blue", "#2858A8"),
    ("turques", "vibrant teal turquoise", "#209499"),
    ("agua marina", "vibrant teal turquoise", "#209499"),
    ("verde esmerald", "vivid emerald green", "#1E7A4C"),
    ("verd", "vivid emerald green", "#1E7A4C"),
    ("platead", "metallic silver gray", "#C2C5CC"),
    ("plata", "metallic silver gray", "#C2C5CC"),
    ("canas", "natural salt and pepper silver gray", "#A4A8AE"),
    ("gris", "cool silver ash gray", "#B2B6BE"),
]
CORTES = [
    (("calvo", "rapado", "pelado", "sin pelo"), TipoCorte.CALVO, "completely bald head, cleanly shaved smooth scalp, bare neck and shoulders"),
    (("buzz", "al cero", "militar"), TipoCorte.CORTO, "ultra short buzz cut, clean fade on the sides, bare neck"),
    (("pixie", "duendecillo", "muy corto"), TipoCorte.CORTO, "chic textured short pixie haircut above the ears, bare neck and shoulders"),
    (("corto", "degradado", "fade"), TipoCorte.CORTO, "modern short tapered haircut above the ears, clean faded sides, bare neck"),
    (("long bob", "media melena", "lob"), TipoCorte.MEDIO, "shoulder-length long bob haircut, clean neck below shoulders"),
    (("bob", "carré", "melena corta"), TipoCorte.MEDIO, "classic chin-length bob haircut, bare neck and shoulders"),
    (("flequillo", "cerquillo", "bangs"), TipoCorte.MEDIO, "hairstyle with soft curtain bangs framing the forehead"),
    (("capas", "degrafilado", "layered"), TipoCorte.LARGO, "long layered haircut flowing past the shoulders"),
    (("largo", "melena larga", "long hair"), TipoCorte.LARGO, "long hair extending past the shoulders"),
]
TEXTURAS = [
    (("ondas", "ondulado", "waves"), "defined wavy hair with soft waves"),
    (("rizos", "rizado", "crespo", "curly"), "defined curly hair with voluminous curls"),
    (("lacio", "liso", "planchado", "straight"), "sleek straight silky hair"),
]
PALABRAS_DEGRADADO_COLOR = (
    "balayage", "ombre", "ombré", "mechas", "californianas", "reflejos",
    "rayitos", "iluminaciones", "babylights", "degradado de color", "puntas",
)


class InterpretePalabrasClave:
    def interpretar(self, texto: str) -> EspecificacionLook | None:
        t = (texto or "").lower()
        color = next(((en, hx) for k, en, hx in COLORES if k in t), None)
        degradado = color is not None and any(k in t for k in PALABRAS_DEGRADADO_COLOR + ("degrad",))
        corte = None
        for claves, tipo, desc in CORTES:
            # 'degradado' con un color es un tinte (ombré), no un corte fade
            claves_validas = [k for k in claves if not (k == "degradado" and color)]
            if any(k in t for k in claves_validas):
                corte = (tipo, desc)
                break

        textura = next((desc for claves, desc in TEXTURAS if any(k in t for k in claves)), None)

        if corte and corte[0] == TipoCorte.CALVO:
            return EspecificacionLook(prompt_en=corte[1], tipo_corte=TipoCorte.CALVO, fuente=FuentePrompt.PALABRAS_CLAVE)
        if corte or textura:
            tipo = corte[0] if corte else TipoCorte.CONSERVAR
            base_desc = ", ".join(filter(None, [corte[1] if corte else "same hair length", textura]))
            color_desc = (
                f"all-over full {color[0]} dyed hair from roots to ends, saturated uniform hair color"
                if color else "natural hair color"
            )
            return EspecificacionLook(prompt_en=f"{base_desc}, {color_desc}", tipo_corte=tipo,
                                      fuente=FuentePrompt.PALABRAS_CLAVE, color_hex=color and color[1], degradado=degradado)
        if color:
            estilo = (
                "balayage gradient from dark natural roots to colored ends"
                if degradado else
                "all-over uniform full hair dye from roots to ends, every strand completely colored, no dark patches"
            )
            return EspecificacionLook(
                prompt_en=f"{color[0]} hair color, {estilo}, same haircut and length",
                tipo_corte=TipoCorte.CONSERVAR, fuente=FuentePrompt.PALABRAS_CLAVE, color_hex=color[1], degradado=degradado)