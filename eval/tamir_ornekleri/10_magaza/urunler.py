"""Mağazadaki ürünler."""

KATALOG = {
    "kalem": {"fiyat": 10, "stok": 100, "kdv": 20},
    "defter": {"fiyat": 40, "stok": 25, "kdv": 20},
    "kitap": {"fiyat": 120, "stok": 5, "kdv": 1},
    "canta": {"fiyat": 450, "stok": 3, "kdv": 20},
}


class StokYok(Exception):
    pass


def urun_bul(ad):
    if ad not in KATALOG:
        raise KeyError(f"Ürün yok: {ad}")
    return KATALOG[ad]


def stok_yeterli(ad, adet):
    return urun_bul(ad)["stok"] >= adet
