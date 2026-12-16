"""Aramadan önce metni kelimelere (token) ayırır. Ekranı bilmez.

Kelime araması (BM25) "aynı kelime geçiyor mu" diye bakar. Bu yüzden "Deadlock", "deadlock" ve
"DEADLOCK" aynı sayılmalı, "işlemler" ile "işlem" birbirine yakın olmalı. Bu dosya bunu yapar.
"""
import re

import ayarlar

# Aramada işe yaramayan, her yerde geçen kelimeler (Türkçe + biraz İngilizce).
DURAK_KELIMELER = {
    "ve", "bir", "bu", "şu", "o", "de", "da", "ki", "mi", "mı", "mu", "mü", "için", "ile", "ama",
    "gibi", "çok", "daha", "en", "ne", "nedir", "nasıl", "neden", "hangi", "veya", "ya",
    "the", "a", "an", "of", "and", "is", "to", "in", "or", "for",
}

# Küçük harf -> büyük harf bitişik yerleri bulur: "dosyaEkle" -> "dosya Ekle"
_DEVE_SIRTI = re.compile(r"(?<=[a-zçğıöşü0-9])(?=[A-ZÇĞİÖŞÜ])")
_KELIME = re.compile(r"[^\W_]+")   # harf/rakam dizileri; alt çizgi ayırıcı sayılır (dosya_ekle -> dosya, ekle)


def turkce_kucuk(metin):
    """Türkçe'ye uygun küçük harfe çevirir.
    Python'un lower() fonksiyonu 'I'yı 'i'ye çevirir, oysa Türkçe'de 'I' -> 'ı', 'İ' -> 'i'dir."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


def kok(kelime, uzunluk=None):
    """Çok kaba kök bulma: uzun kelimenin yalnızca ilk harflerini tutar.
    Türkçe'de ekler kelimenin SONUNA eklenir (işlem, işlemler, işlemin, işlemden); baştaki
    birkaç harf değişmez. Mükemmel değil ama ek mantığı bilmeden işe yarar; Faz 8'de ölçeceğiz."""
    uzunluk = uzunluk or ayarlar.ARAMA_KOK_UZUNLUGU
    return kelime[:uzunluk]


def kelimelere_ayir(metin):
    """Metni kök kelimelerin listesine çevirir (tekrarlar korunur: BM25 sıklığı sayar)."""
    metin = _DEVE_SIRTI.sub(" ", metin)          # camelCase'i ayır (büyük harf kaybolmadan önce)
    kelimeler = _KELIME.findall(turkce_kucuk(metin))
    return [kok(k) for k in kelimeler if k not in DURAK_KELIMELER and len(k) > 1]
