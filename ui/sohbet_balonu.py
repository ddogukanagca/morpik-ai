"""Sohbet balonu: mesaj yazılan, cevabın parça parça aktığı koyu pencere.
Solda açılıp kapanan bir geçmiş paneli vardır. Her sohbetin klasör ve dosyaları kendine aittir."""
import threading
import time
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QThread, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

import ayarlar
from core.arama import gommeleme
from core.dosya import ac, dosya_ekleme, dosya_okuyucu
from core.model import akilli_mod
from core.dosya.dosya_okuyucu import DosyaHatasi
from core.veritabani import TUM
from ui import tanitim
from ui.acilir_metin import AcilirMetin
from ui.gomme_isi import GommeIsi
from ui.gorunum import ikon
from ui.indeks_isi import IndeksIsi
from ui.yazisma import Yazisma

PANEL_GENISLIGI = 190


class CevapIsi(QThread):
    """Modelden cevap beklemek saniyeler sürer. Bunu ana (ekran) iş parçacığında yapsaydık
    pencere donardı. O yüzden ayrı bir iş parçacığında (thread) çalışır, parçaları sinyalle yollar."""
    parca_geldi = Signal(str)

    def __init__(self, sohbet, metin):
        super().__init__()
        self._sohbet = sohbet
        self._metin = metin

    def run(self):
        akis = self._sohbet.gonder(self._metin)
        try:
            for parca in akis:
                if self.isInterruptionRequested():   # uygulama kapanıyor
                    break
                self.parca_geldi.emit(parca)
        except Exception as e:  # beklenmedik bir şey olsa da sessizce kaybolmasın
            self.parca_geldi.emit(f"\n[Beklenmedik hata: {type(e).__name__}]")
        finally:
            akis.close()


class DosyaIsi(QThread):
    """Büyük bir PDF okumak birkaç saniye sürebilir; pencere donmasın diye ayrı iş parçacığında çalışır."""
    sonuc_geldi = Signal(str)

    def __init__(self, depo, alan_id, yollar):
        super().__init__()
        self._depo, self.alan_id, self._yollar = depo, alan_id, yollar

    def run(self):
        for yol in self._yollar:
            if self.isInterruptionRequested():
                return
            try:
                s = dosya_ekleme.dosya_ekle(self._depo, self.alan_id, yol)
                self.sonuc_geldi.emit(dosya_ekleme.mesaj(s))
            except DosyaHatasi as e:
                self.sonuc_geldi.emit(str(e))
            except Exception as e:  # beklenmedik bir şey olsa da uygulama çökmesin
                self.sonuc_geldi.emit(f"{Path(yol).name} eklenemedi ({type(e).__name__}).")


STIL = f"""
QWidget#balon {{ background: {ayarlar.RENK_ZEMIN}; border: 2px solid {ayarlar.RENK_VURGU}; }}
QLineEdit, QListWidget {{
    background: {ayarlar.RENK_YUZEY}; color: #ECE8F5; border: none; padding: 6px;
    selection-background-color: {ayarlar.RENK_VURGU};
}}
QScrollArea#yazisma {{ background: {ayarlar.RENK_YUZEY}; border: none; }}
QWidget#yazismaIci {{ background: {ayarlar.RENK_YUZEY}; }}
QFrame#benim {{ background: {ayarlar.RENK_BALON_KULLANICI}; border-radius: 10px; }}
QFrame#morpik {{ background: {ayarlar.RENK_VURGU}; border-radius: 10px; }}
QFrame#benim QLabel {{ color: #ECE8F5; selection-background-color: {ayarlar.RENK_VURGU}; }}
QFrame#ek {{ background: {ayarlar.RENK_BALON_KULLANICI}; border-radius: 10px; }}
QFrame#ek QLabel {{ color: #ECE8F5; }}
QPushButton#ok {{ background: transparent; color: {ayarlar.RENK_VURGU_ACIK}; padding: 2px 4px; }}
QPushButton#ok:hover {{ background: {ayarlar.RENK_BALON_KULLANICI}; color: white; }}
QFrame#morpik QLabel {{ color: #FFFFFF; selection-background-color: {ayarlar.RENK_ZEMIN}; }}
QListWidget::item {{ padding: 6px; }}
QListWidget::item:selected {{ background: {ayarlar.RENK_VURGU}; color: white; }}
QLabel {{ color: {ayarlar.RENK_VURGU_ACIK}; }}
QPushButton {{ background: {ayarlar.RENK_VURGU}; color: white; border: none; padding: 6px 12px; }}
QPushButton:hover {{ background: {ayarlar.RENK_VURGU_ACIK}; color: {ayarlar.RENK_ZEMIN}; }}
QPushButton:disabled {{ background: {ayarlar.RENK_YUZEY}; color: #777; }}
QPushButton#duz {{ background: {ayarlar.RENK_YUZEY}; }}
QPushButton#duz:hover {{ background: {ayarlar.RENK_VURGU}; color: white; }}
QMenu {{ background: {ayarlar.RENK_YUZEY}; color: #ECE8F5; }}
QMenu::item:selected {{ background: {ayarlar.RENK_VURGU}; }}
"""


