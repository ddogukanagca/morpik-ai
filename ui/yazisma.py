"""Konuşma alanı: kullanıcının balonları sağda, Morpik'inkiler solda ve Morpik'in renginde."""
import html
import math
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

import ayarlar

_UZUN_PARCA = re.compile(r"\S{18,}")   # boşluksuz uzun ad/yol: balona sığması için bölünebilir olmalı
_ATIF = re.compile(r"(?<![\w\])])\[\d+(?:\s*[,–-]\s*\d+)*\]")    # [1], [1, 2]; "x[0]" değil
_AYRAC = "_-./\\"
_SIFIR_BOSLUK = "\u200b"
_BOLME_UZUNLUGU = 14
_ISARET = "*`[]"        # **kalın**, `kod`, [1] işaretlerinin yanına bölme noktası girmez


def _bolunebilir(metin):
    """Uzun kelimelerin içine görünmez bölme noktaları (sıfır genişlikli boşluk) koyar:
    ayraçtan (_ - . / \\) sonra ve ayraçsız koşuda her 14 karakterde bir (a=1,b=2,... gibi dizilerde de).
    Nokta ** ` [ ] işaretlerinin yanına girmez; böylece kalın yazı ve [1] atıfları bozulmaz."""
    def bol(m):
        s, cikti, kosu = m.group(), [], 0
        for i, h in enumerate(s):
            cikti.append(h)
            sonraki = s[i + 1] if i + 1 < len(s) else ""
            onceki = s[i - 1] if i else ""
            aralik = h == "-" and onceki.isdigit() and sonraki.isdigit()       # [1-3] atfı bölünmesin
            if h in _AYRAC and sonraki.isalnum() and not aralik:
                cikti.append(_SIFIR_BOSLUK)
                kosu = 0
            else:                    # ardışık ayraçlar ("-----") da diğer uzun koşular gibi 14'te bölünür
                kosu += 1
                if kosu >= _BOLME_UZUNLUGU and sonraki and h not in _ISARET and sonraki not in _ISARET:
                    cikti.append(_SIFIR_BOSLUK)
                    kosu = 0
        return "".join(cikti)
    return _UZUN_PARCA.sub(bol, metin)


def _bicimle(metin):
    """Modelin kullandığı basit işaretleri gösterime çevirir: **kalın**, başlık ve madde işaretleri.
    Metin önce güvenli hale getirilir (dosyadaki/cevaptaki HTML çalışmaz)."""
    guvenli = html.escape(_bolunebilir(metin))
    guvenli = re.sub(r"(?m)^#{1,6} +(.+)$", r"<b>\1</b>", guvenli)
    guvenli = re.sub(r"(?m)^([ \t]*)[*\-] +", r"\1• ", guvenli)
    guvenli = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<b>\1</b>", guvenli)
    guvenli = re.sub(r"`([^`\n]+)`", r"<b>\1</b>", guvenli)      # `komut` -> komut (kalın)
    # Kaynak numaraları ayrı renkte: cevabın yazısıyla karışmasın.
    return _ATIF.sub(lambda m: f'<span style="color:{ayarlar.RENK_ATIF}"><b>{m.group()}</b></span>', guvenli)


class Balon(QFrame):
    """Tek bir konuşma balonu. İçine yazı ve tıklanabilir bağlantı eklenir."""
    baglanti = Signal(str)
    degisti = Signal()      # boyu değişti: konuşma alanı kaydırma boyunu yenilemeli

    def __init__(self, benim, ad=None):
        super().__init__()
        self.benim = benim
        self.bicimli = not benim     # False: yazı olduğu gibi gösterilir (**, ` işaretleri çevrilmez)
        self.ek = None              # balonun altındaki açılır dosya bölümü (Ek)
        self._parcalar = []          # [(yazı, bağlantı adresi ya da None)]
        self._duz = []               # aynı içeriğin düz hali (testler ve denemeler için)
        self._en_fazla = 280
        self.setObjectName(ad or ("benim" if benim else "morpik"))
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
        if self._parcalar and self._parcalar[-1][1] is None:   # akan cevap: parçalar birleşsin ki
            metin = self._parcalar.pop()[0] + metin            # ikiye bölünen ** işareti tanınsın
        self._parcalar.append((metin, None))
        self._ciz()

    def baglanti_yaz(self, metin, adres):
        self._duz.append(metin)
        self._parcalar.append((metin, adres))
        self._ciz()

    def _html(self):
        renk = "#FFFFFF"             # mor balonun üstünde en okunaklı renk
        sonuc = []
        for metin, adres in self._parcalar:
            if adres is not None:
                sonuc.append(f'<a href="{html.escape(adres)}" style="color:{renk}">'
                             f"{html.escape(_bolunebilir(metin))}</a>")
            else:
                sonuc.append(_bicimle(metin) if self.bicimli else html.escape(_bolunebilir(metin)))
        return "".join(sonuc)

    def metin(self):
        return "".join(self._duz)

    def genislik_siniri(self, en_fazla):
        if en_fazla != self._en_fazla:
            self._en_fazla = en_fazla
            self._ciz()

    def _ciz(self):
        govde = self._html().strip("\n")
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


