# 🐳 PROMEAT ERP - Windows Docker Desktop Ishga Tushirish Qo'llanmasi

Ushbu qo'llanma orqali PROMEAT ERP tizimini har qanday **Windows 10 / 11** yoki **Windows Server** kompyuterida **Docker Desktop** yordamida bir necha daqiqada ishga tushirishingiz mumkin.

---

## 📋 1. Talablar
1. Kompyuterda **Docker Desktop for Windows** o'rnatilgan va yoniq bo'lishi kerak.
   *(Agar o'rnatilmagan bo'lsa, rasmiy saytdan yuklab oling: [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/))*.
2. Docker sozlamalarida **WSL 2** integratsiyasi yoqilgan bo'lishi tavsiya etiladi.

---

## 🚀 2. Tezkor Ishga Tushirish (1-Klik Usuli)

Loyiha papkasida tayyor Windows buyruq fayllari (`.bat`) mavjud:

1. **Ishga tushirish:**
   - **`docker-start.bat`** fayli ustiga sichqonchani **2 marta bosing**.
   - Skript avtomatik ravishda Docker konteynerini yig'adi, fon rejimida ishga tushiradi va brauzeringizda **http://localhost:8080** manzilini ochib beradi.

2. **Konteynerni to'xtatish:**
   - **`docker-stop.bat`** faylini bosing. (Barcha ma'lumotlar `data/` papkasida to'liq xavfsiz saqlanadi).

3. **Jonli loglarni ko'rish:**
   - **`docker-logs.bat`** faylini bosing (1C sinxronizatsiya va tizim jarayonlarini ko'rish uchun).

4. **Ma'lumotlar bazasini zaxiralash (Backup):**
   - **`docker-backup.bat`** faylini bosing. U `backups/` papkasiga vaqt belgisi bilan `erp.db` nusxasini saqlaydi.

---

## 💻 3. Terminal (PowerShell / CMD) Orqali Ishga Tushirish

Agar buyruqlar satridan foydalanmoqchi bo'lsangiz:

```powershell
# 1. Loyiha papkasiga kiring:
cd promeat-erp

# 2. Docker konteynerini yig'ish va fonda ishga tushirish:
docker compose up -d --build

# 3. Holatini tekshirish:
docker compose ps

# 4. To'xtatish:
docker compose down
```

---

## 🌐 4. Tarmoqdan (Boshqa kompyuter yoki telefondan) Kirish

PROMEAT ERP konteyneri barcha tashqi ulanishlarni qabul qiladi (`0.0.0.0:8080`):
1. Windows serveringizning mahalliy IP manzilini biling (`ipconfig` orqali, masalan: `192.168.1.50`).
2. Shu Wi-Fi yoki lokal tarmoqdagi boshqa kompyuter, planshet yoki smartfon brauzeridan quyidagicha kiring:
   ```
   http://192.168.1.50:8080
   ```
*(Eslatma: Agar tarmoqdan ulanish bo'lmasa, Windows Firewall / Brandmauerda 8080-portga ruxsat berilganligini tekshiring).*

---

## 🔑 5. Boshlang'ich Foydalanuvchilar (Login va Parollar)

| Foydalanuvchi | Login | Parol | Roli | Huquqi |
|---|---|---|---|---|
| **Иргашев Алишер (Boshqaruvchi)** | `irgashev.a` | `admin123` | Admin | To'liq (Yozish/O'qish) |
| **Каримова Зарина (Bosh buxgalter)** | `karimova.z` | `karimova123` | Operator / Buxgalter | To'liq |
| **Турсунов Дилшод (Ombor mudiri)** | `tursunov.d` | `tursunov123` | Omborchi | To'liq |
| **Алимов Нодир (Savdo agenti)** | `alimov.n` | `alimov123` | Savdo agenti | To'liq |
| **Собиров Элбек (Haydovchi)** | `sobirov.e` | `sobirov123` | Haydovchi | To'liq |
| **Раҳмонов Отабек (Nazoratchi)** | `rahmonov.o` | `viewer123` | Kuzatuvchi | Faqat o'qish (Read-only) |

---

## 💾 6. Ma'lumotlar Qayerda Saqlanadi? (Data Persistence)

`docker-compose.yml` faylida havolalar (Volume Mounts) sozlangan:
- **`./data`** — SQLite ma'lumotlar bazasi (`erp.db`) to'g'ridan-to'g'ri Windows papkangizda saqlanadi. Konteyner o'chib yonsa ham hech qanday ma'lumot yo'qolmaydi!
- **`./exports`** — 1C:Korxona va Excel/CSV eksport qilingan barcha fayllar.
- **`./imports`** — 1C dan kelgan XML yoki qo'lda yuklangan tovar fayllari.

---

## 🛠️ Muammolar va Ularning Yechimi:
- **"Docker Desktop is not running" xatosi:** Windows tepsisida (tray) kit belgisi (Docker) yashil rangda ekanligini tekshiring.
- **8080-port band bo'lsa:** `docker-compose.yml` faylidagi `ports:` qismini `"8090:8080"` qilib o'zgartirishingiz va `http://localhost:8090` orqali kirishingiz mumkin.
