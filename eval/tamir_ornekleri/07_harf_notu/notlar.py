def harf_notu(puan):
    """90 ve üstü A, 80 ve üstü B, 70 ve üstü C, altı F."""
    if puan > 90:
        return "A"
    if puan > 80:
        return "B"
    if puan > 70:
        return "C"
    return "F"
