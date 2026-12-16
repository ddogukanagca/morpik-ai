"""Kalıcı hafıza: çalışma alanları, sohbetler ve mesajlar SQLite dosyasında saklanır.

SQLite = tek dosyada duran, kurulum gerektirmeyen küçük veritabanı (Python'la birlikte gelir).
Ekranı bilmez. Yeni sütun/tablo eklemek eski veriyi bozmaz: `user_version` numarası tutulur,
her sürümde yalnızca eksik kısımlar eklenir.
"""
import sqlite3
import threading
import time
from functools import wraps
from pathlib import Path

from core.model.akilli_mod import Kaynak
from core.arama.dosya_bulucu import Bulunan
from core.dosya.klasor_tarama import Oge
from core.dosya.parcalama import Kesit
from core.model.saglayici import Mesaj

SURUM = 5
VARSAYILAN_ALAN = "Genel Sohbet"
BASLIK_UZUNLUGU = 40


# Her eleman bir sürüm adımıdır (1, 2, 3). Eski adımlar DEĞİŞTİRİLMEZ; yenilik sona eklenir.
_SEMALAR = (
    # 1: çalışma alanları ve sohbetler (Faz 4)
    """
                CREATE TABLE IF NOT EXISTS calisma_alani (
                    id INTEGER PRIMARY KEY, ad TEXT NOT NULL UNIQUE, olusturma TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sohbet (
                    id INTEGER PRIMARY KEY,
                    alan_id INTEGER NOT NULL REFERENCES calisma_alani(id) ON DELETE CASCADE,
                    baslik TEXT NOT NULL, olusturma TEXT NOT NULL, guncelleme TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS mesaj (
                    id INTEGER PRIMARY KEY,
                    sohbet_id INTEGER NOT NULL REFERENCES sohbet(id) ON DELETE CASCADE,
                    rol TEXT NOT NULL, metin TEXT NOT NULL, zaman TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS mesaj_sohbet ON mesaj(sohbet_id);
                CREATE INDEX IF NOT EXISTS sohbet_alan ON sohbet(alan_id);
                """,
    # 2: dosyalar ve kesitleri (Faz 5)
    """
                CREATE TABLE IF NOT EXISTS dosya (
                    id INTEGER PRIMARY KEY,
                    alan_id INTEGER NOT NULL REFERENCES calisma_alani(id) ON DELETE CASCADE,
                    ad TEXT NOT NULL, tur TEXT NOT NULL, boyut INTEGER NOT NULL,
                    ozet TEXT NOT NULL, eklenme TEXT NOT NULL,
                    UNIQUE (alan_id, ozet));
                CREATE TABLE IF NOT EXISTS kesit (
                    id INTEGER PRIMARY KEY,
                    dosya_id INTEGER NOT NULL REFERENCES dosya(id) ON DELETE CASCADE,
                    sira INTEGER NOT NULL, metin TEXT NOT NULL,
                    sayfa INTEGER, bas INTEGER, bit INTEGER);
                CREATE INDEX IF NOT EXISTS kesit_dosya ON kesit(dosya_id);
                CREATE INDEX IF NOT EXISTS dosya_alan ON dosya(alan_id);
                """,
    # 3: anlam vektörleri; bir kez hesaplanıp saklanır (Faz 6)
    """
                CREATE TABLE IF NOT EXISTS gomme (
                    kesit_id INTEGER NOT NULL REFERENCES kesit(id) ON DELETE CASCADE,
                    model TEXT NOT NULL, vektor BLOB NOT NULL,
                    PRIMARY KEY (kesit_id, model));
                """,
    # 4: cevapta kullanılan kaynaklar; metin kopyalanır, dosya silinse de eski kart çalışır (Faz 7)
    """
                CREATE TABLE IF NOT EXISTS kaynak (
                    mesaj_id INTEGER NOT NULL REFERENCES mesaj(id) ON DELETE CASCADE,
                    no INTEGER NOT NULL, etiket TEXT NOT NULL, metin TEXT NOT NULL,
                    PRIMARY KEY (mesaj_id, no));
                """,
    # 5: seçilen klasörler, içlerindeki adlar ve cevapta gösterilen dosyalar
    """
                CREATE TABLE IF NOT EXISTS klasor (
                    id INTEGER PRIMARY KEY,
                    alan_id INTEGER NOT NULL REFERENCES calisma_alani(id) ON DELETE CASCADE,
                    yol TEXT NOT NULL, tarama REAL,
                    UNIQUE (alan_id, yol));
                CREATE TABLE IF NOT EXISTS klasor_ogesi (
                    klasor_id INTEGER NOT NULL REFERENCES klasor(id) ON DELETE CASCADE,
                    goreli TEXT NOT NULL, klasor_mu INTEGER NOT NULL, boyut INTEGER NOT NULL,
                    degisme REAL NOT NULL,
                    PRIMARY KEY (klasor_id, goreli));
                CREATE TABLE IF NOT EXISTS bulunan (
                    mesaj_id INTEGER NOT NULL REFERENCES mesaj(id) ON DELETE CASCADE,
                    no INTEGER NOT NULL, yol TEXT NOT NULL, ad TEXT NOT NULL, konum TEXT NOT NULL,
                    klasor_mu INTEGER NOT NULL,
                    PRIMARY KEY (mesaj_id, no));
                """,
)