class SohbetBalonu(QWidget):
    kapandi = Signal()

    def __init__(self, sohbet=None, baslangic_hatasi=None):
        super().__init__()
        self.setObjectName("balon")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setStyleSheet(STIL)
        self.resize(380, 420)   # içerik en az ~362 piksel ister; bundan küçük yazılırsa Qt kendisi büyütür
        self._sohbet = sohbet
        self._is = None
        self._panel_acik = False
        self._panel_kaymasi = 0      # panel açılınca balon sola ne kadar kaydı
        self._dosya_mesajlari = []
        self._kaynaklar = []         # ekrandaki kartların kaynakları; link "kaynak:3" -> 3. eleman
        self._bulunanlar = []        # ekrandaki dosya bağlantılarının yolları; "ac:3" -> 3. yol
        self._indeks_isi = None
        self._indeks_bekleyen = []   # sırada okunacak alanlar
        self._acilir = AcilirMetin() # kaynak metni ve röntgen aynı küçük pencerede açılır
        akilli = getattr(sohbet, "akilli", None)
        self._gomme = akilli.motor.gomme if akilli else None
        self._gomme_isi = None
        self._gomme_bekleyen = []
        self._soguma = gommeleme.Soguma(ayarlar.GOMME_SOGUMA_SN)
        self._kapaniyor = False
        self._kayma = QPropertyAnimation(self, b"pos", self)     # maskotun yanına yumuşakça gitmek için
        self._kayma.setDuration(ayarlar.BALON_KAYMA_MS)
        self._kayma.setEasingCurve(QEasingCurve.InOutCubic)

        # ---------- Sağ taraf: yazışma ----------
        self._panel_dugmesi = QPushButton(ikon("history"), "")
        self._panel_dugmesi.setToolTip("Sohbet geçmişi")
        self._panel_dugmesi.setObjectName("duz")
        self._panel_dugmesi.clicked.connect(self.paneli_ac_kapat)
        self._gecmis = Yazisma()
        self._gecmis.baglanti.connect(self._baglanti_tiklandi)
        self._cevap_balonu = None    # o an içine yazılan Morpik balonu
        self._rontgen_dugmesi = QPushButton("Röntgen")
        self._rontgen_dugmesi.setToolTip("Son soruda hangi parçalar neden bulundu?")
        self._rontgen_dugmesi.setObjectName("duz")
        self._rontgen_dugmesi.clicked.connect(self._rontgen_ac)
        self._rontgen_dugmesi.hide()
        self._durum = QLabel("")
        self._durum.setWordWrap(True)
        self._giris = QLineEdit()
        self._giris.setPlaceholderText("Morpik'e bir şey yaz…")
        self._giris.returnPressed.connect(self._gonder)
        self._buton = QPushButton(ikon("send", "#FFFFFF"), "")
        self._buton.setToolTip("Gönder")
        self._buton.clicked.connect(self._gonder)
        self._bilgi = QPushButton("?")
        self._bilgi.setToolTip(tanitim.BASLIK)
        self._bilgi.setObjectName("duz")
        self._bilgi.clicked.connect(lambda: self._acilir_goster(tanitim.BASLIK, tanitim.METIN, 500))
        self._kapsam = QLabel("")    # bu sohbetin hangi klasör ve dosyalarda aradığı
        self._kapsam.setTextFormat(Qt.PlainText)
        self._kapsam.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # uzun ad balonu genişletmesin
        self._arti = QPushButton(ikon("add", "#FFFFFF"), "")
        self._arti.setToolTip("Dosya, klasör ya da fotoğraf ekle")
        self._arti.clicked.connect(self._arti_menusu)

        alt = QHBoxLayout()
        alt.addWidget(self._arti)
        alt.addWidget(self._giris)
        alt.addWidget(self._buton)
        alt.addWidget(self._bilgi)
        sag = QVBoxLayout()
        ust = QHBoxLayout()
        ust.addWidget(self._panel_dugmesi)
        ust.addWidget(self._kapsam, 1)
        ust.addWidget(self._rontgen_dugmesi)
        sag.addLayout(ust)
        sag.addWidget(self._gecmis)
        sag.addWidget(self._durum)
        sag.addLayout(alt)

        # ---------- Sol taraf: geçmiş paneli (başta gizli) ----------
        self._panel = QWidget()
        self._panel.setFixedWidth(PANEL_GENISLIGI)
        self._yeni_dugmesi = QPushButton(ikon("add", "#FFFFFF"), " Yeni sohbet")
        self._yeni_dugmesi.clicked.connect(self._yeni_sohbet)
        self._liste = QListWidget()
        self._liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._liste.setTextElideMode(Qt.ElideRight)   # uzun başlık "…" ile kısalır
        self._liste.itemClicked.connect(self._sohbet_secildi)
        self._liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self._liste.customContextMenuRequested.connect(self._liste_menusu)
        sol = QVBoxLayout(self._panel)
        sol.setContentsMargins(0, 0, 0, 0)
        sol.addWidget(self._yeni_dugmesi)
        sol.addWidget(self._liste)
        self._panel.hide()
        self.setAcceptDrops(True)   # dosyayı balonun üzerine sürükleyip bırakabilmek için
        self._dosya_isi = None

        duzen = QHBoxLayout(self)
        duzen.addWidget(self._panel)
        duzen.addLayout(sag, 1)

        self._depo = getattr(sohbet, "depo", None)
        if self._depo is None:
            self._panel_dugmesi.hide()   # veritabanı yoksa geçmiş paneli de yok
            self._arti.hide()
        if baslangic_hatasi:
            self._gecmis.balon_ekle(False, f"[{baslangic_hatasi}]")
            self._giris.setEnabled(False)
            self._buton.setEnabled(False)
        if self._depo is not None:   # klasörlerde değişen dosya, vektörü eksik parça varsa tamamla
            self._indeksleri_tazele(en_eski_sn=0)
            self._kapsami_yaz()

    # ---------- Gösterme ----------
    def maskotun_yanina_ac(self, maskot, ekran_alani):
        self.maskotu_izle(maskot, ekran_alani)
        self.show()
        self.activateWindow()
        self._giris.setFocus()
        self._modeli_isit()

    def maskotu_izle(self, maskot, ekran_alani, yumusak=False):
        """Balonu maskotun üstüne (sığmazsa altına) yerleştirir, ekran dışına taşırmaz."""
        sol, ust, gen, yuk = ekran_alani
        x = maskot.x() + maskot.width() - self.width()
        y = maskot.y() - self.height() - 8
        if y < ust:
            y = maskot.y() + maskot.height() + 8
        x = max(sol, min(x, sol + gen - self.width()))
        y = max(ust, min(y, ust + yuk - self.height()))
        self._kayma.stop()
        if yumusak and self.isVisible():
            self._kayma.setStartValue(self.pos())
            self._kayma.setEndValue(QPoint(x, y))
            self._kayma.start()
        else:
            self.move(x, y)
        if self._panel_acik:     # yeni yerde açıldı: kapanınca sağ kenar yine sabit kalsın
            self._panel_kaymasi = self.width() - self._kapali_genislik

    def _modeli_isit(self):
        """Sohbet açılınca modeli arka planda belleğe aldırır. Qt iş parçacığı değil: kapanışı tutmaz."""
        isit = getattr(getattr(self._sohbet, "saglayici", None), "isit", None)
        if isit:
            threading.Thread(target=isit, daemon=True).start()

    def ac_kapat(self, maskot, ekran_alani):
        if self.isVisible():
            self.hide()
        else:
            self.maskotun_yanina_ac(maskot, ekran_alani)

    # ---------- Geçmiş paneli ----------
    def paneli_ac_kapat(self):
        """Paneli açar/kapatır. Balonun SAĞ kenarı yerinde kalır, sol tarafa doğru büyür."""
        if self._kayma.state() == QPropertyAnimation.Running:    # önce yerine otursun
            self._kayma.stop()
            self.move(self._kayma.endValue())
        self._panel_acik = not self._panel_acik
        if self._panel_acik:
            self._kapali_genislik = self.width()      # kapanınca tam bu genişliğe döneriz
            self._panel.show()
            self._liste_yenile()
            eski_x = self.x()
            self.resize(self._kapali_genislik + PANEL_GENISLIGI + 12, self.height())
            self.move(eski_x - (self.width() - self._kapali_genislik), self.y())  # sağ kenar sabit
            self._ekrana_sigdir()
            self._panel_kaymasi = eski_x - self.x()   # ekran kenarında daha az kaymış olabilir
        else:
            self._panel.hide()
            self.resize(self._kapali_genislik, self.height())
            self.move(self.x() + self._panel_kaymasi, self.y())

    def _ekrana_sigdir(self):
        ekran = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        x = max(ekran.left(), min(self.x(), ekran.right() - self.width() + 1))
        self.move(x, self.y())

    def _liste_yenile(self):
        self._liste.clear()
        for s in self._depo.tum_sohbetler():
            oge = QListWidgetItem(s["baslik"])
            oge.setData(Qt.UserRole, s["id"])
            oge.setToolTip("\n".join(self._eklenenler(s["alan_id"])) or s["baslik"])
            self._liste.addItem(oge)
            if s["id"] == self._sohbet.sohbet_id:
                self._liste.setCurrentItem(oge)

    def _eklenenler(self, alan_id):
        """Sohbete eklenmiş klasör ve dosyaların kısa adları."""
        return ([f"📁 {Path(k['yol']).name or k['yol']}" for k in self._depo.klasorleri_listele(alan_id)]
                + [f"📄 {d['ad']}" for d in self._depo.dosyalari_listele(alan_id)])

    def _kapsami_yaz(self):
        if self._depo is None:
            return
        adlar = self._eklenenler(self._sohbet.alan_id)
        genel = self._eklenenler(TUM) if not adlar else []
        if genel:        # bu sohbete bir şey eklenmedi: eklenen her şeyde aranır
            self._kapsam.setText("📚 Tüm klasörler")
            adlar = genel
        elif not adlar:
            self._kapsam.setText("Klasör yok · + ile ekle")
        else:
            ek = f"  +{len(adlar) - 2}" if len(adlar) > 2 else ""
            self._kapsam.setText("  ".join(adlar[:2]) + ek)
        self._kapsam.setToolTip("\n".join(adlar))

    def _indeksleri_tazele(self, en_eski_sn=None):
        """Bu sohbetin aradığı her yerin klasörlerini arka planda tarar ve okur."""
        alan_id = self._sohbet.alan_id
        for a in (self._depo.dolu_alanlar() if self._depo.alan_bos_mu(alan_id) else [alan_id]):
            self.indeks_iste(a, en_eski_sn)

    def _mesgul(self):
        return bool(self._is and self._is.isRunning())

    def _gecmisi_kilitle(self, kilitli):
        """Cevap gelirken sohbet değiştirilemez (düğmeler soluk görünür)."""
        for w in (self._yeni_dugmesi, self._liste):
            w.setEnabled(not kilitli)

    def _yeni_sohbet(self):
        if self._mesgul():
            return
        self._sohbet.yeni_sohbet(self._depo.bos_alan())
        self._ekrani_temizle()
        self._kapsami_yaz()
        self._durum.setText("")
        self._indeksleri_tazele()
        self._liste.clearSelection()
        self._giris.setFocus()

    def _sohbet_secildi(self, oge):
        if self._mesgul():
            return
        sohbet_id = oge.data(Qt.UserRole)
        self._sohbet.ac(sohbet_id)
        self._ekrani_temizle()
        self._kapsami_yaz()
        self._durum.setText("")
        bulunanlar = self._depo.bulunanlari_getir(sohbet_id)
        for i, (m, kaynaklar) in enumerate(self._depo.mesajlari_kaynaklariyla(sohbet_id)):
            balon = self._gecmis.balon_ekle(m.rol == "user", m.metin)
            self._ekleri_yaz(balon, bulunanlar.get(i, []), kaynaklar)
        self._indeksleri_tazele()

    def _liste_menusu(self, nokta):
        oge = self._liste.itemAt(nokta)
        if not oge or self._mesgul():
            return
        menu = QMenu(self)
        sohbet_id = oge.data(Qt.UserRole)   # menü açıkken liste yenilenirse `oge` yok olur
        menu.addAction(ikon("delete"), "Sohbeti sil", lambda: self._sohbet_sil(sohbet_id))
        menu.exec(self._liste.mapToGlobal(nokta))
        menu.deleteLater()

    def _sohbet_sil(self, sohbet_id):
        alan_id = self._depo.sohbet_alani(sohbet_id)
        for isi in (self._indeks_isi, self._dosya_isi, self._gomme_isi):
            if isi and isi.isRunning() and getattr(isi, "alan_id", None) == alan_id:
                isi.requestInterruption()
        self._indeks_bekleyen = [(a, e) for a, e in self._indeks_bekleyen if a != alan_id]
        self._gomme_bekleyen = [a for a in self._gomme_bekleyen if a != alan_id]
        acik = sohbet_id == self._sohbet.sohbet_id
        self._depo.sohbeti_kaldir(sohbet_id)
        if acik:                                  # açık olanı sildiysek boş sohbete geç
            self._yeni_sohbet()
        self._kapsami_yaz()                       # "Tüm klasörler" listesi de değişmiş olabilir
        self._liste_yenile()

    # ---------- "+" menüsü ----------
    def _ekleme_menusu(self):
        """Ekleme seçenekleri ve eklenmiş olanları listeden çıkarma."""
        menu = QMenu(self)
        menu.addAction(ikon("attach_file"), "Dosya ekle…", self._dosya_sec)
        menu.addAction(ikon("add"), "Klasör ekle…", self._klasor_sec)
        menu.addAction(ikon("add"), "Fotoğraf ekle…", self._fotograf_sec)
        klasorler = self._depo.klasorleri_listele(self._sohbet.alan_id)
        dosyalar = self._depo.dosyalari_listele(self._sohbet.alan_id)
        if klasorler or dosyalar:
            menu.addSeparator()
        mesgul = self._mesgul()
        for k in klasorler:
            ad = Path(k["yol"]).name or k["yol"]
            alt = menu.addMenu(f"📁 {ad}  ({k['dosya_sayisi']} dosya)")
            alt.setEnabled(not mesgul)
            alt.addAction(k["yol"]).setEnabled(False)
            alt.addAction(ikon("delete"), "Listeden çıkar (dosyalar silinmez)",
                          lambda kimlik=k["id"]: self._klasor_sil(kimlik))
        for d in dosyalar:
            alt = menu.addMenu(f"📄 {d['ad']}")
            alt.addAction(ikon("delete"), "Dosyayı kaldır", lambda kimlik=d["id"]: self._dosya_sil(kimlik))
        return menu

    def _arti_menusu(self):
        menu = self._ekleme_menusu()
        ust = self._arti.mapToGlobal(QPoint(0, 0))
        menu.exec(ust - QPoint(0, menu.sizeHint().height() + 2))     # düğmenin üstüne doğru açılır
        menu.deleteLater()

    # ---------- Klasörler ----------
    def _klasor_sec(self):
        yol = QFileDialog.getExistingDirectory(self, "Morpik'in arayacağı klasör")
        if yol:
            self._klasorleri_ekle([yol])

    def _klasorleri_ekle(self, yollar):
        if self._depo is None:
            return
        alan_id = self._sohbet.alan_id
        for yol in yollar:
            self._depo.klasor_ekle(alan_id, str(Path(yol).resolve()))
        self._sohbete_islendi(yollar[0])
        self._durum.setText("Klasör taranıyor…")
        self.indeks_iste(alan_id)

    def _sohbete_islendi(self, ilk_yol):
        """Bir şey eklenen sohbet, henüz mesaj yazılmasa da geçmişte adıyla görünür."""
        self._sohbet.kaydi_ac(Path(ilk_yol).name or str(ilk_yol))
        self._kapsami_yaz()
        if self._panel_acik:
            self._liste_yenile()

    # ---------- Klasör içeriği (arka planda) ----------
    def indeks_iste(self, alan_id, en_eski_sn=None):
        """Alanın klasörlerini tarar, yeni/değişen dosyaların içini okur. Aynı anda tek iş çalışır."""
        if self._depo is None or self._kapaniyor:
            return
        if alan_id not in [a for a, _ in self._indeks_bekleyen]:
            self._indeks_bekleyen.append((alan_id, en_eski_sn))
        self._indeks_baslat()

    def _indeks_baslat(self):
        if self._kapaniyor or not self._indeks_bekleyen or self._indeks_isi is not None:
            return
        alan_id, en_eski_sn = self._indeks_bekleyen.pop(0)
        self._indeks_isi = IndeksIsi(self._depo, alan_id, en_eski_sn)
        self._indeks_isi.ilerleme.connect(self._indeks_ilerledi)
        self._indeks_isi.finished.connect(self._indeks_bitti)
        self._indeks_isi.start()

    def _indeks_ilerledi(self, sira, toplam):
        if not self._mesgul():
            self._durum.setText(f"Dosyaların içi okunuyor: {sira}/{toplam}")

    def _indeks_bitti(self):
        isi, self._indeks_isi = self._indeks_isi, None
        isi.wait()
        if isi.isInterruptionRequested():      # sohbeti silindi: sonucu kimseye söyleme
            self._durum.setText("")
            self._indeks_baslat()
            return
        if isi.hata and not self._mesgul():
            self._durum.setText(f"Klasör okunamadı ({isi.hata}).")
        elif isi.durum and (isi.durum.okunan or isi.durum.okunamayan) and not self._mesgul():
            okunan, okunamayan = self._depo.icerik_sayilari(isi.alan_id)
            ek = f" {okunamayan} dosyanın içinde yazı yok ya da okunamadı." if okunamayan else ""
            self._durum.setText(f"{okunan} dosyanın içi hazır.{ek}")
        elif not self._mesgul() and self._durum.text().startswith(("Klasör taranıyor", "Dosyaların içi")):
            self._durum.setText("")            # okunacak yeni bir şey yoktu
        self.gomme_iste(isi.alan_id)
        self._indeks_baslat()

    def _klasor_sil(self, klasor_id):
        self._depo.klasor_sil(klasor_id)
        self._kapsami_yaz()
        self._durum.setText("Klasör listeden çıkarıldı.")

    # ---------- Dosyalar ----------
    def _dosya_sec(self):
        uzantilar = " ".join(f"*{u}" for u in sorted(dosya_okuyucu.desteklenen_uzantilar()))
        yollar, _ = QFileDialog.getOpenFileNames(self, "Dosya ekle", "", f"Desteklenen dosyalar ({uzantilar})")
        if yollar:
            self._dosyalari_ekle(yollar)

    def _dosyalari_ekle(self, yollar):
        if self._depo is None:
            return
        if self._dosya_isi and self._dosya_isi.isRunning():
            self._durum.setText("Önceki dosyalar okunuyor; bitince tekrar ekle.")
            return
        self._dosya_mesajlari = []
        self._durum.setText("Dosya okunuyor…")
        self._sohbet.kaydi_ac(Path(yollar[0]).name)
        if self._panel_acik:
            self._liste_yenile()
        self._dosya_isi = DosyaIsi(self._depo, self._sohbet.alan_id, yollar)
        self._dosya_isi.sonuc_geldi.connect(self._dosya_sonucu)
        alan_id = self._dosya_isi.alan_id
        isi = self._dosya_isi
        isi.finished.connect(lambda: isi.wait())
        isi.finished.connect(lambda: isi.isInterruptionRequested() or self.gomme_iste(alan_id))
        isi.finished.connect(self._kapsami_yaz)
        self._dosya_isi.start()

    def _dosya_sonucu(self, mesaj):
        if self._dosya_isi and self._dosya_isi.isInterruptionRequested():   # sohbeti silindi
            return
        self._dosya_mesajlari.append(mesaj)
        self._durum.setText("\n".join(self._dosya_mesajlari))

    def _dosya_sil(self, dosya_id):
        self._depo.dosya_sil(dosya_id)
        self._kapsami_yaz()
        self._durum.setText("Dosya kaldırıldı.")

    def _fotograf_sec(self):
        uzantilar = " ".join(f"*{u}" for u in sorted(dosya_okuyucu.RESIM_UZANTILARI))
        yollar, _ = QFileDialog.getOpenFileNames(self, "Fotoğraf ekle", "", f"Resimler ({uzantilar})")
        if yollar:
            self._dosyalari_ekle(yollar)

    def dragEnterEvent(self, olay):
        if self._depo is not None and olay.mimeData().hasUrls():
            olay.acceptProposedAction()

    def dropEvent(self, olay):
        yollar = [u.toLocalFile() for u in olay.mimeData().urls() if u.isLocalFile()]
        if not yollar:
            return
        olay.acceptProposedAction()
        klasorler = [y for y in yollar if Path(y).is_dir()]
        if klasorler:
            self._klasorleri_ekle(klasorler)
        if len(klasorler) < len(yollar):
            self._dosyalari_ekle([y for y in yollar if y not in klasorler])

    # ---------- Anlam vektörleri (arka planda) ----------
    def gomme_iste(self, alan_id):
        """Alanın vektörü eksik parçalarını arka planda çıkarır. Aynı anda tek iş çalışır."""
        if self._gomme is None or self._kapaniyor:
            return
        if alan_id not in self._gomme_bekleyen:
            self._gomme_bekleyen.append(alan_id)
        self._gomme_baslat()

    def _gomme_baslat(self):
        if self._kapaniyor or not self._gomme_bekleyen or self._gomme_isi is not None:
            return
        if not self._soguma.hazir():     # kota yeni doldu: şimdilik kelime araması yeter
            self._gomme_bekleyen.clear()
            return
        self._gomme_isi = GommeIsi(self._depo, self._gomme, self._gomme_bekleyen.pop(0), self._mesgul)
        self._gomme_isi.finished.connect(self._gomme_bitti)
        self._gomme_isi.start()

    def _gomme_bitti(self):
        isi, self._gomme_isi = self._gomme_isi, None
        isi.wait()
        durum = isi.durum
        if durum and durum.kota_doldu:
            self._soguma.baslat()
        self._gomme_baslat()

    # ---------- Kaynak kartları ve röntgen ----------
    def _ekrani_temizle(self):
        self._gecmis.temizle()
        self._kaynaklar = []
        self._bulunanlar = []
        self._rontgen_dugmesi.hide()

    def _ekleri_yaz(self, balon, bulunanlar, kaynaklar):
        """Dosyalar ve kaynaklar balonun altındaki okun içine girer; ekran kalabalıklaşmaz."""
        parcalar = []
        if bulunanlar:
            parcalar.append(f"{len(bulunanlar)} {'klasör' if all(b.klasor_mu for b in bulunanlar) else 'dosya'}")
        if kaynaklar:
            parcalar.append(f"{len(kaynaklar)} kaynak")
        if not parcalar:
            return
        ek = self._gecmis.ek_ekle(balon, " · ".join(parcalar))
        self._dosya_satirlarini_yaz(ek, bulunanlar)
        self._kartlari_yaz(ek, kaynaklar)

    def _kartlari_yaz(self, balon, kaynaklar):
        """Dosyaların içinden bulunan yerler: başlık (tıklayınca tamamı), kısa alıntı, "Aç"."""
        for k in kaynaklar:
            adres = f"kaynak:{len(self._kaynaklar)}"
            self._kaynaklar.append(k)
            balon.yaz("\n\n")
            balon.baglanti_yaz(f"[{k.no}] {k.etiket}", adres)
            if k.alinti:
                balon.yaz(f"\n“{k.alinti.replace('**', '')}”")
            if k.yol:
                balon.yaz("\n")
                if not ac.calistirilabilir(k.yol):
                    balon.baglanti_yaz("Aç", f"ac:{len(self._bulunanlar)}")
                    self._bulunanlar.append(k.yol)
                    balon.yaz("     ")
                balon.baglanti_yaz("Klasörü göster", f"goster:{len(self._bulunanlar)}")
                self._bulunanlar.append(k.yol)

    def _dosya_satirlarini_yaz(self, balon, bulunanlar):
        """Her dosya: adı, bulunduğu klasör(ler), "Aç" ve "Klasörü göster"."""
        def baglanti(metin, tur, yol):
            balon.baglanti_yaz(metin, f"{tur}:{len(self._bulunanlar)}")
            self._bulunanlar.append(yol)

        for b in bulunanlar:
            balon.yaz(f"\n\n{'📁 ' if b.klasor_mu else ''}{b.ad}\n")
            if b.kopyalar:       # aynı dosya birkaç yerde: bir kez "Aç", her yer için ayrı klasör
                balon.yaz(f"Aynısından {len(b.kopyalar) + 1} tane var:\n")
                for yol, konum in [(b.yol, b.konum), *b.kopyalar]:
                    balon.yaz(f"• {konum}\n   ")
                    baglanti("Klasörü göster", "goster", yol)
                    balon.yaz("\n")
                if not ac.calistirilabilir(b.yol):
                    baglanti("Aç", "ac", b.yol)
                continue
            balon.yaz(f"{b.konum}\n")
            if b.klasor_mu or not ac.calistirilabilir(b.yol):
                baglanti("Aç", "ac", b.yol)
                balon.yaz("     ")
            baglanti("Klasörü göster", "goster", b.yol)

    def _baglanti_tiklandi(self, adres):
        tur, _, sira = adres.partition(":")
        liste = self._kaynaklar if tur == "kaynak" else self._bulunanlar
        if not sira.isdigit() or int(sira) >= len(liste):
            return
        oge = liste[int(sira)]
        if tur == "kaynak":
            self._acilir_goster(f"[{oge.no}] {oge.etiket}", oge.metin)
            return
        try:
            (ac.ac if tur == "ac" else ac.klasorde_goster)(oge)
            self._durum.setText("")
        except ac.AcmaHatasi as e:
            self._durum.setText(str(e))

    def _rontgen_ac(self):
        if self._sohbet.son_hazirlik:
            self._acilir_goster("Röntgen", akilli_mod.rontgen_metni(self._sohbet.son_hazirlik))

    def _acilir_goster(self, baslik, metin, *yukseklik):
        ekran = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self._acilir.goster(baslik, metin, self.frameGeometry(),
                            (ekran.x(), ekran.y(), ekran.width(), ekran.height()), *yukseklik)

    # ---------- Mesaj akışı ----------
    def _gonder(self):
        metin = self._giris.text().strip()
        if not metin or self._sohbet is None or self._mesgul():
            return
        self._giris.clear()
        self._gecmis.balon_ekle(True, metin)
        self._cevap_balonu = None
        self._giris.setEnabled(False)
        self._buton.setEnabled(False)
        self._gecmisi_kilitle(True)
        self._rontgen_dugmesi.hide()
        self._durum.setText("Morpik bakıyor…")
        self._is = CevapIsi(self._sohbet, metin)
        self._is.parca_geldi.connect(self._parca_geldi)
        self._is.finished.connect(self._bitti)
        self._is.start()

    def _parca_geldi(self, parca):
        self._durum.setText("")
        if self._cevap_balonu is None:      # ilk parça gelince Morpik'in balonu açılır
            self._cevap_balonu = self._gecmis.balon_ekle(False)
        self._cevap_balonu.yaz(parca)

    def _bitti(self):
        self._is.wait()      # iş parçacığı tam kapanmadan yenisi üzerine yazılmasın
        if self._cevap_balonu is not None:
            self._ekleri_yaz(self._cevap_balonu, self._sohbet.son_bulunanlar, self._sohbet.son_kaynaklar)
        self._rontgen_dugmesi.setVisible(self._sohbet.son_hazirlik is not None)
        self._durum.setText("")
        if self._depo is not None:
            self._indeksleri_tazele()
        self._gecmisi_kilitle(False)
        self._giris.setEnabled(True)
        self._buton.setEnabled(True)
        self._giris.setFocus()
        if self._panel_acik:
            self._liste_yenile()   # yeni açılan sohbet listede görünsün

    def kapanis(self, bekleme_ms=3000):
        """Uygulama kapanırken arka plan işlerine "dur" der ve kısa süre bekler.
        Hepsi durduysa True; biri hâlâ (ör. Google'dan yanıt beklerken) çalışıyorsa False."""
        self._kapaniyor = True
        self._acilir.hide()
        isler = [i for i in (self._is, self._dosya_isi, self._indeks_isi, self._gomme_isi)
                 if i and i.isRunning()]
        for i in isler:
            i.requestInterruption()
        son = time.monotonic() + bekleme_ms / 1000
        return all([i.wait(max(0, int((son - time.monotonic()) * 1000))) for i in isler])

    def keyPressEvent(self, olay):
        if olay.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(olay)

    def hideEvent(self, olay):
        self._acilir.hide()                       # kaynak/tanıtım penceresi ortada kalmasın
        self.kapandi.emit()
        super().hideEvent(olay)
