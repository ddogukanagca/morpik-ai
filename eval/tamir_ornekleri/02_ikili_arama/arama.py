def ikili_ara(liste, aranan):
    """Sıralı listede aranan değerin sırasını, yoksa -1 döndürür."""
    sol, sag = 0, len(liste) - 1
    while sol < sag:
        orta = (sol + sag) // 2
        if liste[orta] == aranan:
            return orta
        if liste[orta] < aranan:
            sol = orta + 1
        else:
            sag = orta - 1
    return -1
