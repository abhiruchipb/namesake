"""Sounds-alike key for Indian first names: one key for every spelling of the same name.

Indian names reach Latin script by many routes: English spellings people type (Rajesh, Pooja),
and the machine transliteration in the electoral rolls (raajes, puujaa, samjay, paramajeeth).
Folding both sides to the same key lets 'Rajesh' find 'raajes'. The key is deliberately lossy:
it merges true variants (Priya/Priyaa, Pooja/Puja) at the cost of a few rare collisions.

Mirrored in apps/web/src/lib/fold.ts; tests/fold_cases.json keeps the two in step.
"""
import re

# Abbreviations and spellings of Muhammad that the rules below can't reach ("Mo." in Hindi rolls).
ALIASES = {a: "muhammad" for a in
           "mo moo md mohd mohammad mohammed mohamed mohamad muhammed muhamed muhamad mohmad mohmmad".split()}


def _schwa(m: re.Match) -> str:
    """Drop an inherent 'a' between consonants, except between twins (imam stays imam, not im)."""
    return m[1] + ("a" if m[1] == m[2] else "")  # m[2] is lookahead: left in place


def fold(k: str) -> str:
    """k: a lowercase a-z key from normalize.key."""
    k = ALIASES.get(k, k)
    k = k.replace("iad", "ind")                       # roll artefact: balaviadar = Balwinder
    k = re.sub(r"([bcdgjkpst])h+", r"\1", k)          # drop aspiration: sh->s, th->t, lakshhmi->laksmi
    k = k.translate(str.maketrans("wzqxf", "vjkkp"))  # w/v, z/j, q/k, x~ks, f/p (rolls write f as ph: iraphaan = Irfan)
    k = re.sub(r"[ao]u", "o", k)                      # Gaurav/Gourav
    k = re.sub(r"(?<=[^aeiou])er$", "ar", k)          # English -er = roll -ar: Balwinder/balaviadar
    k = k.translate(str.maketrans("oe", "ui"))        # o/u and e/i: Pooja/Puja, Sunil/Suneel
    k = re.sub(r"(.)\1+", r"\1", k)                   # aa->a, ee->i, ll->l
    k = re.sub(r"(?<=[^aiu])y$", "i", k)              # Chaudhary/Choudharee
    k = re.sub(r"n(?=[^aiuy])", "m", k)               # anusvara before a consonant: Sanjay/samjay
    k = re.sub(r"([^aiu])a(?=([^aiu]))", _schwa, k)   # inherent vowel: Paramjit/paramajeeth
    k = re.sub(r"(?<=.)[ah]$", "", k)                 # final a or h: Rekha/rekhaa, Ramesh/ramesa
    return re.sub(r"(.)\1+", r"\1", k)
