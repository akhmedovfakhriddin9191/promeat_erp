# PROMEAT ERP 2.0 - Go'sht va Kolbasa Zavodi & 1C Integratsiya Tizimi

PROMEAT go'sht va kolbasa mahsulotlari aylanmasi, ombor qoldiqlari, savdo agentlari buyurtmalari, ta'minlovchilar bilan o'zaro hisob-kitoblar (qarzdorlik nazorati) va **1C:Korxona (1С:Предприятие)** dasturi bilan to'liq integratsiyalashgan zamonaviy veb-dastur.

---

## 👥 Foydalanuvchilar va Kirish Huquqlari (RBAC)

Tizimda foydalanuvchilar 2 toifaga ajratilgan:
1. **✍️ To'liq huquq (Read & Write)**: Ko'rish, yangi tovar, kirim nakladnoy, to'lovlar, buyurtmalar olish va 1C sinxronizatsiyasi.
2. **🔒 Faqat ko'rish (Read-Only)**: Ma'lumotlarni, hisobotlarni va qoldiqlarni faqat ko'rish uchun (barcha o'zgartirish tugmalari yashiriladi va bloklanadi).

| Login | Parol | Lavozim / Mas'ul | Huquqi |
|---|---|---|---|
| `admin` | `admin123` | Иргашев А.Х. (Boshqaruvchi) | To'liq huquq (Read/Write) |
| `buxgalter` | `bux123` | Каримова Н. (Bosh buxgalter) | To'liq huquq (Read/Write) |
| `omborchi` | `ombor123` | Рахимов С. (Ombor mudiri) | To'liq huquq (Read/Write) |
| `agent` | `agent123` | Юлдашев Б. (Savdo agenti) | To'liq huquq (Read/Write) |
| `kuzatuvchi` | `viewer123` | Назаров Д. (Auditor / Nazoratchi) | **🔒 Faqat ko'rish (Read-Only)** |

---

## 🚀 Tizimni Ishga Tushirish

Terminalda quyidagi buyruqni bajarish kifoya:

```bash
cd /home/faxriddin/.gemini/antigravity/scratch/md-agent-erp
./run.sh
```

So'ngra brauzeringizda quyidagi manzilni oching:
👉 **[http://localhost:8000](http://localhost:8000)** (yoki `http://localhost:8080`)


---

## 📋 Asosiy Bo'limlar va Imkoniyatlar

### 1. `Tovarlar` (Mahsulotlar Katalogi)
- 1C Nomenklatura kodi, Shtrix-kodlar, Mahsulot toifalari (kategoriyalar), O'lchov birliklari.
- Tannarx (kirim narxi), Chakana sotuv narxi, Ulgurji narx.
- Barcha omborlardagi umumiy qoldiq va minimal qoldiq monitoringi ("Kam qolgan" signallari).
- Yangi tovar qo'shish va Excel formatida yuklab olish.

### 2. `Ombor (Sklad)` va `Mahsulot Miqdori` (Ombor Qoldiqlari)
- Har bir ombor (Asosiy ombor, 1-Avto ombor, 2-Avto agent mashinasi) bo'yicha qoldiqlar.
- Qoldiqlarning real tannarxi va kutilayotgan sotuv summasi hisob-kitobi.
- **Kirim hujjati (Приходная накладная)**: Ta'minlovchidan tovar qabul qilish va ombor qoldig'iga avtomatik qo'shish.
- **Tovar harakati jurnali**: Qachon, qaysi hujjat orqali qancha tovar kirgan yoki chiqqanligi tarixi.

### 3. Ta'minlovchilar & Qarzdorlik (Поставщики и Взаиморасчеты)
- Ta'minlovchilar kartotekasi (INN, Telefon, Mas'ul menejer, Manzil).
- **Qarzdorlik hisobi**:
  - Kirim nakladnoyi orqali qarz paydo bo'lishi (Kredit).
  - Kassa (RKO) yoki Bank to'lov topshirig'i orqali to'lov qilinib qarz kamayishi (Debet).
  - Real vaqtdagi qoldiq qarzdorlik (**Yakuniy Saldo**).
- **Акт сверки (Solishtirma dalolatnoma)**: Har bir ta'minlovchi bo'yicha to'liq hisob-kitob varaqasi, chop etish va Excelga yuklash.

### 4. `Zakaz (Buyurtmalar)` va `Tahrirdagi Buyurtmalar` (Savdo Buyurtmalari)
- Savdo agentlari tomonidan olingan buyurtmalar.
- Holatlar: *Tasdiqlandi*, *Yetkazildi*, *Tahrirda*, *Bekor qilindi*.
- Naqd, Plastik, Bank yoki **Nasiya/Qarz** to'lov turlari (nasiyaga sotilganda xaridor do'konning qarzi shakllanadi).
- Buyurtma qabul qilinganda ombor qoldig'idan tovarlar avtomatik yechiladi.

### 5. `1C ga yuklash` (1C bilan 100% Avtomatik Integratsiya)
- **Avtomatik Foniy Dvigatel (Auto-Sync Daemon)**:
  - Tizim foniy rejimda (har 15-30 soniyada) ishlaydi.
  - Savdo agentlari dasturda yangi buyurtma yaratgan zahoti, u avtomatik ravishda 1C formatiga o'girilib, 1C ga uzatiladi.
  - 1C dan kelgan yangi qoldiqlar va ta'minlovchilar qarz saldosi to'g'ridan-to'g'ri yangilanadi.
- **1C Webhook / REST API**:
  - `GET /api/1c/webhook/pending-orders` — 1C serveri (`newbigserver`) yangi buyurtmalarni avtomatik tortib olishi uchun.
  - `POST /api/1c/webhook/push-stock-and-debts` — 1C serveri real vaqtdagi qoldiqlar va qarzdorlikni tizimga avtomat jo'natishi uchun.
- **Standart Qo'lda Almashinuv (CommerceML XML va Excel)**:
  - Istalgan vaqtda bitta tugma bilan XML yoki Excel fayl qilib olish imkoniyati ham saqlangan.

### 6. `Marshrutlar` (Savdo Vakillari Marshrutlari)
- Agentlar (masalan: Irgashev A.X., Alimov N.S.) bo'yicha haftalik tashrif rejalari (Dushanba-Shanba).
- Marshrutga biriktirilgan do'konlar, ularning manzillari, telefonlari va qarz balansi.

### 7. `Realizatsiya hisoboti` va `Umumiy Hisobotlar`
- Sotilgan mahsulotlar miqdori, jami tushum, tannarx va **sof yalpi foyda (marja)** tahlili.
- 1 ta tugma bilan Word yoki Excel formatida hisobotlarni yuklab olish.

---

## 🛠️ Texnik Tuzilma

```
md-agent-erp/
├── backend/
│   ├── server.py        # Tornado REST API va Web server
│   ├── database.py      # SQLite sxemasi va ulanishlar
│   ├── c1_service.py    # 1C CommerceML XML generator/parser & Excel modullari
│   ├── seed_data.py     # Namunaviy ma'lumotlar generatori
│   └── test_suite.py    # Avtomatlashtirilgan testlar
├── frontend/
│   ├── index.html       # MD Agent 2.0 interfeysi
│   ├── css/style.css    # MD stillari va dizayni
│   └── js/app.js        # Boshqaruv mantig'i, kassa, qarz, 1C integratsiya
├── exports/             # 1C uchun tayyorlangan XML fayllar
├── data/
│   └── erp.db        # Ma'lumotlar bazasi
└── run.sh               # Ishga tushiruvchi skript
```
