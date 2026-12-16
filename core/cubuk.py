"""Token çubuğunun rengi. Ekranı bilmez: oran alır, renk döndürür."""
import ayarlar


def cubuk_rengi(oran):
    """Kullanım oranına (0-1) göre çubuğun rengi: gri, yeşil, sarı, kırmızı.
    Hiç kullanılmadıysa gri; sonra yeşil; %50'den sonra sarı; %80'den sonra kırmızı."""
    if oran <= 0:
        return ayarlar.RENK_CUBUK_GRI
    if oran >= ayarlar.CUBUK_KIRMIZI_ESIGI:
        return ayarlar.RENK_CUBUK_KIRMIZI
    if oran >= ayarlar.CUBUK_SARI_ESIGI:
        return ayarlar.RENK_CUBUK_SARI
    return ayarlar.RENK_CUBUK_YESIL
