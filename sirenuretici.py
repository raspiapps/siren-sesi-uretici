import os
import shutil
import subprocess
import tempfile
import gi
import numpy as np
from scipy.io import wavfile

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Atk


class SirenUreticiPenceresi(Gtk.Window):
    def __init__(self):
        super().__init__(title="Siren Sesi Üretici")
        self.set_default_size(520, 480)
        self.set_border_width(16)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.calan_islem = None
        self.gecici_dosya = None

        ana_kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(ana_kutu)

        baslik = Gtk.Label()
        baslik.set_markup("<b>Siren ve Uyarı Tonu Sentezleyici</b>")
        baslik.set_halign(Gtk.Align.START)
        ana_kutu.pack_start(baslik, False, False, 0)

        izgara = Gtk.Grid()
        izgara.set_column_spacing(12)
        izgara.set_row_spacing(10)
        ana_kutu.pack_start(izgara, True, True, 0)

        self.tur_combo = Gtk.ComboBoxText()
        turler = [
            ("sivil_savunma", "Sivil Savunma / Afet Sireni (Yükselen-Alçalan)"),
            ("polis_yelp", "Hızlı İkili Ton (Polis / Acil Durum)"),
            ("ambulans_hilow", "Çift Tonlu Geçiş (Ambulans / İtfaiye)"),
            ("nukleer_alarm", "Kesik Kesik Darbeli Uyarı Tonu"),
            ("sabit_ton", "Sabit Frekans Test Tonu")
        ]
        for kod, ad in turler:
            self.tur_combo.append(kod, ad)
        self.tur_combo.set_active(0)
        self.tur_combo.connect("changed", self.tur_degisti)
        self._satir_ekle(izgara, 0, "Siren Profili:", self.tur_combo)

        self.dalga_combo = Gtk.ComboBoxText()
        dalgalar = [
            ("sine", "Sinüs Dalgası (Yumuşak ve Net)"),
            ("square", "Kare Dalga (Sert ve Keskin)"),
            ("sawtooth", "Testere Dişi Dalga (Mekanik Motor Sireni)")
        ]
        for kod, ad in dalgalar:
            self.dalga_combo.append(kod, ad)
        self.dalga_combo.set_active(0)
        self._satir_ekle(izgara, 1, "Dalga Formu:", self.dalga_combo)

        self.alt_frekans = Gtk.SpinButton.new_with_range(100, 5000, 10)
        self.alt_frekans.set_value(420)
        self._satir_ekle(izgara, 2, "Alt Frekans (Hz):", self.alt_frekans)

        self.ust_frekans = Gtk.SpinButton.new_with_range(200, 8000, 10)
        self.ust_frekans.set_value(960)
        self._satir_ekle(izgara, 3, "Üst Frekans (Hz):", self.ust_frekans)

        self.hiz_spin = Gtk.SpinButton.new_with_range(0.1, 15.0, 0.1)
        self.hiz_spin.set_digits(1)
        self.hiz_spin.set_value(0.3)
        self._satir_ekle(izgara, 4, "Döngü Hızı (Hz):", self.hiz_spin)

        self.sure_spin = Gtk.SpinButton.new_with_range(1, 300, 1)
        self.sure_spin.set_value(10)
        self._satir_ekle(izgara, 5, "Kayıt Süresi (Saniye):", self.sure_spin)

        self.ses_olcek = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 5)
        self.ses_olcek.set_value(85)
        self.ses_olcek.set_value_pos(Gtk.PositionType.RIGHT)
        self._satir_ekle(izgara, 6, "Ses Yüksekliği (%):", self.ses_olcek)

        self.durum_etiketi = Gtk.Label(label="Sistem hazır. Parametreleri seçerek işlem yapabilirsiniz.")
        self.durum_etiketi.set_halign(Gtk.Align.START)
        self.durum_etiketi.get_accessible().set_role(Atk.Role.STATUSBAR)
        ana_kutu.pack_start(self.durum_etiketi, False, False, 4)

        dugme_kutusu = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        dugme_kutusu.set_homogeneous(True)
        ana_kutu.pack_start(dugme_kutusu, False, False, 0)

        self.dinle_dugme = Gtk.Button(label="Önizlemeyi Başlat")
        self.dinle_dugme.connect("clicked", self.onizleme_baslat)
        dugme_kutusu.pack_start(self.dinle_dugme, True, True, 0)

        self.durdur_dugme = Gtk.Button(label="Durdur")
        self.durdur_dugme.set_sensitive(False)
        self.durdur_dugme.connect("clicked", self.onizleme_durdur)
        dugme_kutusu.pack_start(self.durdur_dugme, True, True, 0)

        self.kaydet_dugme = Gtk.Button(label="WAV Olarak Kaydet")
        self.kaydet_dugme.connect("clicked", self.wav_kaydet)
        dugme_kutusu.pack_start(self.kaydet_dugme, True, True, 0)

        self.connect("destroy", self.pencere_kapandi)

    def _satir_ekle(self, izgara, satir, etiket_metni, bilesen):
        etiket = Gtk.Label(label=etiket_metni)
        etiket.set_halign(Gtk.Align.START)
        etiket.set_mnemonic_widget(bilesen)
        bilesen.set_hexpand(True)
        bilesen.get_accessible().set_name(etiket_metni.replace(":", ""))
        izgara.attach(etiket, 0, satir, 1, 1)
        izgara.attach(bilesen, 1, satir, 1, 1)

    def tur_degisti(self, combo):
        secim = combo.get_active_id()
        if secim == "sivil_savunma":
            self.alt_frekans.set_value(420)
            self.ust_frekans.set_value(960)
            self.hiz_spin.set_value(0.3)
            self.dalga_combo.set_active_id("sawtooth")
        elif secim == "polis_yelp":
            self.alt_frekans.set_value(650)
            self.ust_frekans.set_value(1450)
            self.hiz_spin.set_value(3.5)
            self.dalga_combo.set_active_id("sine")
        elif secim == "ambulans_hilow":
            self.alt_frekans.set_value(670)
            self.ust_frekans.set_value(890)
            self.hiz_spin.set_value(1.2)
            self.dalga_combo.set_active_id("square")
        elif secim == "nukleer_alarm":
            self.alt_frekans.set_value(500)
            self.ust_frekans.set_value(1100)
            self.hiz_spin.set_value(1.5)
            self.dalga_combo.set_active_id("sawtooth")
        elif secim == "sabit_ton":
            self.alt_frekans.set_value(1000)
            self.ust_frekans.set_value(1000)
            self.hiz_spin.set_value(1.0)
            self.dalga_combo.set_active_id("sine")

    def ses_verisi_uret(self):
        ornekleme_hizi = 44100
        sure = self.sure_spin.get_value()
        f_alt = self.alt_frekans.get_value()
        f_ust = self.ust_frekans.get_value()
        hiz = self.hiz_spin.get_value()
        ses_yuzdesi = self.ses_olcek.get_value() / 100.0
        tur = self.tur_combo.get_active_id()
        dalga = self.dalga_combo.get_active_id()

        t = np.linspace(0, sure, int(ornekleme_hizi * sure), endpoint=False)

        if tur == "sivil_savunma":
            mod = 0.5 * (1 - np.cos(2 * np.pi * hiz * t))
            anlik_frekans = f_alt + (f_ust - f_alt) * mod
        elif tur == "polis_yelp":
            mod = 0.5 * (1 + np.sin(2 * np.pi * hiz * t))
            anlik_frekans = f_alt + (f_ust - f_alt) * mod
        elif tur == "ambulans_hilow":
            kare_mod = np.where(np.sin(2 * np.pi * hiz * t) >= 0, 1.0, 0.0)
            anlik_frekans = f_alt + (f_ust - f_alt) * kare_mod
        elif tur == "nukleer_alarm":
            testere = (t * hiz) % 1.0
            anlik_frekans = f_alt + (f_ust - f_alt) * testere
        else:
            anlik_frekans = np.full_like(t, f_alt)

        faz = 2 * np.pi * np.cumsum(anlik_frekans) / ornekleme_hizi

        if dalga == "sine":
            sinyal = np.sin(faz)
        elif dalga == "square":
            sinyal = np.sign(np.sin(faz))
        else:
            sinyal = 2 * ((faz / (2 * np.pi)) % 1.0) - 1

        if tur == "nukleer_alarm":
            zarf = np.where((t * hiz) % 1.0 < 0.85, 1.0, 0.0)
            sinyal = sinyal * zarf

        yumusatma_uzunlugu = int(ornekleme_hizi * 0.02)
        if len(sinyal) > yumusatma_uzunlugu * 2:
            sinyal[:yumusatma_uzunlugu] *= np.linspace(0, 1, yumusatma_uzunlugu)
            sinyal[-yumusatma_uzunlugu:] *= np.linspace(1, 0, yumusatma_uzunlugu)

        sinyal = sinyal * ses_yuzdesi
        pcm_veri = np.int16(np.clip(sinyal, -1.0, 1.0) * 32767)
        return ornekleme_hizi, pcm_veri

    def onizleme_baslat(self, dugme):
        self.onizleme_durdur(None)
        self.durum_etiketi.set_text("Ses sentezleniyor ve oynatılıyor...")
        ornekleme_hizi, pcm_veri = self.ses_verisi_uret()

        fd, yol = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        self.gecici_dosya = yol
        wavfile.write(yol, ornekleme_hizi, pcm_veri)

        if shutil.which("paplay"):
            komut = ["paplay", yol]
        else:
            komut = ["aplay", "-D", "default", "-q", yol]

        self.calan_islem = subprocess.Popen(komut)
        self.dinle_dugme.set_sensitive(False)
        self.durdur_dugme.set_sensitive(True)

    def onizleme_durdur(self, dugme):
        if self.calan_islem and self.calan_islem.poll() is None:
            self.calan_islem.terminate()
            self.calan_islem.wait()
        self.calan_islem = None
        if self.gecici_dosya and os.path.exists(self.gecici_dosya):
            os.remove(self.gecici_dosya)
            self.gecici_dosya = None
        self.dinle_dugme.set_sensitive(True)
        self.durdur_dugme.set_sensitive(False)
        self.durum_etiketi.set_text("Oynatma durduruldu.")

    def wav_kaydet(self, dugme):
        diyalog = Gtk.FileChooserDialog(
            title="WAV Dosyasını Kaydet",
            parent=self,
            action=Gtk.FileChooserAction.SAVE
        )
        diyalog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK
        )
        diyalog.set_do_overwrite_confirmation(True)
        diyalog.set_current_name("siren_sesi.wav")

        filtre = Gtk.FileFilter()
        filtre.set_name("WAV Ses Dosyaları (*.wav)")
        filtre.add_pattern("*.wav")
        diyalog.add_filter(filtre)

        yanit = diyalog.run()
        if yanit == Gtk.ResponseType.OK:
            hedef_yol = diyalog.get_filename()
            if not hedef_yol.lower().endswith(".wav"):
                hedef_yol += ".wav"
            diyalog.destroy()

            self.durum_etiketi.set_text("WAV dosyası oluşturuluyor...")
            ornekleme_hizi, pcm_veri = self.ses_verisi_uret()
            wavfile.write(hedef_yol, ornekleme_hizi, pcm_veri)
            self.durum_etiketi.set_text(f"Dosya kaydedildi: {os.path.basename(hedef_yol)}")
        else:
            diyalog.destroy()

    def pencere_kapandi(self, pencere):
        self.onizleme_durdur(None)
        Gtk.main_quit()


if __name__ == "__main__":
    pencere = SirenUreticiPenceresi()
    pencere.show_all()
    Gtk.main()
