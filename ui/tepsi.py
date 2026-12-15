"""Sistem tepsisi (saatin yanındaki küçük simgeler) için Morpik simgesi."""
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon

import ayarlar
from core import piksel_resim


def maskot_simgesi():
    """Maskotu 2 katı büyüklükte (32x26) bir simgeye çizer."""
    gen, yuk, kareler = piksel_resim.svg_oku(ayarlar.MASKOT_SVG)
    olcek = 2
    resim = QPixmap(gen * olcek, yuk * olcek)
    resim.fill(QColor(0, 0, 0, 0))  # şeffaf zemin
    boyaci = QPainter(resim)
    for x, y, w, h, renk in kareler:
        boyaci.fillRect(QRect(x * olcek, y * olcek, w * olcek, h * olcek), QColor(renk))
    boyaci.end()
    return QIcon(resim)


def tepsi_olustur(maskot, uygulama):
    """Tepsi simgesini kurar. Sol tık: maskotu göster. Sağ tık: aynı menü."""
    tepsi = QSystemTrayIcon(maskot_simgesi(), uygulama)
    tepsi.setToolTip("Morpik")
    # Menü bir değişkende tutulmazsa Python onu siler ve menü boş kalır.
    tepsi.menu = maskot.menu_olustur()
    tepsi.setContextMenu(tepsi.menu)

    def tiklandi(neden):
        if neden == QSystemTrayIcon.Trigger:  # sol tık
            maskot.show()

    tepsi.activated.connect(tiklandi)
    tepsi.show()
    return tepsi
