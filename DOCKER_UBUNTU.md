# PROMEAT ERP - Ubuntu va Linux uchun Docker Qo'llanmasi

Ushbu qo'llanma orqali siz **PROMEAT ERP (Go'sht va Kolbasa Zavodi Tizimi)** ni Ubuntu 20.04 / 22.04 / 24.04 serverlarida Docker konteyneri sifatida oson ishga tushirishingiz mumkin.

---

## 🚀 1. Tezkor Ishga Tushirish (1 ta buyruq)

Loyiha papkasida bo'lsangiz, tayyor skriptni ishga tushiring:

```bash
./docker-start.sh
```

yoki standart Docker Compose orqali:

```bash
docker compose up -d --build
```
*(Agar huquq yetarli bo'lmasa, `sudo docker compose up -d --build` deb yozing)*.

Ishga tushgach:
- **Brauzerda:** `http://<SERVER_IP>:8080` yoki `http://localhost:8080`
- **Mobil PWA:** Telefoningizdan brauzer orqali ochib, *"O'rnatish"* tugmasini bosing.

---

## 🛠 2. Agar Ubuntu'da Docker hali o'rnatilmagan bo'lsa

Ubuntu serveringizda Docker va Docker Compose'ni o'rnatish uchun quyidagi buyruqlarni bajaring:

```bash
# Tizimni yangilash
sudo apt update && sudo apt upgrade -y

# Docker va Docker Compose plaginini o'rnatish
sudo apt install -y docker.io docker-compose-v2

# Joriy foydalanuvchini docker guruhiga qo'shish (sudodan foydalanmaslik uchun)
sudo usermod -aG docker $USER

# Docker xizmatini yoqish
sudo systemctl enable --now docker
```
*(Guruh o'zgarishi kuchga kirishi uchun `newgrp docker` buyrug'ini bering yoki serverdan chiqib qayta kiring)*.

---

## 🎮 3. Konteynerni Boshqarish Skriptlari

Loyiha ichida barcha amallarni bajarish uchun tayyor qulay skriptlar yaratilgan:

| Skript | Vazifasi |
|---|---|
| `./docker-start.sh` | Konteynerni quradi va fonda ishga tushiradi |
| `./docker-stop.sh` | Konteynerni xavfsiz to'xtatadi |
| `./docker-restart.sh` | Konteynerni qayta ishga tushiradi |
| `./docker-logs.sh` | Jonli ishlash loglarini ko'rsatadi (Chiqish uchun: `Ctrl+C`) |
| `./docker-backup.sh` | Baza (`erp.db`, `germes.db`) va eksport fayllarini `backups/` papkasiga arxivlaydi |

---

## 💾 4. Ma'lumotlar Qayerda Saqlanadi? (Data Persistence)

Konteyner o'chirilsa yoki qayta qurilsa ham, ma'lumotlar yo'qolmaydi. Docker hostdagi quyidagi papkalarni konteyner bilan ulaydi:

- `./data/` — SQLite ma'lumotlar bazalari (`erp.db`, `germes.db`) va 1C sozlamalari.
- `./exports/` — 1C bilan almashinuv fayllari va eksport hujjatlari.
- `./imports/` — 1C dan kelgan buyurtma va tovar qoldiqlari XML fayllari.
- `./backups/` — Avtomatik zaxira nusxalar (`.tar.gz`).

---

## 🛡 5. Ubuntu Xavfsizlik Devori (UFW Firewall)

Agar Ubuntu serveringizda UFW yoqilgan bo'lsa, 8080-portni oching:

```bash
sudo ufw allow 8080/tcp
sudo ufw status
```

---

## ⚙️ 6. Ubuntu Yuklanganda Avtomatik Ishga Tushirish (Systemd)

Server qayta yoqilganda (reboot) PROMEAT ERP konteyneri avtomatik tarzda o'zi yoqilishi uchun tayyor `promeat-erp.service` faylidan foydalaning:

```bash
# 1. Xizmat faylini tizimga ko'chirish
sudo cp promeat-erp.service /etc/systemd/system/

# 2. Xizmatni yangilash va yoqish
sudo systemctl daemon-reload
sudo systemctl enable promeat-erp.service

# 3. Xizmatni ishga tushirish
sudo systemctl start promeat-erp.service

# 4. Holatini tekshirish
sudo systemctl status promeat-erp.service
```

---

## 🌐 7. Nginx va SSL (HTTPS) Ulash (Ixtiyoriy)

Agar dasturni o'zingizning domeningiz orqali (masalan, `erp.promeat.uz`) va xavfsiz HTTPS bilan ishlatmoqchi bo'lsangiz:

1. Nginx o'rnating:
   ```bash
   sudo apt install -y nginx certbot python3-certbot-nginx
   ```

2. Yangi konfiguratsiya yarating (`/etc/nginx/sites-available/promeat.conf`):
   ```nginx
   server {
       server_name erp.promeat.uz;

       location / {
           proxy_pass http://127.0.0.1:8080;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
           proxy_http_version 1.1;
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection "upgrade";
       }
   }
   ```

3. Saytni faollashtiring va SSL sertifikat oling:
   ```bash
   sudo ln -s /etc/nginx/sites-available/promeat.conf /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d erp.promeat.uz
   ```
