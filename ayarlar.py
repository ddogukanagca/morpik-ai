"""Tüm ayarlar tek yerde. Başka dosyalar sayıyı/adı kendi içine gömmez, buradan alır."""
import os
import re
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
VERI_KLASORU = KLASOR / "veri"          # veritabanı ve kişisel dosyalar (GitHub'a gitmez)
VERITABANI = VERI_KLASORU / "morpik.db"
IZ_GUNLUGU = VERI_KLASORU / "iz.jsonl"  # her model çağrısının süre/token kaydı
MASKOT_SVG = KLASOR / "varliklar" / "morpik.svg"
IKON_KLASORU = KLASOR / "varliklar" / "ikonlar"        # Google Material Symbols (Apache 2.0)
YAZI_TIPI_DOSYASI = KLASOR / "varliklar" / "yazi" / "Lexend-Regular.ttf"  # OFL lisanslı
YAZI_TIPI_ADI = "Lexend"
YAZI_BOYUTU = 10

# --- Yapay zeka modelleri (adlar sık değişir, kodun içine gömülmez) ---
SAGLAYICI = "gemini"                    # ileride "ollama" da olacak
SOHBET_MODELI = "gemini-3.5-flash"      # 2026-12-15'te list_models ile doğrulandı, ücretsiz katmanda cevap verdi
ISTEK_ZAMAN_ASIMI_SN = 45               # vektör isteği bu sürede yanıt vermezse vazgeç
SOHBET_ZAMAN_ASIMI_SN = 120             # sohbet cevabı yavaş olabiliyor (45 sn yetmedi)
YENIDEN_DENEME_BEKLEME_SN = (2, 5)      # Google "yoğun" (503) derse: 2 sn, sonra 5 sn bekleyip dene
EMBEDDING_MODELI ="gemini-embedding-001"  # listede var (2026-12-15); Faz 6'da denenecek

# --- Maskot ---
MASKOT_GENISLIK_PIKSEL = 16
MASKOT_YUKSEKLIK_PIKSEL = 13
MASKOT_OLCEK = 3                        # tam sayı: 16x13 -> 48x39 (uygulama simgesi boyu), bulanıklaşmaz
KONUM_DOSYASI = VERI_KLASORU / "konum.json"  # maskotun son yeri
SURUKLEME_ESIGI = 5                     # bu kadar pikselden az kıpırdarsa "tık" sayılır

# --- Token çubuğu ---
# Google ücretsiz katmandaki günlük sınırı bize bildirmez; bu sayı TAHMİNİDİR. Gerçek sınırı
# öğrenince (ya da kota hatası alınca) buradan değiştir.
GUNLUK_TOKEN_BUTCESI = 250_000
# Çubuk içi dolmaz; çubuğun KENDİ RENGİ kullanıma göre değişir.
CUBUK_SARI_ESIGI = 0.5                  # kullanım %50'yi geçince sarı
CUBUK_KIRMIZI_ESIGI = 0.8               # %80'i geçince kırmızı
RENK_CUBUK_GRI = "#6B6B7A"              # hiç kullanılmadı
RENK_CUBUK_YESIL = "#4CAF6A"
RENK_CUBUK_SARI = "#E5C03A"
RENK_CUBUK_KIRMIZI = "#E5484D"
CUBUK_GENISLIK_BIRIM = 3                # maskotun sağındaki çubuk, piksel birimiyle (resim 16 birim)
CUBUK_YUKSEKLIK_BIRIM = 7

# --- Arama ---
ARAMA_KOK_UZUNLUGU = 5                  # Türkçe ekleri budamak için kelimenin ilk 5 harfi (işlemler -> işlem)
BM25_K1 = 1.5                           # kelime tekrarının etkisi (yüksek = tekrar daha çok sayılır)
BM25_B = 0.75                           # uzun parçaları ne kadar cezalandıracağı (0 = hiç, 1 = tam)
RRF_K = 60                              # RRF'in "sıra yumuşatma" sayısı (literatürdeki standart değer)
ARAMA_SONUC_SAYISI = 5
GOMME_BOYUTU = 768                      # her kesit için kaç sayılık anlam vektörü
GOMME_TOPLU = 50                        # tek istekte en fazla kaç kesit gömülür
PARCA_BOYUTU = 800                      # bir parçanın yaklaşık karakter sayısı
PARCA_UST_USTE_SATIR = 2                # ardışık parçalar bu kadar satır ortak taşır (bağlam kopmasın)
MAKS_DOSYA_MB = 20                      # bundan büyük dosya reddedilir
MAKS_ACIK_MB = 200                      # Word dosyası (sıkıştırılmış) açılınca bundan büyükse reddedilir
MAKS_METIN_KARAKTER = 5_000_000         # bir dosyadan bundan fazla yazı çıkarsa reddedilir
METIN_UZANTILARI = {".txt", ".md"}
KOD_UZANTILARI = {".py", ".js", ".ts", ".c", ".h", ".cpp", ".java", ".cs", ".html", ".css", ".sql",
                  ".json", ".sh", ".go", ".rs", ".php", ".kt", ".yml", ".yaml"}
ARAMA_ESIGI = 0.0                       # zayıf sonuçlarda normal sohbete dön (Faz 6'da ayarlanır)

# --- Akıllı mod (Faz 7) ---
MAKS_BAGLAM_KARAKTER = 4500             # bir soruyla modele en fazla bu kadar dosya yazısı gider
TAKIP_SORGU_KARAKTER = 300              # takip sorusuna eklenen önceki sorunun en fazla uzunluğu
SORGU_GOMME_ZAMAN_ASIMI_SN = 12         # soruyu vektöre çevirme gecikirse kelime aramasıyla devam et
GOMME_SOGUMA_SN = 180                   # gömme kotası dolunca arka planda bu kadar süre tekrar deneme
GOMME_PARTI_ARASI_MS = 1000             # arka planda iki gömme isteği arasındaki bekleme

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
    ham = dosya.read_bytes()
    # Not Defteri dosya başına görünmez bir işaret (BOM) koyabilir; PowerShell 5 ise UTF-16 yazar.
    kodlama = "utf-16" if ham.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    for satir in ham.decode(kodlama, errors="replace").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        anahtar, deger = satir.split("=", 1)
        if anahtar.strip() == ad:
            deger = deger.strip()
            if deger[:1] in ("'", '"'):
                return deger[1:].split(deger[0])[0]      # tırnak içindeki kısım
            return re.split(r"(?:^|\s)#", deger)[0].strip()   # satır sonundaki "# not" değere girmez
    return None
