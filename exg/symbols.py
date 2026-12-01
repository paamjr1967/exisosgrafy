"""Symbol tables: Greek names, letter-like symbols, number sets and the searchable catalogue."""
import unicodedata

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ϵ",
    "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ",
    "iota": "ι", "kappa": "κ", "lambda_": "λ", "mu": "μ", "nu": "ν",
    "xi": "ξ", "pi_": "π", "varpi": "ϖ", "rho": "ρ", "varrho": "ϱ",
    "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ", "phi": "ϕ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ",
    "Omega": "Ω",
}
LETTERLIKE = {"hbar": "ℏ", "ell": "ℓ", "wp": "℘", "nabla": "∇",
              "partial": "∂", "aleph": "ℵ"}
# Python identifiers that would shadow keywords map to a trailing underscore (lambda_ -> \lambda)
LATEX_NAME = {k: k.rstrip("_") for k in list(GREEK) + list(LETTERLIKE)}
DISPLAY = {**GREEK, **LETTERLIKE}
NUMSETS = {"N": "ℕ", "Z": "ℤ", "Q": "ℚ", "R": "ℝ", "C": "ℂ"}
CONSTS = {"pi": "π", "e": "e", "i": "i", "inf": "∞"}
FONT_MAP = {  # math alphanumeric variants of capital letters
    "cal": {"B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ", "I": "ℐ", "L": "ℒ",
            "M": "ℳ", "R": "ℛ"},
    "frak": {"C": "ℭ", "H": "ℌ", "I": "ℑ", "R": "ℜ", "Z": "ℨ"},
}
MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{", "<": ">", ">": "<",
          "≤": "≥", "≥": "≤", "∈": "∋", "∋": "∈",
          "⊂": "⊃", "⊃": "⊂", "→": "←", "←": "→"}
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def cal_char(letter, font):
    """Return the Unicode code point for a styled capital letter."""
    special = FONT_MAP.get(font, {})
    if letter in special:
        return special[letter]
    base = {"cal": 0x1D49C, "frak": 0x1D504, "bb": 0x1D538, "bf": 0x1D400}[font]
    if font == "bb" and letter in NUMSETS:
        return NUMSETS[letter]
    return chr(base + ord(letter) - ord("A"))


CATALOGUE_BLOCKS = [
    ("Greek and Coptic", 0x0391, 0x03F6),
    ("Letterlike symbols", 0x2100, 0x214F),
    ("Arrows", 0x2190, 0x21FF),
    ("Mathematical operators", 0x2200, 0x22FF),
    ("Miscellaneous technical", 0x2300, 0x23FF),
    ("Geometric shapes", 0x25A0, 0x25FF),
    ("Misc. mathematical symbols-A", 0x27C0, 0x27EF),
    ("Supplemental arrows-A", 0x27F0, 0x27FF),
    ("Misc. mathematical symbols-B", 0x2980, 0x29FF),
    ("Supplemental math operators", 0x2A00, 0x2AFF),
    ("Math alphanumerics (script, Fraktur, double-struck)", 0x1D49C, 0x1D5A0),
]


def build_catalogue(has_glyph):
    """Collect named code points per block that the bundled math fonts can draw."""
    out = {}
    for name, lo, hi in CATALOGUE_BLOCKS:
        entries = []
        for cp in range(lo, hi + 1):
            ch = chr(cp)
            uname = unicodedata.name(ch, "")
            if uname and has_glyph(ch):
                entries.append((ch, uname.lower()))
        out[name] = entries
    return out


def search(catalogue, query):
    q = query.lower()
    return [(ch, n) for block in catalogue.values() for ch, n in block if q in n]
