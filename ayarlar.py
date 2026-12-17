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

# --- Yerel yapay zeka (Ollama; internet gerekmez) ---
OLLAMA_ADRESI = "http://127.0.0.1:11434"     # yalnız bu bilgisayar
SOHBET_MODELI = "qwen3.5:4b"                 # cevabı yazan model
GOMME_MODELI = "embeddinggemma"              # anlamca yakın parçayı bulan model
OLLAMA_ZAMAN_ASIMI_SN = 180                  # ilk soruda model belleğe yüklenir, uzun sürebilir
OLLAMA_YOKLAMA_SN = 5                        # "Ollama açık mı" bakışı
OLLAMA_BELLEKTE_TUT = "10m"                  # model bu süre boşta kalınca bellekten çıkar
OLLAMA_BAGLAM_TOKEN = 8192
OLLAMA_SICAKLIK = 0.2                        # düşük = uydurmaya daha az yatkın
OLLAMA_EN_FAZLA_CEVAP_TOKEN = 700
MODEL_GECMIS_MESAJ = 4                       # modele konuşmanın en fazla bu kadar son mesajı gider

# --- Kod tamiri (ajan) ---
AJAN_EN_FAZLA_ADIM = 10                      # model en fazla bu kadar araç kullanır, sonra durur
AJAN_TEST_SURE_SN = 60                       # testler bundan uzun sürerse durdurulur
AJAN_BAGLAM_TOKEN = 16384                    # dosya içerikleri sığsın diye sohbetten büyük
AJAN_EN_FAZLA_CEVAP_TOKEN = 2000
AJAN_DUSUNSUN = True                         # ölçümde 30 denemede 26 doğru (kapalıyken 23), 2 kat yavaş
AJAN_EN_FAZLA_KARAKTER = 36_000              # konuşma bunu aşarsa model baş kısmı unutur; dur
AJAN_OKUMA_SATIR = 250                       # dosya_oku bir seferde en fazla bu kadar satır verir
AJAN_OKUMA_KARAKTER = 10_000
AJAN_CIKTI_KARAKTER = 3000                   # test çıktısının modele giden son kısmı
AJAN_TARAMA_SINIRI = 5000                # klasörde en fazla bu kadar öğe taranır
AJAN_MAKS_DOSYA = 200                        # listede en fazla bu kadar dosya
AJAN_ARAMA_SATIR = 40                        # kelime aramasında en fazla bu kadar satır
AJAN_DOSYA_KB = 500                          # bundan büyük dosya okunmaz, değiştirilmez
AJAN_YEDEK_KLASORU = VERI_KLASORU / "yedek_kod"       # değiştirilen dosyaların eski hali

# --- Maskot ---
MASKOT_GENISLIK_PIKSEL = 16
MASKOT_YUKSEKLIK_PIKSEL = 13
MASKOT_OLCEK = 3                        # tam sayı: 16x13 -> 48x39 (uygulama simgesi boyu), bulanıklaşmaz
KONUM_DOSYASI = VERI_KLASORU / "konum.json"  # maskotun son yeri
BALON_KAYMA_MS = 320                     # maskot bırakılınca balonun yanına süzülme süresi
SURUKLEME_ESIGI = 5                     # bu kadar pikselden az kıpırdarsa "tık" sayılır

# --- Arama ---
ARAMA_KOK_UZUNLUGU = 5                  # Türkçe ekleri budamak için kelimenin ilk 5 harfi (işlemler -> işlem)
BM25_K1 = 1.5                           # kelime tekrarının etkisi (yüksek = tekrar daha çok sayılır)
BM25_B = 0.75                           # uzun parçaları ne kadar cezalandıracağı (0 = hiç, 1 = tam)
RRF_K = 60                              # RRF'in "sıra yumuşatma" sayısı (literatürdeki standart değer)
ARAMA_SONUC_SAYISI = 5
GOMME_BOYUTU = 768                      # her kesit için kaç sayılık anlam vektörü
GOMME_TOPLU = 32                        # tek istekte en fazla kaç kesit gömülür
PARCA_BOYUTU = 800                      # bir parçanın yaklaşık karakter sayısı
PARCA_UST_USTE_SATIR = 2                # ardışık parçalar bu kadar satır ortak taşır (bağlam kopmasın)
MAKS_DOSYA_MB = 20                      # bundan büyük dosya reddedilir
MAKS_ACIK_MB = 200                      # Word dosyası (sıkıştırılmış) açılınca bundan büyükse reddedilir
MAKS_METIN_KARAKTER = 5_000_000         # bir dosyadan bundan fazla yazı çıkarsa reddedilir
METIN_UZANTILARI = {".txt", ".md"}
KOD_UZANTILARI = {".py", ".js", ".ts", ".c", ".h", ".cpp", ".java", ".cs", ".html", ".css", ".sql",
                  ".json", ".sh", ".go", ".rs", ".php", ".kt", ".yml", ".yaml"}

