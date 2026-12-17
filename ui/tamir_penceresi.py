"""Kod tamiri penceresi: klasör seç, hatayı yaz; Morpik adım adım bakar, her değişiklikten ve
testten önce burada onay ister. İş ui/isler.py'deki TamirIsi'nde, kurallar core/tools'ta."""
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QRadioButton, QSizePolicy, QVBoxLayout, QWidget)

import ayarlar
from core.tools import ajan, duzeltme
from core.tools.alan import AracHatasi, CalismaAlani
from ui.isler import TamirIsi
from ui.sohbet_balonu import STIL
from ui.yazisma import Yazisma

TAMIR_STILI = STIL + f"""
QRadioButton {{ color: #ECE8F5; }}
QRadioButton::indicator {{ width: 8px; height: 8px; border-radius: 7px; border: 3px solid {ayarlar.RENK_YUZEY}; }}
QRadioButton::indicator:unchecked {{ background: {ayarlar.RENK_YUZEY}; border-color: #777; }}
QRadioButton::indicator:checked {{ background: {ayarlar.RENK_VURGU_ACIK}; border-color: {ayarlar.RENK_VURGU}; }}
QPlainTextEdit {{ background: {ayarlar.RENK_ZEMIN}; color: #ECE8F5; border: 1px solid {ayarlar.RENK_VURGU}; }}
QWidget#onay {{ background: {ayarlar.RENK_YUZEY}; }}
"""


_SATIR_SONU = re.compile(r"\r?\n|[\u2028\u2029]")
SATIR_KARAKTER = 60   # kutuda bir satıra yaklaşık bu kadar karakter sığar
SIGAN_SATIR = 6       # 160 piksellik onay kutusuna rahat sığan satır sayısı


