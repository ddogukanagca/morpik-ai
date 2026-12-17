"""Kargo ücreti: indirimden SONRAKİ tutar 500 ve üstüyse bedava, değilse 40."""

BEDAVA_SINIRI = 500
UCRET = 40


def kargo_ucreti(tutar):
    return 0 if tutar >= BEDAVA_SINIRI else UCRET
