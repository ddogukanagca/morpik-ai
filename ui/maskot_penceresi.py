"""Masaüstünde duran Morpik penceresi: şeffaf, çerçevesiz, sürüklenebilir."""
from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import QMenu, QWidget

import ayarlar
from core import konum_kaydi, piksel_resim


class MaskotPenceresi(QWidget):
    # Sinyal = "bir şey oldu" haberi. Faz 3'te sohbet penceresi bunu dinleyecek.
    sohbet_istendi = Signal()
    kapat_istendi = Signal()

    def __init__(self):
        super().__init__()
        # Qt.Tool: görev çubuğunda görünmez. Frameless: çerçevesiz.
        # WindowStaysOnTopHint: her zaman üstte.
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
        )
        # Pencerenin arkasını tamamen şeffaf yap (yalnız boyanan kareler görünür).
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setToolTip("Morpik")

        self._olcek = ayarlar.MASKOT_OLCEK
        gen, yuk, self._kareler = piksel_resim.svg_oku(ayarlar.MASKOT_SVG)
        self.setFixedSize(gen * self._olcek, yuk * self._olcek)

        self._basilan_nokta = None   # fareye basıldığı an ekrandaki yer
        self._pencere_baslangic = None
        self._surukleniyor = False
        self._ustte = True

        self._konumu_yukle()

    # ---------- Çizim ----------
    def paintEvent(self, olay):
        boyaci = QPainter(self)
        boyaci.setRenderHint(QPainter.Antialiasing, False)  # kenar yumuşatma kapalı = keskin piksel
        o = self._olcek
        for x, y, w, h, renk in self._kareler:
            boyaci.fillRect(QRect(x * o, y * o, w * o, h * o), QColor(renk))

    # ---------- Fare: tık mı, sürükleme mi? ----------
    def mousePressEvent(self, olay):
        if olay.button() == Qt.LeftButton:
            self._basilan_nokta = olay.globalPosition().toPoint()
            self._pencere_baslangic = self.pos()
            self._surukleniyor = False

    def mouseMoveEvent(self, olay):
        if self._basilan_nokta is None:
            return
        fark = olay.globalPosition().toPoint() - self._basilan_nokta
        # Birkaç pikselden az kıpırdadıysa bu hâlâ "tık" sayılır (el titremesi).
        if not self._surukleniyor and fark.manhattanLength() >= ayarlar.SURUKLEME_ESIGI:
            self._surukleniyor = True
        if self._surukleniyor:
            self.move(self._pencere_baslangic + fark)

    def mouseReleaseEvent(self, olay):
        if olay.button() != Qt.LeftButton or self._basilan_nokta is None:
            return
        if self._surukleniyor:
            self._konumu_kaydet()
        else:
            self._ziplama()
            self.sohbet_istendi.emit()
        self._basilan_nokta = None
        self._surukleniyor = False

    def _ziplama(self):
        """Tıkın algılandığını göstermek için maskot küçük bir zıplama yapar."""
        ilk = self.pos()
        self.move(ilk + QPoint(0, -self._olcek * 2))
        QTimer.singleShot(90, lambda: self.move(ilk))

    # ---------- Sağ tık menüsü ----------
    def contextMenuEvent(self, olay):
        self.menu_olustur().exec(olay.globalPos())

    def menu_olustur(self, ust=None):
        """Sağ tık ve sistem tepsisi aynı menüyü kullanır."""
        menu = QMenu(ust)
        menu.addAction("Sohbeti Aç/Kapat", self.sohbet_istendi.emit)
        ustte = menu.addAction("Her Zaman Üstte")
        ustte.setCheckable(True)
        ustte.setChecked(self._ustte)
        ustte.toggled.connect(self.ustte_ayarla)
        menu.addAction("Gizle (Sistem Tepsisine Al)", self.hide)
        menu.addAction("Konumu Sıfırla", self.konumu_sifirla)
        menu.addSeparator()
        menu.addAction("Kapat", self.kapat_istendi.emit)
        return menu

    def ustte_ayarla(self, acik):
        self._ustte = acik
        self.setWindowFlag(Qt.WindowStaysOnTopHint, acik)
        self.show()  # bayrak değişince pencerenin yeniden gösterilmesi gerekir

    # ---------- Konum ----------
    def _ekran_alani(self):
        ekran = QGuiApplication.primaryScreen().availableGeometry()
        return ekran.x(), ekran.y(), ekran.width(), ekran.height()

    def _varsayilan_konum(self):
        """Ekranın sağ alt köşesi (görev çubuğunun üstü)."""
        sol, ust, gen, yuk = self._ekran_alani()
        return sol + gen - self.width() - 24, ust + yuk - self.height() - 24

    def _konumu_yukle(self):
        kayit = konum_kaydi.oku(ayarlar.KONUM_DOSYASI) or self._varsayilan_konum()
        x, y = konum_kaydi.ekrana_sigdir(*kayit, self.width(), self.height(), self._ekran_alani())
        self.move(x, y)

    def _konumu_kaydet(self):
        konum_kaydi.kaydet(ayarlar.KONUM_DOSYASI, self.x(), self.y())

    def konumu_sifirla(self):
        x, y = self._varsayilan_konum()
        self.move(x, y)
        self._konumu_kaydet()
