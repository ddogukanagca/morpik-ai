"""Sohbet balonu: mesaj yazılan, cevabın parça parça aktığı koyu pencere.
Solda açılıp kapanan bir geçmiş paneli vardır (çalışma alanları ve eski sohbetler)."""
import sqlite3
import time
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QVBoxLayout, QWidget)

import ayarlar
from core import yerel_cevap
from core.arama import gommeleme
from core.dosya import ac, dosya_ekleme, dosya_okuyucu
from core.model import akilli_mod
from core.dosya.dosya_okuyucu import DosyaHatasi
from ui.acilir_metin import AcilirMetin
from ui.gomme_isi import GommeIsi
from ui.gorunum import ikon
from ui.token_cubugu import EkranCubugu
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


class KlasorIsi(QThread):
    """Yeni seçilen klasörü tarar; büyük klasörde pencere donmasın diye ayrı iş parçacığında çalışır."""

    def __init__(self, depo, alan_id):
        super().__init__()
        self._depo, self.alan_id = depo, alan_id
        self.hata = None

    def run(self):
        try:
            yerel_cevap.klasorleri_yenile(self._depo, self.alan_id, dur=self.isInterruptionRequested)
        except Exception as e:
            self.hata = type(e).__name__


STIL = f"""
QWidget#balon {{ background: {ayarlar.RENK_ZEMIN}; border: 2px solid {ayarlar.RENK_VURGU}; }}
QLineEdit, QListWidget, QComboBox {{
    background: {ayarlar.RENK_YUZEY}; color: #ECE8F5; border: none; padding: 6px;
    selection-background-color: {ayarlar.RENK_VURGU};
}}
QScrollArea#yazisma {{ background: {ayarlar.RENK_YUZEY}; border: none; }}
QWidget#yazismaIci {{ background: {ayarlar.RENK_YUZEY}; }}
QFrame#benim {{ background: {ayarlar.RENK_BALON_KULLANICI}; border-radius: 10px; }}
QFrame#morpik {{ background: {ayarlar.RENK_VURGU}; border-radius: 10px; }}
QFrame#benim QLabel {{ color: #ECE8F5; selection-background-color: {ayarlar.RENK_VURGU}; }}
QFrame#morpik QLabel {{ color: #FFFFFF; selection-background-color: {ayarlar.RENK_ZEMIN}; }}
QListWidget::item {{ padding: 6px; }}
QListWidget::item:selected {{ background: {ayarlar.RENK_VURGU}; color: white; }}
QComboBox QAbstractItemView {{ background: {ayarlar.RENK_YUZEY}; color: #ECE8F5; }}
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
    cevap_bitti = Signal()   # token çubuğu bunu duyunca kendini yeniler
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
        self._bulunanlar = []        # ekrandaki dosya satırları; "ac:3" / "goster:3" -> 3. eleman
        self._klasor_isi = None
        self._acilir = AcilirMetin() # kaynak metni ve röntgen aynı küçük pencerede açılır
        akilli = getattr(sohbet, "akilli", None)
        self._gomme = akilli.motor.gomme if akilli else None
        self._gomme_isi = None
        self._gomme_bekleyen = []
        self._soguma = gommeleme.Soguma(ayarlar.GOMME_SOGUMA_SN)
        self._kapaniyor = False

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
        self.cubuk = EkranCubugu()   # token çubuğu: Gönder butonunun hemen yanında

        alt = QHBoxLayout()
        alt.addWidget(self._giris)
        alt.addWidget(self._buton)
        alt.addWidget(self.cubuk, 0, Qt.AlignVCenter)
        sag = QVBoxLayout()
        ust = QHBoxLayout()
        ust.addWidget(self._panel_dugmesi)
        ust.addStretch(1)
        ust.addWidget(self._rontgen_dugmesi)
        sag.addLayout(ust)
        sag.addWidget(self._gecmis)
        sag.addWidget(self._durum)
        sag.addLayout(alt)

        # ---------- Sol taraf: geçmiş paneli (başta gizli) ----------
        self._panel = QWidget()
        self._panel.setFixedWidth(PANEL_GENISLIGI)
        self._alan_secici = QComboBox()
        self._alan_secici.currentIndexChanged.connect(self._alan_degisti)
        self._alan_ekle_dugmesi = QPushButton(ikon("add"), "")
        self._alan_ekle_dugmesi.setToolTip("Yeni çalışma alanı")
        self._alan_ekle_dugmesi.setObjectName("duz")
        self._alan_ekle_dugmesi.clicked.connect(self._alan_ekle)
        self._yeni_dugmesi = QPushButton(ikon("add", "#FFFFFF"), " Yeni sohbet")
        self._yeni_dugmesi.clicked.connect(self._yeni_sohbet)
        self._liste = QListWidget()
        self._liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._liste.setTextElideMode(Qt.ElideRight)   # uzun başlık "…" ile kısalır
        self._liste.itemClicked.connect(self._sohbet_secildi)
        self._liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self._liste.customContextMenuRequested.connect(self._liste_menusu)
        alan_satiri = QHBoxLayout()
        alan_satiri.addWidget(self._alan_secici, 1)
        alan_satiri.addWidget(self._alan_ekle_dugmesi)
        sol = QVBoxLayout(self._panel)
        sol.setContentsMargins(0, 0, 0, 0)
        sol.addLayout(alan_satiri)
        sol.addWidget(self._yeni_dugmesi)
        sol.addWidget(self._liste, 3)
        self._klasor_dugmesi = QPushButton("Klasör ekle")
        self._klasor_dugmesi.setToolTip("Morpik'in dosya arayacağı klasörü seç (yalnız okur)")
        self._klasor_dugmesi.clicked.connect(self._klasor_sec)
        self._klasor_listesi = QListWidget()
        self._klasor_listesi.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._klasor_listesi.setTextElideMode(Qt.ElideRight)
        self._klasor_listesi.setContextMenuPolicy(Qt.CustomContextMenu)
        self._klasor_listesi.customContextMenuRequested.connect(self._klasor_menusu)
        sol.addWidget(self._klasor_dugmesi)
        sol.addWidget(self._klasor_listesi, 1)
        self._dosya_dugmesi = QPushButton(ikon("attach_file", "#FFFFFF"), " Dosya ekle")
        self._dosya_dugmesi.setToolTip("PDF, Word, metin ya da kod dosyası ekle (sürükleyip bırakabilirsin)")
        self._dosya_dugmesi.clicked.connect(self._dosya_sec)
        self._dosya_listesi = QListWidget()
        self._dosya_listesi.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._dosya_listesi.setTextElideMode(Qt.ElideRight)
        self._dosya_listesi.setContextMenuPolicy(Qt.CustomContextMenu)
        self._dosya_listesi.customContextMenuRequested.connect(self._dosya_menusu)
        sol.addWidget(self._dosya_dugmesi)
        sol.addWidget(self._dosya_listesi, 1)
        self._panel.hide()
        self.setAcceptDrops(True)   # dosyayı balonun üzerine sürükleyip bırakabilmek için
        self._dosya_isi = None

        duzen = QHBoxLayout(self)
        duzen.addWidget(self._panel)
        duzen.addLayout(sag, 1)

        self._depo = getattr(sohbet, "depo", None)
        if self._depo is None:
            self._panel_dugmesi.hide()   # veritabanı yoksa geçmiş paneli de yok
        if baslangic_hatasi:
            self._gecmis.balon_ekle(False, f"[{baslangic_hatasi}]")
            self._giris.setEnabled(False)
            self._buton.setEnabled(False)
        if self._depo is not None:   # önceden eklenmiş, vektörü eksik dosyalar varsa tamamla
            self.gomme_iste(sohbet.alan_id)

    # ---------- Gösterme ----------
    def maskotun_yanina_ac(self, maskot, ekran_alani):
        """Balonu maskotun üstüne (sığmazsa altına) yerleştirir, ekran dışına taşırmaz."""
        sol, ust, gen, yuk = ekran_alani
        x = maskot.x() + maskot.width() - self.width()
        y = maskot.y() - self.height() - 8
        if y < ust:
            y = maskot.y() + maskot.height() + 8
        x = max(sol, min(x, sol + gen - self.width()))
        y = max(ust, min(y, ust + yuk - self.height()))
        self.move(x, y)
        if self._panel_acik:     # yeni yerde açıldı: kapanınca sağ kenar yine sabit kalsın
            self._panel_kaymasi = self.width() - self._kapali_genislik
        self.show()
        self.activateWindow()
        self._giris.setFocus()

    def ac_kapat(self, maskot, ekran_alani):
        if self.isVisible():
            self.hide()
        else:
            self.maskotun_yanina_ac(maskot, ekran_alani)

    # ---------- Geçmiş paneli ----------
    def paneli_ac_kapat(self):
        """Paneli açar/kapatır. Balonun SAĞ kenarı yerinde kalır, sol tarafa doğru büyür."""
        self._panel_acik = not self._panel_acik
        if self._panel_acik:
            self._kapali_genislik = self.width()      # kapanınca tam bu genişliğe döneriz
            self._panel.show()
            self._alanlari_yukle()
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

    def _alanlari_yukle(self):
        self._alan_secici.blockSignals(True)   # doldururken "seçim değişti" tetiklenmesin
        self._alan_secici.clear()
        for alan in self._depo.alanlari_listele():
            self._alan_secici.addItem(alan["ad"], alan["id"])
        self._alan_secici.setCurrentIndex(self._alan_secici.findData(self._sohbet.alan_id))
        self._alan_secici.blockSignals(False)

    def _liste_yenile(self):
        self._klasor_listesini_yenile()
        self._dosya_listesini_yenile()
        self._liste.clear()
        for s in self._depo.sohbetleri_listele(self._sohbet.alan_id):
            oge = QListWidgetItem(s["baslik"])
            oge.setData(Qt.UserRole, s["id"])
            self._liste.addItem(oge)
            if s["id"] == self._sohbet.sohbet_id:
                self._liste.setCurrentItem(oge)

    def _dosya_listesini_yenile(self):
        self._dosya_listesi.clear()
        for d in self._depo.dosyalari_listele(self._sohbet.alan_id):
            oge = QListWidgetItem(f"{d['ad']}  ({d['kesit_sayisi']} parça)")
            oge.setData(Qt.UserRole, d["id"])
            oge.setToolTip(d["ad"])
            self._dosya_listesi.addItem(oge)

    def _mesgul(self):
        return bool(self._is and self._is.isRunning())

    def _gecmisi_kilitle(self, kilitli):
        """Cevap gelirken çalışma alanı ve sohbet değiştirilemez (düğmeler soluk görünür)."""
        for w in (self._alan_secici, self._alan_ekle_dugmesi, self._yeni_dugmesi, self._liste):
            w.setEnabled(not kilitli)

    def _alan_degisti(self, _):
        if self._mesgul():
            return
        self._sohbet.yeni_sohbet(self._alan_secici.currentData())
        self._ekrani_temizle()
        self._liste_yenile()
        self.gomme_iste(self._sohbet.alan_id)

    def _alan_ekle(self):
        if self._mesgul():
            return
        # Balon "her zaman üstte" olduğu için normal bir pencere onun ARKASINDA açılıp kalıyordu
        # (ve kapanana kadar hiçbir şeye basılamıyordu). Pencereyi de "üstte" yapıyoruz.
        pencere = QInputDialog(self)
        pencere.setWindowTitle("Yeni çalışma alanı")
        pencere.setLabelText("Alanın adı:")
        pencere.setOkButtonText("Ekle")
        pencere.setCancelButtonText("Vazgeç")
        pencere.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        tamam = pencere.exec()
        ad = pencere.textValue()
        pencere.deleteLater()
        if tamam and ad.strip() and not self._mesgul():
            try:
                yeni = self._depo.alan_ekle(ad)
            except sqlite3.IntegrityError:
                self._durum.setText("Bu adda bir alan zaten var.")
                return
            except sqlite3.Error:
                self._durum.setText("Alan kaydedilemedi.")
                return
            self._sohbet.yeni_sohbet(yeni)
            self._ekrani_temizle()
            self._alanlari_yukle()
            self._liste_yenile()

    def _yeni_sohbet(self):
        if self._mesgul():
            return
        self._sohbet.yeni_sohbet()
        self._ekrani_temizle()
        self._liste.clearSelection()
        self._giris.setFocus()

    def _sohbet_secildi(self, oge):
        if self._mesgul():
            return
        sohbet_id = oge.data(Qt.UserRole)
        self._sohbet.ac(sohbet_id)
        self._ekrani_temizle()
        bulunanlar = self._depo.bulunanlari_getir(sohbet_id)
        for i, (m, kaynaklar) in enumerate(self._depo.mesajlari_kaynaklariyla(sohbet_id)):
            balon = self._gecmis.balon_ekle(m.rol == "user", m.metin)
            self._dosya_satirlarini_yaz(balon, bulunanlar.get(i, []))
            self._kartlari_yaz(balon, kaynaklar)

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
        self._depo.sohbet_sil(sohbet_id)
        if sohbet_id == self._sohbet.sohbet_id:   # açık olanı sildiysek boş sohbete geç
            self._sohbet.yeni_sohbet()
            self._ekrani_temizle()
        self._liste_yenile()

    # ---------- Klasörler ----------
    def _klasor_sec(self):
        yol = QFileDialog.getExistingDirectory(self, "Morpik'in arayacağı klasör")
        if yol:
            self._klasorleri_ekle([yol])

    def _klasorleri_ekle(self, yollar):
        if self._depo is None:
            return
        if self._klasor_isi and self._klasor_isi.isRunning():
            self._durum.setText("Önceki klasör taranıyor; bitince tekrar ekle.")
            return
        alan_id = self._sohbet.alan_id
        for yol in yollar:
            self._depo.klasor_ekle(alan_id, str(Path(yol).resolve()))
        self._durum.setText("Klasör taranıyor…")
        self._klasor_listesini_yenile()
        self._klasor_isi = KlasorIsi(self._depo, alan_id)
        self._klasor_isi.finished.connect(self._klasor_tarandi)
        self._klasor_isi.start()

    def _klasor_tarandi(self):
        self._klasor_listesini_yenile()
        if self._klasor_isi.hata:
            self._durum.setText(f"Klasör taranamadı ({self._klasor_isi.hata}).")
            return
        satirlar = []
        for k in self._depo.klasorleri_listele(self._klasor_isi.alan_id):
            ad = Path(k["yol"]).name or k["yol"]
            satirlar.append(f"{ad}: {k['dosya_sayisi']} dosya hazır." if k["tarama"] else f"{ad} açılamadı.")
        self._durum.setText("\n".join(satirlar))

    def _klasor_listesini_yenile(self):
        self._klasor_listesi.clear()
        for k in self._depo.klasorleri_listele(self._sohbet.alan_id):
            oge = QListWidgetItem(f"{Path(k['yol']).name or k['yol']}  ({k['dosya_sayisi']} dosya)")
            oge.setData(Qt.UserRole, k["id"])
            oge.setToolTip(k["yol"])
            self._klasor_listesi.addItem(oge)

    def _klasor_menusu(self, nokta):
        oge = self._klasor_listesi.itemAt(nokta)
        if not oge or self._mesgul():
            return
        menu = QMenu(self)
        klasor_id = oge.data(Qt.UserRole)
        menu.addAction(ikon("delete"), "Listeden çıkar (dosyalar silinmez)", lambda: self._klasor_sil(klasor_id))
        menu.exec(self._klasor_listesi.mapToGlobal(nokta))
        menu.deleteLater()

    def _klasor_sil(self, klasor_id):
        self._depo.klasor_sil(klasor_id)
        self._klasor_listesini_yenile()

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
        self._dosya_isi = DosyaIsi(self._depo, self._sohbet.alan_id, yollar)
        self._dosya_isi.sonuc_geldi.connect(self._dosya_sonucu)
        self._dosya_isi.finished.connect(self._dosya_listesini_yenile)
        alan_id = self._dosya_isi.alan_id
        self._dosya_isi.finished.connect(lambda: self.gomme_iste(alan_id))
        self._dosya_isi.start()

    def _dosya_sonucu(self, mesaj):
        self._dosya_mesajlari.append(mesaj)
        self._durum.setText("\n".join(self._dosya_mesajlari))

    def _dosya_menusu(self, nokta):
        oge = self._dosya_listesi.itemAt(nokta)
        if not oge:
            return
        menu = QMenu(self)
        dosya_id = oge.data(Qt.UserRole)    # dosya okunurken liste yenilenebilir
        menu.addAction(ikon("delete"), "Dosyayı kaldır", lambda: self._dosya_sil(dosya_id))
        menu.exec(self._dosya_listesi.mapToGlobal(nokta))
        menu.deleteLater()

    def _dosya_sil(self, dosya_id):
        self._depo.dosya_sil(dosya_id)
        self._dosya_listesini_yenile()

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
        if self._kapaniyor or not self._gomme_bekleyen or (self._gomme_isi and self._gomme_isi.isRunning()):
            return
        if not self._soguma.hazir():     # kota yeni doldu: şimdilik kelime araması yeter
            self._gomme_bekleyen.clear()
            return
        self._gomme_isi = GommeIsi(self._depo, self._gomme, self._gomme_bekleyen.pop(0), self._mesgul)
        self._gomme_isi.finished.connect(self._gomme_bitti)
        self._gomme_isi.start()

    def _gomme_bitti(self):
        durum = self.sender().durum
        if durum and durum.kota_doldu:
            self._soguma.baslat()
        self._gomme_baslat()

    # ---------- Kaynak kartları ve röntgen ----------
    def _ekrani_temizle(self):
        self._gecmis.temizle()
        self._kaynaklar = []
        self._bulunanlar = []
        self._rontgen_dugmesi.hide()

    def _kartlari_yaz(self, balon, kaynaklar):
        for k in kaynaklar:
            adres = f"kaynak:{len(self._kaynaklar)}"
            self._kaynaklar.append(k)
            balon.yaz("\n")
            balon.baglanti_yaz(f"[{k.no}] {k.etiket}", adres)

    def _dosya_satirlarini_yaz(self, balon, bulunanlar):
        """Her dosya: adı, bulunduğu klasör, "Aç" ve "Klasörü göster"."""
        for b in bulunanlar:
            sira = len(self._bulunanlar)
            self._bulunanlar.append(b)
            balon.yaz(f"\n\n{'📁 ' if b.klasor_mu else ''}{b.ad}\n{b.konum}\n")
            if b.klasor_mu or not ac.calistirilabilir(b.yol):
                balon.baglanti_yaz("Aç", f"ac:{sira}")
                balon.yaz("     ")
            balon.baglanti_yaz("Klasörü göster", f"goster:{sira}")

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
            (ac.ac if tur == "ac" else ac.klasorde_goster)(oge.yol)
            self._durum.setText("")
        except ac.AcmaHatasi as e:
            self._durum.setText(str(e))

    def _rontgen_ac(self):
        if self._sohbet.son_hazirlik:
            self._acilir_goster("Röntgen", akilli_mod.rontgen_metni(self._sohbet.son_hazirlik))

    def _acilir_goster(self, baslik, metin):
        ekran = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self._acilir.goster(baslik, metin, self.frameGeometry(),
                            (ekran.x(), ekran.y(), ekran.width(), ekran.height()))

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
        self._durum.setText("Morpik arıyor…" if self._sohbet.saglayici is None else "Morpik düşünüyor…")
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
        if self._cevap_balonu is not None:
            self._dosya_satirlarini_yaz(self._cevap_balonu, self._sohbet.son_bulunanlar)
            self._kartlari_yaz(self._cevap_balonu, self._sohbet.son_kaynaklar)
        self._rontgen_dugmesi.setVisible(self._sohbet.son_hazirlik is not None)
        self._durum.setText("")
        self._gecmisi_kilitle(False)
        self._giris.setEnabled(True)
        self._buton.setEnabled(True)
        self._giris.setFocus()
        if self._panel_acik:
            self._liste_yenile()   # yeni açılan sohbet listede görünsün
        self.cevap_bitti.emit()

    def kapanis(self, bekleme_ms=3000):
        """Uygulama kapanırken arka plan işlerine "dur" der ve kısa süre bekler.
        Hepsi durduysa True; biri hâlâ (ör. Google'dan yanıt beklerken) çalışıyorsa False."""
        self._kapaniyor = True
        self._acilir.hide()
        isler = [i for i in (self._is, self._dosya_isi, self._klasor_isi, self._gomme_isi)
                 if i and i.isRunning()]
        for i in isler:
            i.requestInterruption()
        son = time.monotonic() + bekleme_ms / 1000
        return all([i.wait(max(0, int((son - time.monotonic()) * 1000))) for i in isler])

    def hideEvent(self, olay):
        self.kapandi.emit()
        super().hideEvent(olay)
