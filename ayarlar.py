"""Tüm ayarlar tek yerde. Başka dosyalar sayıyı/adı kendi içine gömmez, buradan alır."""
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

# --- Maskot ---
MASKOT_GENISLIK_PIKSEL = 16
MASKOT_YUKSEKLIK_PIKSEL = 13
MASKOT_OLCEK = 3                        # tam sayı: 16x13 -> 48x39 (uygulama simgesi boyu), bulanıklaşmaz
KONUM_DOSYASI = VERI_KLASORU / "konum.json"  # maskotun son yeri
SURUKLEME_ESIGI = 5                     # bu kadar pikselden az kıpırdarsa "tık" sayılır

# --- Token çubuğu ---
# Bulut modeli kaldırıldı; çubuğun anlamı yerel model gelince yeniden konuşulacak.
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

# --- Klasörler ve ad ile arama ---
MAKS_TARANAN = 50_000                   # bir klasörden en fazla bu kadar dosya/klasör listelenir
TARAMADA_ATLANAN = {"desktop.ini", "thumbs.db", "node_modules", "__pycache__", "venv"}
TARAMA_TAZELIK_SN = 30                  # sorarken liste bundan eskiyse klasör yeniden taranır
BULMA_SONUC_SAYISI = 6                  # cevapta en fazla kaç dosya gösterilir
YEREL_KAYNAK_SAYISI = 3                 # eklenen dosyaların içinden en fazla kaç parça gösterilir
# Açınca program gibi çalışan türler: Morpik bunları açmaz, yalnız klasörünü gösterir.
CALISTIRILABILIR_UZANTILAR = {
    ".exe", ".com", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
    ".msi", ".msp", ".scr", ".pif", ".cpl", ".hta", ".jar", ".reg", ".lnk", ".url", ".py", ".pyw",
    ".sh", ".php", ".appref-ms", ".application", ".msc", ".gadget", ".inf", ".scf",
    ".settingcontent-ms",
}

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
RENK_BALON_KULLANICI = "#3A3A4C"         # senin balonun; Morpik'inki RENK_VURGU
BALON_EN_FAZLA_ORAN = 0.85               # bir balon konuşma alanının en fazla bu kadarını kaplar


def maskot_boyutu():
    """Ekrandaki maskot boyutu (genişlik, yükseklik) piksel olarak."""
    return (MASKOT_GENISLIK_PIKSEL * MASKOT_OLCEK, MASKOT_YUKSEKLIK_PIKSEL * MASKOT_OLCEK)
