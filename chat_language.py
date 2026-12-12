"""Indonesian is the default, including for older configuration files."""
LANGUAGES = {"id": "Bahasa Indonesia", "en": "English"}

ENGLISH = {
    "Setting ChatOverlay": "ChatOverlay Settings",
    "Chat TikTok dan YouTube di atas game": "TikTok and YouTube in-game chat",
    "Bahasa": "Language", "Akun": "Accounts",
    "Username TikTok": "TikTok username", "Boleh tempel link profil": "Or paste a profile link",
    "Channel YouTube": "YouTube channel", "@namachannel, live dicari otomatis": "@handle to find a live stream",
    "Tampilan": "Appearance", "Miring": "Italic", "Tebal": "Bold",
    "Jumlah chat di layar": "Messages on screen", "Chat hilang setelah (detik)": "Fade after (seconds)",
    "Ukuran huruf": "Font size", "Tebal outline": "Outline width",
    "Warna": "Colors", "Nama": "Name", "Label TT / YT": "TT / YT labels",
    "Warna chat": "Chat color", "Warna nama": "Name color", "Warna outline": "Outline color",
    "Warna label TT": "TT label color", "Warna label YT": "YT label color",
    "setting": "settings", "geser": "move", "keluar": "exit",
    "Simpan": "Save", "Keluar overlay": "Exit overlay",
    "Posisi": "Position", "Ukuran kotak": "Panel size", "Kecil": "Small",
    "Sedang": "Medium", "Besar": "Large", "Tinggi": "Tall", "Lebar": "Wide",
    "Atas kiri": "Top left", "Atas tengah": "Top center", "Atas kanan": "Top right",
    "Tengah kiri": "Center left", "Tengah kanan": "Center right",
    "Bawah kiri": "Bottom left", "Bawah tengah": "Bottom center", "Bawah kanan": "Bottom right",
    "Selesai geser (F9)": "Finish moving (F9)", "Geser manual (F9)": "Move manually (F9)",
    "Setting (F7)": "Settings (F7)", "Keluar (F8)": "Exit (F8)",
    "Tarik untuk pindah": "Drag to move", "SELESAI": "DONE",
    "nyambung...": "Connecting...", "live selesai": "stream ended",
    "channel belum live": "channel is offline", "video tidak sedang live": "video is not live",
    "Masukkan username atau tautan profil/live TikTok yang valid.": "Enter a valid TikTok username, profile or live link.",
    "Paket TikTok terlalu besar": "TikTok packet too large",
    "Username TikTok kosong": "Missing TikTok username",
    "Akun tidak ditemukan atau belum live": "Account not found or offline",
    "Alamat server TikTok tidak valid": "Invalid TikTok server address",
    "Data koneksi TikTok tidak lengkap": "Incomplete TikTok connection data",
    "TikTok tidak merespons": "TikTok is not responding",
    "Windows tidak menerapkan batas RAM 50 MiB": "Windows could not apply the 50 MiB RAM limit",
    "belum ada setting, tekan F7": "No accounts configured. Press F7",
    "Gagal menyimpan setting": "Could not save settings",
    "ukuran huruf tidak tersimpan": "Could not save font size",
}


def translate(language, text):
    return ENGLISH.get(text, text) if language == "en" else text


def status_text(language, status):
    if isinstance(status, tuple):
        reason, seconds = status
        if language == "en":
            return f"Disconnected ({translate(language, reason)}), retrying in {seconds} s"
        return f"putus ({reason}), coba lagi {seconds} dtk"
    return translate(language, status)