class Ek(QWidget):
    """Balonun altındaki ok: basınca dosya listesi açılır, yine basınca kapanır (başta kapalı)."""
    degisti = Signal()

    def __init__(self):
        super().__init__()
        self._baslik = ""
        self.dugme = QPushButton()
        self.dugme.setObjectName("ok")
        self.dugme.setCursor(Qt.PointingHandCursor)
        self.dugme.clicked.connect(lambda: self.ac(not self.icerik.isVisibleTo(self)))
        self.icerik = Balon(False, "ek")
        self.icerik.bicimli = False      # dosya adları ve alıntılar olduğu gibi görünür ("- a.pdf" madde olmaz)
        self.icerik.hide()
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(0, 0, 0, 0)
        duzen.setSpacing(3)
        duzen.addWidget(self.dugme, 0, Qt.AlignLeft)
        duzen.addWidget(self.icerik, 0, Qt.AlignLeft)

    def baslik_yaz(self, baslik):
        self._baslik = baslik
        self._oku_ciz()

    def ac(self, acik):
        self.icerik.setVisible(acik)
        self._oku_ciz()
        self.degisti.emit()

    def _oku_ciz(self):
        ok = "▴" if self.icerik.isVisibleTo(self) else "▾"
        self.dugme.setText(f"{ok}  {self._baslik}")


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
        self._altta = True
        cubuk.valueChanged.connect(lambda v: setattr(self, "_altta", v >= cubuk.maximum() - 4))
        cubuk.rangeChanged.connect(lambda _, en_alt: self._altta and cubuk.setValue(en_alt))

    def balon_ekle(self, benim, metin=""):
        self._altta = True                          # yeni mesaj gelince yine en alta
        balon = Balon(benim)
        balon.baglanti.connect(self.baglanti)
        balon.degisti.connect(self._boyu_yenile)
        satir = QHBoxLayout()
        if benim:
            satir.addStretch(1)
        sutun = QVBoxLayout()            # balon ve (varsa) altındaki açılır bölüm
        sutun.setSpacing(3)
        sutun.addWidget(balon, 0, Qt.AlignRight if benim else Qt.AlignLeft)
        satir.addLayout(sutun)
        if not benim:
            satir.addStretch(1)
        self._duzen.addLayout(satir)
        self.balonlar.append(balon)
        balon.genislik_siniri(self._balon_siniri())
        balon.yaz(metin)
        return balon

    def ek_ekle(self, balon, baslik):
        """Balonun altına açılır bölüm koyar; döndürdüğü Balon'a dosya satırları yazılır."""
        ek = Ek()
        ek.baslik_yaz(baslik)
        ek.icerik.baglanti.connect(self.baglanti)
        ek.icerik.degisti.connect(self._boyu_yenile)
        ek.dugme.pressed.connect(lambda: setattr(self, "_altta", False))
        ek.degisti.connect(self._boyu_yenile)
        for satir in (self._duzen.itemAt(i).layout() for i in range(1, self._duzen.count())):
            sutun = next((satir.itemAt(j).layout() for j in range(satir.count()) if satir.itemAt(j).layout()), None)
            if sutun is not None and sutun.indexOf(balon) >= 0:
                sutun.addWidget(ek, 0, Qt.AlignLeft)
        balon.ek = ek.icerik
        balon.ek_kutusu = ek
        ek.icerik.genislik_siniri(self._balon_siniri())
        self._boyu_yenile()
        return ek.icerik

    def _boyu_yenile(self):
        """Qt, büyüyen balonu kaydırma alanına her zaman bildirmiyor (alt satırlar kırpılıyordu);
        iç alanın boyunu biz güncelliyoruz."""
        self._duzen.invalidate()
        self._duzen.activate()
        self._ic.setMinimumHeight(self._duzen.totalMinimumSize().height())

    def temizle(self):
        while self._duzen.count() > 1:           # 0. öğe esneme boşluğu
            self._bosalt(self._duzen.takeAt(1).layout())
        self.balonlar = []
        self._ic.setMinimumHeight(0)

    def _bosalt(self, duzen):
        while duzen.count():
            oge = duzen.takeAt(0)
            if oge.widget():
                oge.widget().hide()
                oge.widget().deleteLater()
            elif oge.layout():
                self._bosalt(oge.layout())
        duzen.deleteLater()

    def metin(self):
        return "\n".join(b.metin() + (("\n" + b.ek.metin()) if b.ek else "") for b in self.balonlar)

    def _balon_siniri(self):
        return max(160, int(self.viewport().width() * ayarlar.BALON_EN_FAZLA_ORAN) - 20)

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        for balon in self.balonlar:
            balon.genislik_siniri(self._balon_siniri())
            if balon.ek:
                balon.ek.genislik_siniri(self._balon_siniri())
