"""Kaynak metnini ve röntgeni gösteren küçük açılır pencere. Dışına tıklayınca kapanır."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QVBoxLayout, QWidget

import ayarlar
from core import konum_kaydi

GENISLIK, YUKSEKLIK = 340, 280


class AcilirMetin(QWidget):
    def __init__(self):
        super().__init__()
        # Balon "her zaman üstte": bu pencere de üstte olmazsa arkasında kalır.
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setObjectName("kutu")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            f"QWidget#kutu {{ background: {ayarlar.RENK_ZEMIN}; border: 2px solid {ayarlar.RENK_VURGU}; }}"
            f"QLabel {{ color: {ayarlar.RENK_VURGU_ACIK}; }}"
            f"QPlainTextEdit {{ background: {ayarlar.RENK_YUZEY}; color: #ECE8F5; border: none; }}"
        )
        self.resize(GENISLIK, YUKSEKLIK)
        self._baslik = QLabel()
        self._baslik.setTextFormat(Qt.PlainText)    # dosya adı HTML gibi yorumlanmasın
        self._baslik.setWordWrap(True)
        self._metin = QPlainTextEdit()
        self._metin.setReadOnly(True)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(10, 8, 10, 10)
        duzen.addWidget(self._baslik)
        duzen.addWidget(self._metin)

    def goster(self, baslik, metin, balon: QRect, ekran_alani, yukseklik=YUKSEKLIK):
        """Balonun soluna (sığmazsa üzerine) açar; ekranın dışına taşmaz."""
        self.resize(GENISLIK, yukseklik)
        self._baslik.setText(baslik)
        self._metin.setPlainText(metin)
        x = balon.left() - self.width() - 6
        if x < ekran_alani[0]:
            x = balon.left() + 10
        x, y = konum_kaydi.ekrana_sigdir(x, balon.top() + 40, self.width(), self.height(), ekran_alani)
        self.move(x, y)
        self.show()
