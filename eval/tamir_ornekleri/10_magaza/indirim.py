"""Kampanya kuralları."""

KUPONLAR = {"YAZ10": 10, "OKUL20": 20}


def kupon_yuzdesi(kod):
    if not kod:
        return 0
    return KUPONLAR.get(kod.strip().upper(), 0)


def indirimli(tutar, kod):
    return tutar * (100 - kupon_yuzdesi(kod)) / 100