# --- Klasörler ve ad ile arama ---
MAKS_TARANAN = 50_000                   # bir klasörden en fazla bu kadar dosya/klasör listelenir
TARAMADA_ATLANAN = {"desktop.ini", "thumbs.db", "node_modules", "__pycache__", "venv"}
TARAMA_TAZELIK_SN = 30                  # sorarken liste bundan eskiyse klasör yeniden taranır
KOPYA_EN_FAZLA_MB = 200                 # bundan büyük dosyalar 'aynı mı' diye karşılaştırılmaz
KOPYA_ARANAN_SONUC = 40                 # en iyi bu kadar sonuç içinde birebir kopya aranır
BULMA_SONUC_SAYISI = 6                  # cevapta en fazla kaç dosya gösterilir
YEREL_KAYNAK_SAYISI = 3                 # eklenen dosyaların içinden en fazla kaç parça gösterilir
# "Aç" yalnız bu türlerde sunulur; program ve betik dosyaları (.exe, .bat, .ps1...) listede yoktur.
# Eski Office ve web dosyaları (.doc, .xls, .html, .svg) kendi programında açılır; içlerindeki makro ya da
# kod için o programın korumasına güvenilir. Diğerlerinde yalnız "Klasörü göster" vardır. Yeni tür eklemeden önce
# "açınca kod çalıştırır mı?" diye sor.
ACILABILIR_UZANTILAR = {
    ".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".odt", ".odp", ".ods", ".rtf",
    ".txt", ".md", ".csv", ".log", ".json", ".yml", ".yaml", ".c", ".h", ".cpp", ".java", ".cs",
    ".sql", ".go", ".rs", ".kt", ".ts", ".css", ".html", ".htm",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg",
    ".mp3", ".wav", ".m4a", ".mp4", ".mkv", ".mov", ".avi",
    ".zip", ".rar", ".7z",
}
MAKS_SLAYT = 2000                       # bir PowerPoint'te okunacak en yüksek slayt numarası

# --- Klasör soruları ("kaç dosya var") ---
KLASOR_SORUSU_EN_FAZLA = 4              # aynı ada uyan en fazla kaç klasör anlatılır
LISTE_EN_FAZLA = 50                     # cevabın altındaki listede en fazla kaç dosya

# --- Resimden yazı okuma (OCR; Windows'un kendi okuyucusu, internet gerekmez) ---
OCR_DILI = "tr"
OCR_EN_FAZLA_KENAR = 2400               # resmin uzun kenarı bundan büyükse küçültülür (piksel)
OCR_EN_FAZLA_SAYFA = 60                 # taranmış bir PDF'ten en fazla bu kadar sayfa okunur
OCR_METINSIZ_ESIGI = 30                 # PDF'te sayfa başına bu kadardan az harf varsa "taranmış" sayılır
OCR_ZAMAN_ASIMI_SN = 600

# --- İçerikte arama ---
ANLAM_ESIGI = 0.43                      # anlam benzerliği bunun altındaysa (kelime de tutmuyorsa) "ilgisiz"
ALINTI_KARAKTER = 220                   # balonda gösterilen parçanın uzunluğu

# --- Akıllı mod (Faz 7) ---
MAKS_BAGLAM_KARAKTER = 4500             # bir soruyla modele en fazla bu kadar dosya yazısı gider
TAKIP_SORGU_KARAKTER = 300              # takip sorusuna eklenen önceki sorunun en fazla uzunluğu
SORGU_GOMME_ZAMAN_ASIMI_SN = 12         # soruyu vektöre çevirme gecikirse kelime aramasıyla devam et
GOMME_SOGUMA_SN = 180                   # gömme sağlayıcısı 'kota doldu' derse bu kadar bekle
GOMME_PARTI_ARASI_MS = 20               # arka planda iki gömme isteği arasındaki bekleme

# --- Renkler (bu projeye özel palet) ---
RENK_ZEMIN = "#18181F"
RENK_YUZEY = "#22222C"
RENK_VURGU = "#8A4FD6"
RENK_VURGU_ACIK = "#B98AF0"
RENK_ATIF = "#FFE08A"                     # cevaptaki kaynak numaraları [1]
RENK_BALON_KULLANICI = "#3A3A4C"         # senin balonun; Morpik'inki RENK_VURGU
BALON_EN_FAZLA_ORAN = 0.85               # bir balon konuşma alanının en fazla bu kadarını kaplar


def maskot_boyutu():
    """Ekrandaki maskot boyutu (genişlik, yükseklik) piksel olarak."""
    return (MASKOT_GENISLIK_PIKSEL * MASKOT_OLCEK, MASKOT_YUKSEKLIK_PIKSEL * MASKOT_OLCEK)
