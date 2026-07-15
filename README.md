# ASUS TUF Fan Control

Aplikasi GUI untuk mengontrol kipas laptop **ASUS TUF F15 (Core i7 Gen 11)** di **Linux Mint**.

![Screenshot](screenshot.png)

---

## Fitur

- 📊 **Dashboard** — Monitor suhu CPU/GPU dan RPM kipas secara real-time
- 🌀 **Fan Mode** — Pilih antara Silent / Balanced / Turbo dengan satu klik
- 📈 **Auto Fan Curve** — Atur threshold suhu untuk pergantian mode otomatis
- ⚙️ **Pengaturan** — Info sistem dan perintah terminal

## Cara Kerja

Aplikasi ini menggunakan kernel module `asus-nb-wmi` yang sudah ada di Linux
untuk mengubah **thermal policy** laptop. Ini adalah cara yang paling aman dan
didukung secara resmi di kernel Linux.

| Mode | Nilai | Efek |
|---|---|---|
| 🌙 Silent | `2` | Fan pelan, hemat daya |
| ⚡ Balanced | `0` | Seimbang (default) |
| 🔥 Turbo | `1` | Fan maksimal, performa penuh |

## Instalasi

```bash
# 1. Clone atau download project ini
cd ~/Documents/Fan\ Controll

# 2. Jalankan installer (akan meminta password sudo)
bash install.sh
```

Installer akan secara otomatis:
- Install dependensi (`python3-gi`, `lm-sensors`, dll.)
- Aktifkan kernel module `asus-nb-wmi`
- Setup izin akses (polkit + udev rules)
- Buat shortcut di menu aplikasi
- Jalankan deteksi sensor (`sensors-detect`)

## Menjalankan Tanpa Install

```bash
# Langsung dari folder project
python3 main.py
```

> **Catatan:** Ganti mode membutuhkan akses root. Gunakan `install.sh` untuk setup polkit
> rule agar tidak perlu ketik password setiap saat.

## Dependensi

- Python 3.8+
- python3-gi (PyGObject)
- gir1.2-gtk-4.0
- gir1.2-adw-1 (libadwaita)
- lm-sensors
- Kernel module: `asus-nb-wmi` (sudah ada di kernel Linux ≥ 5.10)

## Troubleshooting

### Thermal policy tidak tersedia
```bash
sudo modprobe asus-nb-wmi
cat /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy
```

### Sensor tidak terbaca
```bash
sudo apt install lm-sensors
sudo sensors-detect   # Jawab YES untuk semua
sensors
```

### Ganti mode minta password terus
```bash
# Jalankan install.sh sekali untuk setup polkit rule
bash install.sh
```

### GTK4 / Adwaita tidak tersedia
```bash
sudo apt install gir1.2-gtk-4.0 gir1.2-adw-1
```

## Struktur Project

```
Fan Controll/
├── main.py                    # Entry point
├── install.sh                 # Installer otomatis
├── README.md
├── src/
│   ├── fan_backend.py         # Backend: sensor, kontrol thermal policy
│   └── fan_gui.py             # GUI: GTK4 + Adwaita
└── system/
    ├── asus-fan-control.desktop  # App menu entry
    ├── asus-fan-control.service  # Systemd user service
    └── 90-asus-fan.rules         # Polkit rule
```

## Lisensi

MIT License — Bebas digunakan dan dimodifikasi.
