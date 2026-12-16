"""Sohbet akışı: mesaj -> ara katman -> sağlayıcı -> iz günlüğü. Ekranı bilmez."""
import time

import ayarlar
from core import ara_katman, iz_gunlugu, veritabani
from core.saglayici import Mesaj, SaglayiciHatasi

SISTEM_TALIMATI = (
    "Sen Morpik'sin: kullanıcının masaüstünde yaşayan sevimli bir piksel maskot ve "
    "yardımsever bir asistan. Kullanıcı Türkçe yazarsa Türkçe, kısa ve anlaşılır cevap ver."
)


class Sohbet:
    def __init__(self, saglayici, suzgecler=None, iz_dosyasi=None, depo=None, alan_id=None):
        self.saglayici = saglayici
        self.suzgecler = suzgecler
        self.iz_dosyasi = iz_dosyasi or ayarlar.IZ_GUNLUGU
        self.depo = depo                  # veritabanı (yoksa sohbet yalnız bellekte tutulur)
        self.alan_id = alan_id or (depo.ilk_alan_id() if depo else None)
        self.sohbet_id = None             # ilk mesaj gidene kadar boş sohbet kaydı açılmaz
        self.gecmis = []                  # Mesaj listesi: modele gönderilen konuşma

    # ---------- Hangi sohbetteyiz? ----------
    def yeni_sohbet(self, alan_id=None):
        """Boş bir sohbete geç. Kayıt, ilk mesaj gidince açılır (boş sohbetler birikmesin)."""
        if alan_id:
            self.alan_id = alan_id
        self.sohbet_id = None
        self.gecmis = []

    def ac(self, sohbet_id):
        """Eski bir sohbete dön: mesajlar veritabanından yüklenir ve konuşma kaldığı yerden sürer."""
        self.sohbet_id = sohbet_id
        self.gecmis = self.depo.mesajlari_getir(sohbet_id)
        return list(self.gecmis)

    def _kaydet(self, soru, cevap):
        """Bir soru-cevap çiftini veritabanına yazar (sohbet kaydı yoksa önce açar)."""
        if not self.depo:
            return
        if self.sohbet_id is None:
            self.sohbet_id = self.depo.sohbet_ekle(self.alan_id, veritabani.baslik_uret(soru))
        self.depo.mesaj_ekle(self.sohbet_id, "user", soru)
        self.depo.mesaj_ekle(self.sohbet_id, "model", cevap)

    def gonder(self, kullanici_metni):
        """Kullanıcı mesajını gönderir; cevabı parça parça (metin olarak) üretir.
        Engellenirse ya da hata olursa anlaşılır bir metin üretip biter, çökmez."""
        karar = ara_katman.uygula(kullanici_metni, self.suzgecler)
        if not karar.izin_var:
            yield karar.mesaj
            return

        self.gecmis.append(Mesaj("user", karar.mesaj))
        cevap = []
        giris = cikis = 0
        hata = None
        baslangic = time.perf_counter()
        try:
            for parca in self.saglayici.yanit_akisi(self.gecmis, SISTEM_TALIMATI):
                if parca.metin:
                    cevap.append(parca.metin)
                    yield parca.metin
                if parca.kullanim:
                    giris = parca.kullanim.giris_token
                    cikis = parca.kullanim.cikis_token
        except SaglayiciHatasi as e:
            hata = str(e)
            yield f"\n[{e}]"
        finally:
            iz_gunlugu.kaydet(
                self.iz_dosyasi, self.saglayici.ad, self.saglayici.model,
                time.perf_counter() - baslangic, giris, cikis, hata,
            )

        if cevap:
            tam_cevap = "".join(cevap)
            self.gecmis.append(Mesaj("model", tam_cevap))
            # Cevapsız kalan (hatalı) sorular kaydedilmez: yalnız tamamlanan çiftler saklanır.
            self._kaydet(karar.mesaj, tam_cevap)
        else:
            self.gecmis.pop()  # cevapsız kalan soruyu geçmişte bırakma
