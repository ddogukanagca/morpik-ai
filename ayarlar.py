"""Tüm ayarlar tek yerde. Başka dosyalar sayıyı/adı kendi içine gömmez, buradan alır."""
import os
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
VERI_KLASORU = KLASOR / "veri"          # veritabanı ve kişisel dosyalar (GitHub'a gitmez)
VERITABANI = VERI_KLASORU / "morpik.db"
IZ_GUNLUGU = VERI_KLASORU / "iz.jsonl"  # her model çağrısının süre/token kaydı
MASKOT_SVG = KLASOR / "varliklar" / "morpik.svg"

# --- Yapay zeka modelleri (adlar sık değişir, kodun içine gömülmez) ---
SAGLAYICI = "gemini"                    # ileride "ollama" da olacak
SOHBET_MODELI = "gemini-2.5-flash"      # Faz 3'te güncel adı doğrulanacak
EMBEDDING_MODELI = "gemini-embedding-001"  # Faz 6'da güncel adı doğrulanacak

# --- Maskot ---
MASKOT_GENISLIK_PIKSEL = 16
MASKOT_YUKSEKLIK_PIKSEL = 13
MASKOT_OLCEK = 3                        # tam sayı: 16x13 -> 48x39 (uygulama simgesi boyu), bulanıklaşmaz
KONUM_DOSYASI = VERI_KLASORU / "konum.json"  # maskotun son yeri
SURUKLEME_ESIGI = 5                     # bu kadar pikselden az kıpırdarsa "tık" sayılır

# --- Arama ---
PARCA_BOYUTU = 800                      # bir parçanın yaklaşık karakter sayısı
ARAMA_ESIGI = 0.0                       # zayıf sonuçlarda normal sohbete dön (Faz 6'da ayarlanır)

# --- Renkler (bu projeye özel palet) ---
RENK_ZEMIN = "#18181F"
RENK_YUZEY = "#22222C"
RENK_VURGU = "#8A4FD6"
RENK_VURGU_ACIK = "#B98AF0"


def maskot_boyutu():
    """Ekrandaki maskot boyutu (genişlik, yükseklik) piksel olarak."""
    return (MASKOT_GENISLIK_PIKSEL * MASKOT_OLCEK, MASKOT_YUKSEKLIK_PIKSEL * MASKOT_OLCEK)


def env_oku(ad, dosya=None):
    """.env dosyasından bir değer okur. Önce bilgisayarın ortam değişkenlerine bakar.
    Bulamazsa None döner. Anahtarlar koda gömülmez."""
    if ad in os.environ:
        return os.environ[ad]
    dosya = Path(dosya) if dosya else KLASOR / ".env"
    if not dosya.exists():
        return None
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, deger = satir.split("=", 1)
        if anahtar.strip() == ad:
            return deger.strip().strip('"').strip("'")
    return None