def _kilitli(fonksiyon):
    """Aynı anda yalnız bir iş parçacığı veritabanına dokunsun (cevap kaydı arka planda yapılır)."""
    @wraps(fonksiyon)
    def sarmal(self, *a, **k):
        with self._kilit:
            return fonksiyon(self, *a, **k)
    return sarmal


def _simdi():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Depo:
    def __init__(self, yol):
        """yol: veritabanı dosyası. ':memory:' verilirse yalnızca bellekte tutulur (testler için)."""
        if str(yol) != ":memory:":
            Path(yol).parent.mkdir(parents=True, exist_ok=True)
        self._kilit = threading.RLock()
        # check_same_thread=False: bağlantı ana iş parçacığında açılır, cevap iş parçacığında da kullanılır.
        self._db = sqlite3.connect(str(yol), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")  # alan silinince sohbetleri de silinsin
        self._surum = 0        # dosyalar her değiştiğinde artar (arama önbelleği buna bakar)
        try:
            self._kur()
        except Exception:
            self._db.close()
            raise

    @_kilitli
    def kapat(self):
        self._db.close()

    # ---------- Kurulum ----------
    def _kur(self):
        surum = self._db.execute("PRAGMA user_version").fetchone()[0]
        if surum > SURUM:
            raise RuntimeError(
                "Veritabanı Morpik'in daha yeni bir sürümüyle oluşturulmuş; uygulamayı güncelle.")
        for no, sema in enumerate(_SEMALAR, start=1):
            if surum < no:
                self._yukselt(no, sema)
        if not self.alanlari_listele():
            self.alan_ekle(VARSAYILAN_ALAN)

    def _yukselt(self, no, sema):
        """Bir sürüm adımı ya bütünüyle uygulanır ya da hiç: yarıda kalırsa veritabanı bozulmaz."""
        try:
            self._db.executescript(f"BEGIN;\n{sema}\nPRAGMA user_version = {no};\nCOMMIT;")
        except sqlite3.Error:
            self._db.rollback()
            raise

    # ---------- Çalışma alanları ----------
    @_kilitli
    def alan_ekle(self, ad):
        ad = ad.strip()
        if not ad:
            raise ValueError("Çalışma alanı adı boş olamaz.")
        with self._db:
            imlec = self._db.execute(
                "INSERT INTO calisma_alani (ad, olusturma) VALUES (?, ?)", (ad, _simdi()))
        return imlec.lastrowid

    @_kilitli
    def alanlari_listele(self):
        return [dict(s) for s in self._db.execute("SELECT * FROM calisma_alani ORDER BY id")]

    @_kilitli
    def ilk_alan_id(self):
        return self.alanlari_listele()[0]["id"]

    @_kilitli
    def alan_sil(self, alan_id):
        """Alanı ve içindeki tüm sohbetleri siler. Son kalan alan silinemez."""
        if len(self.alanlari_listele()) <= 1:
            raise ValueError("Son çalışma alanı silinemez.")
        with self._db:
            self._db.execute("DELETE FROM calisma_alani WHERE id = ?", (alan_id,))
        self._surum += 1

    # ---------- Sohbetler ----------
    @_kilitli
    def sohbet_ekle(self, alan_id, baslik="Yeni sohbet"):
        with self._db:
            return self._sohbet_satiri(alan_id, baslik)

    def _sohbet_satiri(self, alan_id, baslik):
        simdi = _simdi()
        return self._db.execute(
            "INSERT INTO sohbet (alan_id, baslik, olusturma, guncelleme) VALUES (?, ?, ?, ?)",
            (alan_id, baslik, simdi, simdi)).lastrowid

    @_kilitli
    def sohbetleri_listele(self, alan_id):
        """En son konuşulan en üstte."""
        return [dict(s) for s in self._db.execute(
            "SELECT * FROM sohbet WHERE alan_id = ? ORDER BY guncelleme DESC, id DESC", (alan_id,))]

    @_kilitli
    def baslik_guncelle(self, sohbet_id, baslik):
        with self._db:
            self._db.execute("UPDATE sohbet SET baslik = ? WHERE id = ?",
                             (baslik.strip() or "Yeni sohbet", sohbet_id))

    @_kilitli
    def sohbet_sil(self, sohbet_id):
        with self._db:
            self._db.execute("DELETE FROM sohbet WHERE id = ?", (sohbet_id,))

    # ---------- Mesajlar ----------
    @_kilitli
    def mesaj_ekle(self, sohbet_id, rol, metin):
        with self._db:
            self._mesaj_satiri(sohbet_id, rol, metin)

    @_kilitli
    def cift_kaydet(self, alan_id, sohbet_id, baslik, soru, cevap, kaynaklar=(), bulunanlar=()):
        """Soru, cevap ve cevabın kaynaklarını TEK işlemde yazar (sohbet_id None ise sohbeti de açar).
        Sohbet id'si döner."""
        with self._db:
            if sohbet_id is None:
                sohbet_id = self._sohbet_satiri(alan_id, baslik)
            self._mesaj_satiri(sohbet_id, "user", soru)
            mesaj_id = self._mesaj_satiri(sohbet_id, "model", cevap)
            self._db.executemany(
                "INSERT INTO kaynak (mesaj_id, no, etiket, metin) VALUES (?, ?, ?, ?)",
                [(mesaj_id, k.no, k.etiket, k.metin) for k in kaynaklar])
            self._db.executemany(
                "INSERT INTO bulunan (mesaj_id, no, yol, ad, konum, klasor_mu) VALUES (?, ?, ?, ?, ?, ?)",
                [(mesaj_id, n, b.yol, b.ad, b.konum, b.klasor_mu) for n, b in enumerate(bulunanlar, start=1)])
        return sohbet_id

    def _mesaj_satiri(self, sohbet_id, rol, metin):
        simdi = _simdi()
        mesaj_id = self._db.execute(
            "INSERT INTO mesaj (sohbet_id, rol, metin, zaman) VALUES (?, ?, ?, ?)",
            (sohbet_id, rol, metin, simdi)).lastrowid
        self._db.execute("UPDATE sohbet SET guncelleme = ? WHERE id = ?", (simdi, sohbet_id))
        return mesaj_id

    @_kilitli
    def mesajlari_getir(self, sohbet_id):
        return [Mesaj(s["rol"], s["metin"]) for s in self._db.execute(
            "SELECT rol, metin FROM mesaj WHERE sohbet_id = ? ORDER BY id", (sohbet_id,))]

    @_kilitli
    def mesajlari_kaynaklariyla(self, sohbet_id):
        """Eski bir sohbeti ekrana basmak için: [(Mesaj, [Kaynak, ...]), ...]."""
        kaynaklar = {}
        for s in self._db.execute(
                "SELECT k.* FROM kaynak k JOIN mesaj m ON m.id = k.mesaj_id "
                "WHERE m.sohbet_id = ? ORDER BY k.mesaj_id, k.no", (sohbet_id,)):
            kaynaklar.setdefault(s["mesaj_id"], []).append(Kaynak(s["no"], s["etiket"], s["metin"]))
        return [(Mesaj(s["rol"], s["metin"]), kaynaklar.get(s["id"], [])) for s in self._db.execute(
            "SELECT id, rol, metin FROM mesaj WHERE sohbet_id = ? ORDER BY id", (sohbet_id,))]


    @_kilitli
    def bulunanlari_getir(self, sohbet_id):
        """Sohbetteki cevapların gösterdiği dosyalar: {mesajın sohbetteki sırası: [Bulunan, ...]}."""
        sira = {s["id"]: i for i, s in enumerate(self._db.execute(
            "SELECT id FROM mesaj WHERE sohbet_id = ? ORDER BY id", (sohbet_id,)))}
        sonuc = {}
        for s in self._db.execute(
                "SELECT b.* FROM bulunan b JOIN mesaj m ON m.id = b.mesaj_id "
                "WHERE m.sohbet_id = ? ORDER BY b.mesaj_id, b.no", (sohbet_id,)):
            sonuc.setdefault(sira[s["mesaj_id"]], []).append(
                Bulunan(s["yol"], s["ad"], s["konum"], bool(s["klasor_mu"])))
        return sonuc

    # ---------- Seçilen klasörler ----------
    @_kilitli
    def klasor_ekle(self, alan_id, yol):
        """Döndürür: (klasor_id, yeni_mi)."""
        var = self._db.execute(
            "SELECT id FROM klasor WHERE alan_id = ? AND yol = ?", (alan_id, yol)).fetchone()
        if var:
            return var["id"], False
        with self._db:
            return self._db.execute(
                "INSERT INTO klasor (alan_id, yol) VALUES (?, ?)", (alan_id, yol)).lastrowid, True

    @_kilitli
    def klasorleri_listele(self, alan_id):
        return [dict(s) for s in self._db.execute(
            "SELECT k.id, k.yol, k.tarama, (SELECT COUNT(*) FROM klasor_ogesi o "
            "WHERE o.klasor_id = k.id AND o.klasor_mu = 0) AS dosya_sayisi "
            "FROM klasor k WHERE k.alan_id = ? ORDER BY k.id", (alan_id,))]

    @_kilitli
    def klasor_sil(self, klasor_id):
        """Yalnız Morpik'in listesinden çıkarır; diskteki dosyalara dokunmaz."""
        with self._db:
            self._db.execute("DELETE FROM klasor WHERE id = ?", (klasor_id,))

    @_kilitli
    def klasor_icerigi_yaz(self, klasor_id, ogeler, zaman):
        with self._db:
            if not self._db.execute("UPDATE klasor SET tarama = ? WHERE id = ?", (zaman, klasor_id)).rowcount:
                return       # tarama sürerken klasör listeden çıkarılmış
            self._db.execute("DELETE FROM klasor_ogesi WHERE klasor_id = ?", (klasor_id,))
            self._db.executemany(
                "INSERT OR REPLACE INTO klasor_ogesi (klasor_id, goreli, klasor_mu, boyut, degisme) "
                "VALUES (?, ?, ?, ?, ?)",
                [(klasor_id, o.goreli, o.klasor_mu, o.boyut, o.degisme) for o in ogeler])

    @_kilitli
    def klasor_ogeleri(self, alan_id):
        """[(kök klasör yolu, Oge), ...]"""
        return [(s["yol"], Oge(s["goreli"], bool(s["klasor_mu"]), s["boyut"], s["degisme"]))
                for s in self._db.execute(
                    "SELECT k.yol, o.* FROM klasor_ogesi o JOIN klasor k ON k.id = o.klasor_id "
                    "WHERE k.alan_id = ?", (alan_id,))]

    # ---------- Dosyalar ve kesitleri (Faz 5) ----------
    @_kilitli
    def dosya_ekle(self, alan_id, ad, tur, boyut, ozet, kesitler):
        """Dosyayı ve kesitlerini tek işlemde kaydeder. Aynı içerik bu alanda zaten varsa
        yenisini açmaz. Döndürür: (dosya_id, yeni_mi)."""
        var = self._db.execute(
            "SELECT id FROM dosya WHERE alan_id = ? AND ozet = ?", (alan_id, ozet)).fetchone()
        if var:
            return var["id"], False
        with self._db:   # hata olursa yarım dosya kalmasın: ya hepsi yazılır ya hiçbiri
            dosya_id = self._db.execute(
                "INSERT INTO dosya (alan_id, ad, tur, boyut, ozet, eklenme) VALUES (?, ?, ?, ?, ?, ?)",
                (alan_id, ad, tur, boyut, ozet, _simdi())).lastrowid
            self._db.executemany(
                "INSERT INTO kesit (dosya_id, sira, metin, sayfa, bas, bit) VALUES (?, ?, ?, ?, ?, ?)",
                [(dosya_id, k.sira, k.metin, k.sayfa, k.bas, k.bit) for k in kesitler])
        self._surum += 1
        return dosya_id, True

    @_kilitli
    def dosyalari_listele(self, alan_id):
        return [dict(s) for s in self._db.execute(
            "SELECT d.id, d.ad, d.tur, d.boyut, d.eklenme, COUNT(k.id) AS kesit_sayisi "
            "FROM dosya d LEFT JOIN kesit k ON k.dosya_id = d.id "
            "WHERE d.alan_id = ? GROUP BY d.id ORDER BY d.id", (alan_id,))]

    @_kilitli
    def dosya_sil(self, dosya_id):
        with self._db:
            self._db.execute("DELETE FROM dosya WHERE id = ?", (dosya_id,))
        self._surum += 1

    @_kilitli
    def icerik_surumu(self):
        """Dosyalar değiştiyse farklı bir değer döner. İkinci parça, BAŞKA bir programın
        (ör. eval/ara.py) aynı veritabanına yazdığını da gösterir."""
        return self._surum, self._db.execute("PRAGMA data_version").fetchone()[0]

    @_kilitli
    def gommesiz_kesitler(self, alan_id, model, boyut=None):
        """Bu modelle (ve istenen boyutta) henüz vektörü çıkarılmamış kesitler: [(kesit_id, metin), ...].
        boyut verilirse farklı uzunluktaki eski vektörler de "eksik" sayılır ve yeniden çıkarılır."""
        return [(s["id"], s["metin"]) for s in self._db.execute(
            "SELECT k.id, k.metin FROM kesit k JOIN dosya d ON d.id = k.dosya_id "
            "WHERE d.alan_id = ? AND NOT EXISTS "
            "(SELECT 1 FROM gomme g WHERE g.kesit_id = k.id AND g.model = ? "
            "AND (? IS NULL OR length(g.vektor) = ? * 4)) ORDER BY k.id",
            (alan_id, model, boyut, boyut))]

    @_kilitli
    def gomme_kaydet(self, model, ciftler):
        """ciftler: [(kesit_id, vektor_baytlari), ...]. Tek işlemde yazılır."""
        with self._db:
            self._db.executemany(
                # Gömme sürerken dosya silinmiş olabilir: artık olmayan kesit atlanır.
                "INSERT OR REPLACE INTO gomme (kesit_id, model, vektor) "
                "SELECT id, ?, ? FROM kesit WHERE id = ?",
                [(model, bayt, kid) for kid, bayt in ciftler])

    @_kilitli
    def gommeleri_getir(self, alan_id, model):
        """Alandaki kesitlerin vektörleri: {kesit_id: vektor_baytlari}."""
        return {s["kesit_id"]: s["vektor"] for s in self._db.execute(
            "SELECT g.kesit_id, g.vektor FROM gomme g JOIN kesit k ON k.id = g.kesit_id "
            "JOIN dosya d ON d.id = k.dosya_id WHERE d.alan_id = ? AND g.model = ?", (alan_id, model))}

    @_kilitli
    def kesitleri_getir(self, alan_id):
        """Alandaki tüm dosyaların kesitleri (arama motoru bunları tarayacak)."""
        return [Kesit(s["metin"], s["ad"], s["tur"], s["sayfa"], s["bas"], s["bit"], s["sira"], s["id"])
                for s in self._db.execute(
                    "SELECT k.*, d.ad, d.tur FROM kesit k JOIN dosya d ON d.id = k.dosya_id "
                    "WHERE d.alan_id = ? ORDER BY d.id, k.sira", (alan_id,))]


def baslik_uret(ilk_mesaj):
    """İlk kullanıcı mesajından kısa bir sohbet başlığı üretir."""
    tek_satir = " ".join(ilk_mesaj.split())
    if len(tek_satir) <= BASLIK_UZUNLUGU:
        return tek_satir
    return tek_satir[:BASLIK_UZUNLUGU].rstrip() + "…"
