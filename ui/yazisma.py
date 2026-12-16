"""Konuşma alanı: kullanıcının balonları sağda, Morpik'inkiler solda ve Morpik'in renginde."""
import html
import math
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

import ayarlar

_UZUN_PARCA = re.compile(r"\S{18,}")   # boşluksuz uzun ad/yol: balona sığması için bölünebilir olmalı
_BOLME_YERI = re.compile(r"(?<=[_\-./\\])|(?<=[^_\-./\\]{14})(?=[^_\-./\\])")


def _bolunebilir(metin):
    """Uzun kelimelerin içine görünmez bölme noktaları (sıfır genişlikli boşluk) koyar."""
    return _UZUN_PARCA.sub(lambda m: "​".join(p for p in _BOLME_YERI.split(m.group()) if p), metin)


class Balon(QFrame):
    """Tek bir konuşma balonu. İçine yazı ve tıklanabilir bağlantı eklenir."""
    baglanti = Signal(str)
    degisti = Signal()      # boyu değişti: konuşma alanı kaydırma boyunu yenilemeli

    def __init__(self, benim):
        super().__init__()
        self.benim = benim
        self._parcalar = []          # zengin metin (HTML) parçaları
        self._duz = []               # aynı içeriğin düz hali (testler ve denemeler için)
        self._en_fazla = 280
        self.setObjectName("benim" if benim else "morpik")
        self._etiket = QLabel()
        self._etiket.setTextFormat(Qt.RichText)
        self._etiket.setWordWrap(True)
        self._etiket.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        self._etiket.linkActivated.connect(self.baglanti)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(10, 7, 10, 7)
        duzen.addWidget(self._etiket)

    def yaz(self, metin):
        if not metin:
            return
        self._duz.append(metin)
        self._parcalar.append(html.escape(_bolunebilir(metin)))
        self._ciz()

    def baglanti_yaz(self, metin, adres):
        self._duz.append(metin)
        renk = "#FFFFFF"             # mor balonun üstünde en okunaklı renk
        self._parcalar.append(f'<a href="{html.escape(adres)}" style="color:{renk}">'
                              f"{html.escape(_bolunebilir(metin))}</a>")
        self._ciz()

    def metin(self):
        return "".join(self._duz)

    def genislik_siniri(self, en_fazla):
        if en_fazla != self._en_fazla:
            self._en_fazla = en_fazla
            self._ciz()

    def _ciz(self):
        govde = "".join(self._parcalar).strip("\n")
        zengin = f'<div style="white-space: pre-wrap">{govde}</div>'
        self._etiket.setText(zengin)
        # Balon yazısı kadar geniş olsun; uzunsa sınırda satır atlasın.
        self._etiket.ensurePolished()
        belge = QTextDocument()
        belge.setDocumentMargin(0)
        belge.setDefaultFont(self._etiket.font())
        belge.setHtml(zengin)
        genislik = min(math.ceil(belge.idealWidth()) + 2, self._en_fazla)
        self._etiket.setFixedWidth(genislik)
        self._etiket.setMinimumHeight(0)      # önceki boy, yeni boyun hesabını etkilemesin
        self._etiket.setMinimumHeight(self._etiket.heightForWidth(genislik))
        self.layout().activate()
        self.degisti.emit()


class Yazisma(QScrollArea):
    baglanti = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("yazisma")
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.balonlar = []
        self._ic = QWidget()
        self._ic.setObjectName("yazismaIci")
        self._duzen = QVBoxLayout(self._ic)
        self._duzen.setContentsMargins(6, 6, 6, 6)
        self._duzen.setSpacing(8)
        self._duzen.addStretch(1)    # az mesaj varken balonlar altta, yazma kutusunun üstünde dursun
        self.setWidget(self._ic)
        # Yeni yazı geldikçe en alta kay.
        cubuk = self.verticalScrollBar()
        cubuk.rangeChanged.connect(lambda _, en_alt: cubuk.setValue(en_alt))

    def balon_ekle(self, benim, metin=""):
        balon = Balon(benim)
        balon.baglanti.connect(self.baglanti)
        balon.degisti.connect(self._boyu_yenile)
        satir = QHBoxLayout()
        if benim:
            satir.addStretch(1)
        satir.addWidget(balon)
        if not benim:
            satir.addStretch(1)
        self._duzen.addLayout(satir)
        self.balonlar.append(balon)
        balon.genislik_siniri(self._balon_siniri())
        balon.yaz(metin)
        return balon

    def _boyu_yenile(self):
        """Qt, büyüyen balonu kaydırma alanına her zaman bildirmiyor (alt satırlar kırpılıyordu);
        iç alanın boyunu biz güncelliyoruz."""
        self._duzen.invalidate()
        self._duzen.activate()
        self._ic.setMinimumHeight(self._duzen.totalMinimumSize().height())

    def temizle(self):
        while self._duzen.count() > 1:           # 0. öğe esneme boşluğu
            satir = self._duzen.takeAt(1).layout()
            while satir.count():
                parca = satir.takeAt(0).widget()
                if parca:
                    parca.hide()
                    parca.deleteLater()
            satir.deleteLater()
        self.balonlar = []
        self._ic.setMinimumHeight(0)

    def metin(self):
        return "\n".join(b.metin() for b in self.balonlar)

    def _balon_siniri(self):
        return max(160, int(self.viewport().width() * ayarlar.BALON_EN_FAZLA_ORAN) - 20)

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        for balon in self.balonlar:
            balon.genislik_siniri(self._balon_siniri())
