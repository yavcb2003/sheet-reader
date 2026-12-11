"""Nombres compactos de nota en solfeo y en letra."""

STEPS = {
    "C": "do",
    "D": "re",
    "E": "mi",
    "F": "fa",
    "G": "sol",
    "A": "la",
    "B": "si",
}


def accidental_symbol(alter: float) -> str:
    if abs(alter) < 1e-6:
        return ""
    if abs(alter - 1) < 1e-6:
        return "♯"
    if abs(alter + 1) < 1e-6:
        return "♭"
    if abs(alter - 2) < 1e-6:
        return "♯♯"
    if abs(alter + 2) < 1e-6:
        return "♭♭"
    if alter > 0:
        return "♯" * int(round(alter))
    return "♭" * int(round(-alter))


def spell(step: str, alter: float = 0) -> tuple[str, str]:
    """Devuelve (solfeo, letra), por ejemplo ('do♯', 'C♯')."""
    symbol = accidental_symbol(alter)
    syllable = STEPS[step] + symbol
    return syllable, step + symbol


def key_label(step: str, alter: float, mode: str) -> str:
    syllable, _letter = spell(step, alter)
    titled = syllable[:1].upper() + syllable[1:]
    modo = "mayor" if mode == "major" else "menor"
    return f"{titled} {modo}"