def onay_metni(istek):
    """(soru, ayrıntı) — ekranda onay kutusunda gösterilecek yazılar."""
    if istek.tur == "test":
        return ("Testleri çalıştırayım mı?",
                "Bu, seçtiğin klasördeki Python kodunu bilgisayarında çalıştırır.\n"
                "Güvenmediğin bir klasörde onaylama.")
    # Kutu \u2028 gibi ayırıcıları da satır sonu sayar; sondaki "\n" boş satır olarak görünür kalır
    # (yoksa "x = 1\n" ile "x = 1" aynı görünürdü).
    satirlar = [f"- {s}" for s in _SATIR_SONU.split(istek.eski)] + [f"+ {s}" for s in _SATIR_SONU.split(istek.yeni)]
    soru = f"{istek.dosya}, {istek.satir}. satır değişsin mi?  (- şu an, + yeni)"
    gorsel = sum(max(1, -(-len(s) // SATIR_KARAKTER)) for s in satirlar)      # uzun satır kutuda sarılır
    if gorsel > SIGAN_SATIR:                # kutuya sığmayan kısım gözden kaçmasın
        soru += f"\nDEĞİŞİKLİK UZUN ({gorsel} satır): onaylamadan önce kutuyu sonuna kadar kaydır."
    return (soru, "\n".join(satirlar))


def geri_alma_metni(alinan, alinamayan):
    """Geri al düğmesinin sonucu. Aynı dosya iki listede ise (son değişiklik alındı, öncekine sen elle
    dokunduğun için dokunulmadı) çelişkili görünmesin diye ayrı anlatılır."""
    kismen = [d for d in alinan if d in alinamayan]
    alinan = [d for d in alinan if d not in kismen]
    alinamayan = [d for d in alinamayan if d not in kismen]
    metin = f"Geri aldım: {', '.join(alinan)}." if alinan else ""
    if kismen:
        metin += (f" {', '.join(kismen)}: son değişikliği geri aldım; daha önceki değişikliğe dokunamadım "
                  f"(dosya sonradan değişmiş). İlk hali burada: {ayarlar.AJAN_YEDEK_KLASORU}")
    if alinamayan:
        metin += (f" {', '.join(alinamayan)} sonradan değişmiş, dokunmadım; eski hali burada: "
                  f"{ayarlar.AJAN_YEDEK_KLASORU}")
    return metin.strip()


class TamirPenceresi(QWidget):
    def __init__(self, saglayici):
        super().__init__()
        self.setObjectName("balon")
        self.setWindowTitle("Morpik · Kod tamiri")
        self.setWindowFlags(Qt.Window | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet(TAMIR_STILI)
        self.resize(520, 620)
        self._saglayici = saglayici
        self._klasor = None
        self._is = None
        self._gunluk = None           # adımların yazıldığı Morpik balonu
        self._geri_alinabilir = []    # bu klasörde Morpik'in yaptığı değişiklikler

        self.klasor_dugmesi = QPushButton("Klasör seç…")
        self.klasor_dugmesi.clicked.connect(self._klasor_sec)
        self._klasor_yazisi = QLabel("Henüz klasör seçilmedi.")
        self._klasor_yazisi.setTextFormat(Qt.PlainText)
        self._klasor_yazisi.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.giris = QLineEdit()
        self.giris.setPlaceholderText("Ne yanlış? Örn: ortalama yanlış çıkıyor")
        self.giris.returnPressed.connect(self.basla)
        self.duzelt_secimi = QRadioButton("Düzelt (onayımla)")
        self.goster_secimi = QRadioButton("Yalnız göster")
        self.duzelt_secimi.setChecked(True)
        self.basla_dugmesi = QPushButton("Başla")
        self.basla_dugmesi.clicked.connect(self.basla)
        self.durdur_dugmesi = QPushButton("Durdur")
        self.durdur_dugmesi.setObjectName("duz")
        self.durdur_dugmesi.clicked.connect(self.durdur)
        self.gunluk_alani = Yazisma()

        self.onay_kutusu = QWidget()
        self.onay_kutusu.setObjectName("onay")
        self.onay_kutusu.setAttribute(Qt.WA_StyledBackground)
        self.onay_sorusu = QLabel()
        self.onay_sorusu.setTextFormat(Qt.PlainText)
        self.onay_sorusu.setWordWrap(True)
        self.onay_ayrintisi = QPlainTextEdit()
        self.onay_ayrintisi.setReadOnly(True)
        self.onay_ayrintisi.setFont(QFont("Consolas", ayarlar.YAZI_BOYUTU))
        self.onay_ayrintisi.setFixedHeight(160)
        self.onayla_dugmesi = QPushButton("Onayla")
        self.onayla_dugmesi.clicked.connect(lambda: self._onay_ver(True))
        self.reddet_dugmesi = QPushButton("Reddet")
        self.reddet_dugmesi.setObjectName("duz")
        self.reddet_dugmesi.clicked.connect(lambda: self._onay_ver(False))
        onay_dugmeleri = QHBoxLayout()
        onay_dugmeleri.addStretch(1)
        onay_dugmeleri.addWidget(self.reddet_dugmesi)
        onay_dugmeleri.addWidget(self.onayla_dugmesi)
        onay = QVBoxLayout(self.onay_kutusu)
        onay.addWidget(self.onay_sorusu)
        onay.addWidget(self.onay_ayrintisi)
        onay.addLayout(onay_dugmeleri)
        self.onay_kutusu.hide()

        self.durum = QLabel("")
        self.durum.setWordWrap(True)
        self.geri_dugmesi = QPushButton("Geri al")
        self.geri_dugmesi.setToolTip("Morpik'in bu klasörde yaptığı değişiklikleri eski haline getirir")
        self.geri_dugmesi.setObjectName("duz")
        self.geri_dugmesi.clicked.connect(self.geri_al)
        self.geri_dugmesi.hide()

        ust = QHBoxLayout()
        ust.addWidget(self.klasor_dugmesi)
        ust.addWidget(self._klasor_yazisi, 1)
        secim = QHBoxLayout()
        secim.addWidget(self.duzelt_secimi)
        secim.addWidget(self.goster_secimi)
        secim.addStretch(1)
        secim.addWidget(self.durdur_dugmesi)
        secim.addWidget(self.basla_dugmesi)
        alt = QHBoxLayout()
        alt.addWidget(self.durum, 1)
        alt.addWidget(self.geri_dugmesi)
        duzen = QVBoxLayout(self)
        duzen.addLayout(ust)
        duzen.addWidget(self.giris)
        duzen.addLayout(secim)
        duzen.addWidget(self.gunluk_alani, 1)
        duzen.addWidget(self.onay_kutusu)
        duzen.addLayout(alt)
        self._kilitle(False)

    def goster(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.giris.setFocus()

    def calisiyor(self):
        return self._is is not None

    def _kilitle(self, calisiyor):
        for w in (self.klasor_dugmesi, self.giris, self.duzelt_secimi, self.goster_secimi,
                  self.basla_dugmesi, self.geri_dugmesi):
            w.setEnabled(not calisiyor)
        self.durdur_dugmesi.setVisible(calisiyor)

    # ---------- Klasör ----------
    def _klasor_sec(self):
        yol = QFileDialog.getExistingDirectory(self, "Hatayı arayacağım klasör")
        if yol:
            self.klasor_ayarla(yol)

    def klasor_ayarla(self, yol):
        try:
            alan = CalismaAlani(yol)
        except AracHatasi as e:
            self.durum.setText(str(e))
            return False
        if alan.kok != self._klasor:
            self._geri_alinabilir = []
            self.geri_dugmesi.hide()
        self._klasor = alan.kok
        self._klasor_yazisi.setText(f"📁 {Path(alan.kok).name}")
        self._klasor_yazisi.setToolTip(str(alan.kok))
        self.durum.setText("")
        return True

    # ---------- Çalıştırma ----------
    def basla(self):
        istek = self.giris.text().strip()
        if self.calisiyor():
            return
        if self._klasor is None:
            self.durum.setText("Önce klasör seç.")
            return
        if not istek:
            self.durum.setText("Önce neyin yanlış olduğunu yaz.")
            return
        try:
            alan = CalismaAlani(self._klasor)
        except AracHatasi as e:
            self.durum.setText(str(e))
            return
        self.gunluk_alani.temizle()
        self.gunluk_alani.balon_ekle(True, istek)
        self._gunluk = None
        self._kilitle(True)
        self.durum.setText("Morpik çalışıyor… (model ilk seferde geç açılabilir)")
        self._is = TamirIsi(self._saglayici, alan, istek, self.goster_secimi.isChecked())
        self._is.adim.connect(self._adim_yaz)
        self._is.onay_istendi.connect(self._onay_sor)
        self._is.finished.connect(self._bitti)
        self._is.start()

    def _morpik_balonu(self):
        balon = self.gunluk_alani.balon_ekle(False)
        balon.bicimli = False          # kod satırlarındaki ** ve ` işaretleri olduğu gibi görünsün
        return balon

    def _adim_yaz(self, metin):
        if self._gunluk is None:
            self._gunluk = self._morpik_balonu()
        self._gunluk.yaz(("\n" if self._gunluk.metin() else "") + metin)

    def _onay_sor(self, istek):
        if self._is is None or self._is.isInterruptionRequested():
            return                           # durduruldu: kapatılan pencere geri açılmasın
        soru, ayrinti = onay_metni(istek)
        self.onay_sorusu.setText(soru)
        self.onay_ayrintisi.setPlainText(ayrinti)
        self.onay_kutusu.show()
        self.onay_ayrintisi.setFocus()       # boşluk tuşu yanlışlıkla onaylamasın
        self.durum.setText("Onayını bekliyorum.")
        if not self.isVisible():
            self.goster()

    def _onay_ver(self, evet):
        self.onay_kutusu.hide()
        if self._is is not None:
            self.durum.setText("Morpik çalışıyor…")
            self._is.onay_ver(evet)

    def durdur(self):
        if self._is is not None:
            self.onay_kutusu.hide()
            self.durum.setText("Durduruluyor…")
            self._is.requestInterruption()

    def _bitti(self):
        isi, self._is = self._is, None
        isi.wait()
        self.onay_kutusu.hide()
        s = isi.sonuc
        self._morpik_balonu().yaz(ajan.ozet(s, isi.goster) if s else f"Beklenmedik hata: {isi.hata}")
        if s:
            self._geri_alinabilir += s.degisiklikler
        self._kilitle(False)
        self.geri_dugmesi.setVisible(bool(self._geri_alinabilir))
        self.durum.setText("")

    def geri_al(self):
        if self.calisiyor() or not self._geri_alinabilir:
            return
        try:
            alinan, alinamayan = duzeltme.geri_al(CalismaAlani(self._klasor), self._geri_alinabilir)
        except AracHatasi as e:
            self.durum.setText(str(e))
            return
        self._morpik_balonu().yaz(geri_alma_metni(alinan, alinamayan))
        self._geri_alinabilir = []
        self.geri_dugmesi.hide()

    # ---------- Kapanış ----------
    def closeEvent(self, olay):
        self.durdur()                 # pencere kapanınca arkada onay bekleyen iş kalmasın
        super().closeEvent(olay)

    def kapanis(self, bekleme_ms=3000):
        """Uygulama kapanırken işi durdurur; durduysa True."""
        if self._is is None:
            return True
        self._is.requestInterruption()
        son = time.monotonic() + bekleme_ms / 1000
        return self._is.wait(max(0, int((son - time.monotonic()) * 1000)))
