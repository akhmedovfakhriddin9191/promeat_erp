import sqlite3
import os
import hmac
import hashlib
import secrets
from typing import List, Dict, Any, Optional

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "erp.db")

def get_db_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Mahsulotlar (Товары)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code_1c TEXT UNIQUE,
        barcode TEXT UNIQUE,
        name TEXT NOT NULL,
        category TEXT DEFAULT 'Umumiy',
        unit TEXT DEFAULT 'dona',
        cost_price REAL DEFAULT 0.0,
        price REAL NOT NULL,
        wholesale_price REAL DEFAULT 0.0,
        min_stock INTEGER DEFAULT 10,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2. Omborlar (Склады)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS warehouses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code_1c TEXT UNIQUE,
        name TEXT NOT NULL,
        address TEXT,
        is_default INTEGER DEFAULT 0
    );
    """)

    # 3. Ombor qoldiqlari (Остатки на складах)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stock (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        quantity REAL DEFAULT 0.0,
        FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
        UNIQUE(product_id, warehouse_id)
    );
    """)

    # 4. Ta'minlovchilar (Поставщики)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS suppliers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code_1c TEXT UNIQUE,
        name TEXT NOT NULL,
        phone TEXT,
        contact_person TEXT,
        inn TEXT,
        address TEXT,
        current_debt REAL DEFAULT 0.0, -- Musbat bo'lsa biz qarzmiz, manfiy bo'lsa oldindan to'lov (avans)
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 5. Savdo marshrutlari (МД_Маршрут)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS routes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        agent_name TEXT NOT NULL,
        visit_day TEXT DEFAULT 'Dushanba-Shanba'
    );
    """)

    # 6. Mijozlar / Xaridorlar (Клиенты)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code_1c TEXT UNIQUE,
        name TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        inn TEXT,
        route_id INTEGER,
        debt_balance REAL DEFAULT 0.0,
        FOREIGN KEY (route_id) REFERENCES routes(id) ON DELETE SET NULL
    );
    """)

    # 7. Buyurtmalar (МД_Заказ va МД_Заказы на редактирования)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT UNIQUE NOT NULL,
        order_date TEXT NOT NULL,
        customer_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        agent_name TEXT DEFAULT 'Иргашев А.Х.',
        status TEXT DEFAULT 'Tasdiqlandi', -- Qoralama, Tahrirda, Tasdiqlandi, Yetkazildi, Bekor qilindi
        payment_type TEXT DEFAULT 'Naqd', -- Naqd, Plastik, Bank, Nasiya
        total_amount REAL DEFAULT 0.0,
        paid_amount REAL DEFAULT 0.0,
        is_exported_to_1c INTEGER DEFAULT 0,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES customers(id),
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
    );
    """)

    # 8. Buyurtma tovarlari (Табличная часть заказа)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity REAL NOT NULL,
        price REAL NOT NULL,
        total REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    # 9. Ta'minlovchidan kirim nakladnoylari (Приходная накладная / Поступление товаров)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS supplier_invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT UNIQUE NOT NULL,
        doc_date TEXT NOT NULL,
        supplier_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        total_amount REAL NOT NULL,
        notes TEXT,
        is_exported_to_1c INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
    );
    """)

    # 10. Kirim nakladnoy tovarlari
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS supplier_invoice_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity REAL NOT NULL,
        cost_price REAL NOT NULL,
        total REAL NOT NULL,
        FOREIGN KEY (invoice_id) REFERENCES supplier_invoices(id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    # 11. Ta'minlovchiga to'lovlar (Расходный кассовый ордер / Списание с р/с)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS supplier_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_number TEXT UNIQUE NOT NULL,
        payment_date TEXT NOT NULL,
        supplier_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        payment_method TEXT DEFAULT 'Kassa', -- Kassa, Bank, Karta
        notes TEXT,
        is_exported_to_1c INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
    );
    """)

    # 12. Tovar harakati (Движение товаров / МД_Количество_продукции)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stock_movements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_type TEXT NOT NULL, -- Kirim, Chiqim/Sotuv, Spisanie, 1C Sinxronizatsiya
        doc_id INTEGER,
        product_id INTEGER NOT NULL,
        warehouse_id INTEGER NOT NULL,
        qty_change REAL NOT NULL, -- Musbat kirim, manfiy chiqim
        balance_after REAL DEFAULT 0.0,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        FOREIGN KEY (product_id) REFERENCES products(id),
        FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
    );
    """)

    # 13. 1C Sinxronizatsiya loglari
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS c1_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        operation TEXT NOT NULL, -- Eksport 1C (XML), Import 1C (XML), Excel Import/Export
        status TEXT NOT NULL, -- Muvaffaqiyatli, Xatolik
        details TEXT,
        file_path TEXT
    );
    """)

    # 14. Foydalanuvchilar va Huquqlar (Users & RBAC)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,       -- admin, operator, warehouse, agent, viewer
        permission TEXT NOT NULL, -- read_write, read_only
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Agar eski bazada inn ustuni bo'lmasa, qo'shamiz
    try:
        cursor.execute("ALTER TABLE customers ADD COLUMN inn TEXT")
    except Exception:
        pass

    # Yangi ustunlar migratsiyasi
    # 1. products: currency
    cursor.execute("PRAGMA table_info(products)")
    p_cols = [c[1] for c in cursor.fetchall()]
    if "currency" not in p_cols:
        cursor.execute("ALTER TABLE products ADD COLUMN currency TEXT DEFAULT 'UZS'")

    # 2. routes: driver_id, driver_name, driver_phone
    cursor.execute("PRAGMA table_info(routes)")
    r_cols = [c[1] for c in cursor.fetchall()]
    if "color" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN color TEXT DEFAULT '#2563eb'")
    if "description" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN description TEXT DEFAULT ''")
    if "driver_id" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN driver_id INTEGER")
    if "driver_name" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN driver_name TEXT DEFAULT ''")
    if "driver_phone" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN driver_phone TEXT DEFAULT ''")
    if "status" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN status TEXT DEFAULT 'Jarayonda'")
    if "comment" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN comment TEXT DEFAULT ''")
    if "updated_at" not in r_cols:
        cursor.execute("ALTER TABLE routes ADD COLUMN updated_at TEXT DEFAULT ''")

    # 3. orders: route_id, receiver_name, receiver_phone
    cursor.execute("PRAGMA table_info(orders)")
    o_cols = [c[1] for c in cursor.fetchall()]
    if "route_id" not in o_cols:
        cursor.execute("ALTER TABLE orders ADD COLUMN route_id INTEGER")
    if "receiver_name" not in o_cols:
        cursor.execute("ALTER TABLE orders ADD COLUMN receiver_name TEXT DEFAULT ''")
    if "receiver_phone" not in o_cols:
        cursor.execute("ALTER TABLE orders ADD COLUMN receiver_phone TEXT DEFAULT ''")
    if "c1_doc_number" not in o_cols:
        cursor.execute("ALTER TABLE orders ADD COLUMN c1_doc_number TEXT DEFAULT ''")

    # 4. customers: contact_person, latitude, longitude, visit_order
    cursor.execute("PRAGMA table_info(customers)")
    c_cols = [c[1] for c in cursor.fetchall()]
    if "contact_person" not in c_cols:
        cursor.execute("ALTER TABLE customers ADD COLUMN contact_person TEXT DEFAULT ''")
    if "latitude" not in c_cols:
        cursor.execute("ALTER TABLE customers ADD COLUMN latitude REAL DEFAULT 41.311081")
    if "longitude" not in c_cols:
        cursor.execute("ALTER TABLE customers ADD COLUMN longitude REAL DEFAULT 69.240562")
    if "visit_order" not in c_cols:
        cursor.execute("ALTER TABLE customers ADD COLUMN visit_order INTEGER DEFAULT 1")

    # 5. users: phone
    cursor.execute("PRAGMA table_info(users)")
    u_cols = [c[1] for c in cursor.fetchall()]
    if "phone" not in u_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")

    # Boshlang'ich foydalanuvchilarni tekshirish va yaratish
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        default_users = [
            ("irgashev.a", hash_password("admin123"), "Иргашев Алишер Х.", "admin", "read_write"),
            ("karimova.z", hash_password("karimova123"), "Каримова Зарина М.", "operator", "read_write"),
            ("tursunov.d", hash_password("tursunov123"), "Турсунов Дилшод", "warehouse", "read_write"),
            ("alimov.n", hash_password("alimov123"), "Алимов Нодир С.", "agent", "read_write"),
            ("sobirov.e", hash_password("sobirov123"), "Собиров Элбек", "driver", "read_write"),
            ("rahmonov.o", hash_password("viewer123"), "Раҳмонов Отабек", "viewer", "read_only")
        ]
        cursor.executemany("""
            INSERT INTO users (username, password_hash, full_name, role, permission)
            VALUES (?, ?, ?, ?, ?)
        """, default_users)
    # Familiya bo'yicha korporativ loginlarga xavfsiz yangilash
    migration_map = [
        ('admin', 'irgashev.a', 'Иргашев Алишер Х.'),
        ('buxgalter', 'karimova.z', 'Каримова Зарина М.'),
        ('omborchi', 'tursunov.d', 'Турсунов Дилшод'),
        ('agent', 'alimov.n', 'Алимов Нодир С.'),
        ('kuzatuvchi', 'rahmonov.o', 'Раҳмонов Отабек')
    ]
    for old_u, new_u, fname in migration_map:
        cursor.execute("SELECT COUNT(*) FROM users WHERE username = ?", (new_u,))
        if cursor.fetchone()[0] == 0:
            cursor.execute("UPDATE users SET username = ?, full_name = ? WHERE username = ?", (new_u, fname, old_u))
        else:
            cursor.execute("DELETE FROM users WHERE username = ?", (old_u,))

    # 15. Tizim sozlamalari (System Settings & 1C & Telegram Configuration)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    """)

    default_settings = [
        ("c1_server_url", "http://localhost:8080/api/mock-1c"),
        ("c1_username", "promeat_sync"),
        ("c1_password", "sync_pass_123"),
        ("c1_auth_type", "basic"),
        ("c1_enabled", "0"),
        ("c1_auto_sync_interval", "60"),
        ("c1_endpoint_stock", "/stock"),
        ("c1_endpoint_debts", "/debts"),
        ("c1_endpoint_orders", "/orders"),
        ("c1_endpoint_ping", "/ping"),
        ("c1_webhook_token", secrets.token_urlsafe(32)),
        ("auth_secret", secrets.token_hex(32)),
        ("telegram_bot_token", "8991205092:AAGGrNpPYD-Kpf54xlxXGdavcwcxO0Y56OU"),
        ("telegram_chat_id", ""),
        ("telegram_enabled", "1")
    ]
    cursor.executemany("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", default_settings)
    # Agar telegram_bot_token bo'sh yoki eski bo'lsa yangilaymiz
    cursor.execute("UPDATE settings SET value = '8991205092:AAGGrNpPYD-Kpf54xlxXGdavcwcxO0Y56OU' WHERE key = 'telegram_bot_token' AND (value = '' OR value IS NULL)")

    cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'sobirov.e'")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO users (username, password_hash, full_name, role, permission, phone) VALUES (?, ?, ?, ?, ?, ?)",
                       ("sobirov.e", hash_password("sobirov123"), "Собиров Элбек (Haydovchi / Ekspeditor)", "driver", "read_write", "+998 90 123-45-67"))
    else:
        cursor.execute("UPDATE users SET phone = '+998 90 123-45-67' WHERE username = 'sobirov.e' AND (phone = '' OR phone IS NULL)")

    # Yangi (bo'sh) bazada demo yo'nalishlar, ombor va tovarlar hali yo'q (ular seed_data.py da yaratiladi).
    # Quyidagi demo yangilanishlar ularga FOREIGN KEY orqali bog'langani uchun faqat ular mavjud bo'lsa bajariladi.
    cursor.execute("SELECT COUNT(*) FROM routes WHERE id IN (1, 2, 3)")
    routes_ready = cursor.fetchone()[0] == 3
    cursor.execute("SELECT COUNT(*) FROM warehouses WHERE id = 1")
    warehouse_ready = cursor.fetchone()[0] == 1
    cursor.execute("SELECT COUNT(*) FROM products WHERE id IN (1, 6, 10)")
    products_ready = cursor.fetchone()[0] == 3
    if not (routes_ready and warehouse_ready and products_ready):
        conn.commit()
        conn.close()
        return

    # Mavjud yo'nalishlar nomlarini tozalash, rang va haydovchi biriktirish
    cursor.execute("""
        UPDATE routes 
        SET name = '1-Yo''nalish: Yunusobod - Hasanboy', 
            color = '#2563eb', 
            agent_name = 'Алимов Нодир (alimov.n)',
            driver_name = 'Собиров Элбек',
            driver_phone = '+998 90 123-45-67'
        WHERE id = 1
    """)
    cursor.execute("""
        UPDATE routes 
        SET name = '2-Yo''nalish: Chilonzor - Uchtepa', 
            color = '#dc2626', 
            agent_name = 'Собиров Элбек (sobirov.e)',
            driver_name = 'Собиров Элбек',
            driver_phone = '+998 90 123-45-67'
        WHERE id = 2
    """)
    cursor.execute("""
        UPDATE routes 
        SET name = '3-Yo''nalish: Sergeli - Mirobod', 
            color = '#16a34a', 
            agent_name = 'Иргашев Алишер (irgashev.a)',
            driver_name = 'Иргашев Алишер',
            driver_phone = '+998 97 700-11-22'
        WHERE id = 3
    """)

    # Mavjud do'konlar koordinatalari va kontakt shaxslarini yangilash
    cursor.execute("UPDATE customers SET latitude = 41.3654, longitude = 69.2891, route_id = 1, visit_order = 1, contact_person = 'Rustamov Jasur' WHERE id = 2") # Havas Yunusobod 12
    cursor.execute("UPDATE customers SET latitude = 41.3812, longitude = 69.2615, route_id = 1, visit_order = 2, contact_person = 'Olimov Sarvar' WHERE id = 4") # Promeat Hasanboy
    cursor.execute("UPDATE customers SET latitude = 41.2915, longitude = 69.2312, route_id = 2, visit_order = 1, contact_person = 'Mamatov Aziz' WHERE id = 3") # Makro Novza
    cursor.execute("UPDATE customers SET latitude = 41.2721, longitude = 69.1895, route_id = 2, visit_order = 2, contact_person = 'Sobirov Farhod' WHERE id = 5") # Baraka Chilonzor
    cursor.execute("UPDATE customers SET latitude = 41.2289, longitude = 69.2198, route_id = 3, visit_order = 1, contact_person = 'To''rayev Ilhom' WHERE id = 1") # Korzinka Sergeli

    # Qo'shimcha haqiqiy savdo nuqtalari
    cursor.execute("SELECT COUNT(*) FROM customers WHERE code_1c = 'CUST-PM-006'")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO customers (code_1c, name, phone, address, inn, route_id, debt_balance, latitude, longitude, visit_order, contact_person)
            VALUES ('CUST-PM-006', 'Oloy Dehqon Bozori 14-do''kon', '+998 97 111-22-33', 'Amir Temur shoh ko''chasi, Oloy', '302334455', 1, 1200000.0, 41.3216, 69.2818, 3, 'Karimov Nodir')
        """)
    cursor.execute("SELECT COUNT(*) FROM customers WHERE code_1c = 'CUST-PM-007'")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO customers (code_1c, name, phone, address, inn, route_id, debt_balance, latitude, longitude, visit_order, contact_person)
            VALUES ('CUST-PM-007', 'Chorsu Go''sht Rastalari №44', '+998 90 333-44-55', 'Eski shahar, Chorsu', '308990011', 2, 850000.0, 41.3267, 69.2359, 3, 'Yunusov Shavkat')
        """)
    cursor.execute("SELECT COUNT(*) FROM customers WHERE code_1c = 'CUST-PM-008'")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
            INSERT INTO customers (code_1c, name, phone, address, inn, route_id, debt_balance, latitude, longitude, visit_order, contact_person)
            VALUES ('CUST-PM-008', 'Qo''yliq Dehqon Bozori Meat Shop', '+998 93 555-66-77', 'Farg''ona yo''li, Qo''yliq 1', '307778899', 3, 2100000.0, 41.2412, 69.3364, 2, 'G''ulomov Otabek')
        """)

    # Havas Diskaunter - Yunusobod 20
    cursor.execute("SELECT id FROM customers WHERE name LIKE '%Yunusobod 20%'")
    c_y20 = cursor.fetchone()
    if not c_y20:
        cursor.execute("""
            INSERT INTO customers (code_1c, name, phone, address, inn, route_id, debt_balance, latitude, longitude, visit_order, contact_person)
            VALUES ('CUST-PM-009', 'Havas Diskaunter - Yunusobod 20', '+998 90 987-65-43', 'Yunusobod 20-mavze, 15-uy', '305221999', 1, 820000.0, 41.3789, 69.2945, 4, 'Karimov Botir')
        """)
        cust_y20_id = cursor.lastrowid
    else:
        cust_y20_id = c_y20[0]
        cursor.execute("UPDATE customers SET contact_person = 'Karimov Botir', phone = '+998 90 987-65-43', route_id = 1 WHERE id = ?", (cust_y20_id,))

    # Buyurtmalar biriktirish: ORD-PM-102 va ORD-PM-103
    cursor.execute("""
        UPDATE orders 
        SET route_id = 1, receiver_name = 'Rustamov Jasur', receiver_phone = '+998 71 205-00-55'
        WHERE order_number = 'ORD-PM-102'
    """)

    cursor.execute("SELECT id FROM orders WHERE order_number = 'ORD-PM-103'")
    if not cursor.fetchone():
        import datetime
        today = datetime.date.today().strftime("%Y-%m-%d")
        cursor.execute("""
            INSERT INTO orders (order_number, order_date, customer_id, warehouse_id, agent_name, status, payment_type, total_amount, paid_amount, is_exported_to_1c, notes, route_id, receiver_name, receiver_phone)
            VALUES ('ORD-PM-103', ?, ?, 1, 'Иргашев А.Х.', 'Tasdiqlandi', 'Nasiya', 820000.0, 0.0, 0, 'Havas Yunusobod 20 buyurtmasi', 1, 'Karimov Botir', '+998 90 987-65-43')
        """, (today, cust_y20_id))
        ord3_id = cursor.lastrowid
        cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 1, 10, 36000.0, 360000.0)", (ord3_id,))
        cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 6, 8, 48000.0, 384000.0)", (ord3_id,))
        cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 10, 2, 38000.0, 76000.0)", (ord3_id,))
    else:
        cursor.execute("""
            UPDATE orders 
            SET route_id = 1, receiver_name = 'Karimov Botir', receiver_phone = '+998 90 987-65-43'
            WHERE order_number = 'ORD-PM-103'
        """)

    conn.commit()
    conn.close()

def hash_password(password: str) -> str:
    import hashlib
    salt = "promeat_erp_secure_salt_2026"
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def verify_password(password: str, hashed: str) -> bool:
    import hmac
    return hmac.compare_digest(hash_password(password), hashed)

def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM users 
        WHERE (username = ? 
           OR (username = 'irgashev.a' AND ? = 'admin')
           OR (username = 'rahmonov.o' AND ? = 'kuzatuvchi'))
          AND is_active = 1
    """, (username, username, username))
    row = cursor.fetchone()
    conn.close()
    if row and verify_password(password, row["password_hash"]):
        return {
            "id": row["id"],
            "username": row["username"],
            "full_name": row["full_name"],
            "role": row["role"],
            "permission": row["permission"],
            "created_at": str(row["created_at"])
        }
    return None

def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, full_name, role, permission, is_active FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None

def get_all_users() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, full_name, role, permission, is_active, created_at FROM users ORDER BY id ASC")
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return rows

def create_user(username: str, password: str, full_name: str, role: str, permission: str = "read_write") -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (username, password_hash, full_name, role, permission)
        VALUES (?, ?, ?, ?, ?)
    """, (username, hash_password(password), full_name, role, permission))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id

def update_user(user_id: int, full_name: str, role: str, permission: str, is_active: int = 1, password: Optional[str] = None) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    if password and password.strip():
        cursor.execute("""
            UPDATE users
            SET full_name = ?, role = ?, permission = ?, is_active = ?, password_hash = ?
            WHERE id = ?
        """, (full_name, role, permission, is_active, hash_password(password.strip()), user_id))
    else:
        cursor.execute("""
            UPDATE users
            SET full_name = ?, role = ?, permission = ?, is_active = ?
            WHERE id = ?
        """, (full_name, role, permission, is_active, user_id))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

def change_user_password(user_id: int, new_password: str) -> bool:
    if not new_password or not new_password.strip():
        raise ValueError("Parol bo'sh bo'lishi mumkin emas!")
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE users
        SET password_hash = ?
        WHERE id = ?
    """, (hash_password(new_password.strip()), user_id))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

def delete_user(user_id: int) -> bool:
    if user_id == 1:
        raise ValueError("Asosiy Administrator (id: 1) hisobini o'chirib bo'lmaydi!")
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

# ----------------- Yo'nalishlar (Routes) va Do'konlar (Customers) -----------------
def get_all_routes() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM routes ORDER BY id ASC")
    routes = [dict(r) for r in cursor.fetchall()]

    for r in routes:
        cursor.execute("""
            SELECT id, code_1c, name, phone, address, inn, debt_balance, latitude, longitude, visit_order, contact_person
            FROM customers
            WHERE route_id = ?
            ORDER BY visit_order ASC, id ASC
        """, (r["id"],))
        r["customers"] = [dict(c) for c in cursor.fetchall()]
        r["customer_count"] = len(r["customers"])
        r["total_debt"] = sum(c["debt_balance"] for c in r["customers"])

        # Biriktirilgan buyurtmalar (Hujjatlar)
        cursor.execute("""
            SELECT o.id, o.order_number, o.order_date, o.customer_id, o.status, o.total_amount,
                   o.receiver_name, o.receiver_phone, o.payment_type, o.notes,
                   c.name as customer_name, c.address as customer_address, c.phone as customer_phone,
                   COALESCE(NULLIF(o.receiver_name, ''), c.contact_person, 'Do''kon vakili') as final_receiver_name,
                   COALESCE(NULLIF(o.receiver_phone, ''), c.phone, '') as final_receiver_phone,
                   c.latitude, c.longitude
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            WHERE o.route_id = ?
            ORDER BY o.id ASC
        """, (r["id"],))
        r["orders"] = [dict(o) for o in cursor.fetchall()]
        r["order_count"] = len(r["orders"])
        r["total_orders_amount"] = sum(o["total_amount"] or 0 for o in r["orders"])

    conn.close()
    return routes

def get_route_with_orders(route_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM routes WHERE id = ?", (route_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    r = dict(row)

    # Do'konlar
    cursor.execute("""
        SELECT id, code_1c, name, phone, address, inn, debt_balance, latitude, longitude, visit_order, contact_person
        FROM customers
        WHERE route_id = ?
        ORDER BY visit_order ASC, id ASC
    """, (route_id,))
    r["customers"] = [dict(c) for c in cursor.fetchall()]
    r["customer_count"] = len(r["customers"])
    r["total_debt"] = sum(c["debt_balance"] for c in r["customers"])

    # Biriktirilgan buyurtmalar
    cursor.execute("""
        SELECT o.id, o.order_number, o.order_date, o.customer_id, o.status, o.total_amount,
               o.receiver_name, o.receiver_phone, o.payment_type, o.notes,
               c.name as customer_name, c.address as customer_address, c.phone as customer_phone,
               COALESCE(NULLIF(o.receiver_name, ''), c.contact_person, 'Do''kon vakili') as final_receiver_name,
               COALESCE(NULLIF(o.receiver_phone, ''), c.phone, '') as final_receiver_phone,
               c.latitude, c.longitude
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        WHERE o.route_id = ?
        ORDER BY o.id ASC
    """, (route_id,))
    r["orders"] = [dict(o) for o in cursor.fetchall()]
    r["order_count"] = len(r["orders"])
    r["total_orders_amount"] = sum(o["total_amount"] or 0 for o in r["orders"])

    conn.close()
    return r

def _sync_route_orders_and_customers(cursor, route_id: int, order_ids: Optional[List[int]], order_items: Optional[List[dict]]):
    assigned_order_ids = set()
    if order_items:
        for item in order_items:
            oid = item.get("order_id") or item.get("id")
            ord_num = (item.get("order_number") or "").strip()
            cust_id = item.get("customer_id")
            rec_name = (item.get("receiver_name") or "").strip()
            rec_phone = (item.get("receiver_phone") or "").strip()
            amount = float(item.get("total_amount") or item.get("amount") or 0)

            if oid:
                try:
                    oid = int(oid)
                    cursor.execute("""
                        UPDATE orders
                        SET route_id = ?,
                            receiver_name = CASE WHEN ? != '' THEN ? ELSE receiver_name END,
                            receiver_phone = CASE WHEN ? != '' THEN ? ELSE receiver_phone END,
                            customer_id = COALESCE(?, customer_id)
                        WHERE id = ?
                    """, (route_id, rec_name, rec_name, rec_phone, rec_phone, cust_id, oid))
                    assigned_order_ids.add(oid)
                except Exception:
                    pass
            elif ord_num and cust_id:
                cursor.execute("SELECT id FROM orders WHERE order_number = ?", (ord_num,))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute("""
                        UPDATE orders
                        SET route_id = ?, customer_id = ?, receiver_name = ?, receiver_phone = ?
                        WHERE id = ?
                    """, (route_id, cust_id, rec_name, rec_phone, existing[0]))
                    assigned_order_ids.add(existing[0])
                else:
                    cursor.execute("""
                        INSERT INTO orders (order_number, order_date, customer_id, route_id, receiver_name, receiver_phone, total_amount, status)
                        VALUES (?, date('now'), ?, ?, ?, ?, ?, 'Yangi')
                    """, (ord_num, cust_id, route_id, rec_name, rec_phone, amount))
                    assigned_order_ids.add(cursor.lastrowid)

            if cust_id:
                cursor.execute("""
                    UPDATE customers
                    SET route_id = ?,
                        contact_person = CASE WHEN ? != '' THEN ? ELSE contact_person END,
                        phone = CASE WHEN ? != '' THEN ? ELSE phone END
                    WHERE id = ?
                """, (route_id, rec_name, rec_name, rec_phone, rec_phone, cust_id))

    if order_ids:
        remaining_ids = [int(i) for i in order_ids if int(i) not in assigned_order_ids]
        if remaining_ids:
            placeholders = ",".join(["?"] * len(remaining_ids))
            cursor.execute(f"UPDATE orders SET route_id = ? WHERE id IN ({placeholders})", (route_id, *remaining_ids))
            cursor.execute(f"""
                UPDATE customers SET route_id = ?
                WHERE id IN (SELECT customer_id FROM orders WHERE id IN ({placeholders}))
            """, (route_id, *remaining_ids))

def add_route(name: str, agent_name: str, visit_day: str, color: str = "#2563eb", description: str = "",
              driver_id: Optional[int] = None, driver_name: str = "", driver_phone: str = "",
              order_ids: Optional[List[int]] = None,
              order_items: Optional[List[dict]] = None) -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO routes (name, agent_name, visit_day, color, description, driver_id, driver_name, driver_phone)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, agent_name, visit_day, color, description, driver_id, driver_name, driver_phone))
    new_id = cursor.lastrowid

    _sync_route_orders_and_customers(cursor, new_id, order_ids, order_items)

    conn.commit()
    conn.close()
    return new_id

def update_route(route_id: int, name: str, agent_name: str, visit_day: str, color: str = "#2563eb", description: str = "",
                 driver_id: Optional[int] = None, driver_name: str = "", driver_phone: str = "",
                 order_ids: Optional[List[int]] = None,
                 order_items: Optional[List[dict]] = None) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE routes
        SET name = ?, agent_name = ?, visit_day = ?, color = ?, description = ?,
            driver_id = ?, driver_name = ?, driver_phone = ?
        WHERE id = ?
    """, (name, agent_name, visit_day, color, description, driver_id, driver_name, driver_phone, route_id))
    rows = cursor.rowcount

    if order_ids is not None or order_items is not None:
        cursor.execute("UPDATE orders SET route_id = NULL WHERE route_id = ?", (route_id,))
        _sync_route_orders_and_customers(cursor, route_id, order_ids, order_items)

    conn.commit()
    conn.close()
    return rows > 0

def delete_route(route_id: int) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET route_id = NULL WHERE route_id = ?", (route_id,))
    cursor.execute("UPDATE customers SET route_id = NULL WHERE route_id = ?", (route_id,))
    cursor.execute("DELETE FROM routes WHERE id = ?", (route_id,))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

def update_route_status(route_id: int, status: str, comment: Optional[str] = None) -> bool:
    import datetime
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if comment is not None:
        cursor.execute("UPDATE routes SET status = ?, comment = ?, updated_at = ? WHERE id = ?", (status, comment, now_str, route_id))
    else:
        cursor.execute("UPDATE routes SET status = ?, updated_at = ? WHERE id = ?", (status, now_str, route_id))
    
    # Marshrutga biriktirilgan buyurtmalar holatini ham moslashtiramiz
    if status in ("Yakunlandi", "Yetkazildi"):
        cursor.execute("UPDATE orders SET status = 'Yetkazildi' WHERE route_id = ?", (route_id,))
    elif status in ("To'liq qaytarildi", "Bekor qilindi"):
        cursor.execute("UPDATE orders SET status = 'Bekor qilindi' WHERE route_id = ?", (route_id,))
    elif status in ("Qisman qaytarildi",):
        if comment:
            cursor.execute("UPDATE orders SET status = 'Qisman qaytarildi', notes = ? WHERE route_id = ?", (f"Qisman qaytarildi: {comment}", route_id))
        else:
            cursor.execute("UPDATE orders SET status = 'Qisman qaytarildi' WHERE route_id = ?", (route_id,))

    conn.commit()
    conn.close()
    return True

def update_route_comment(route_id: int, comment: str) -> bool:
    import datetime
    conn = get_db_connection()
    cursor = conn.cursor()
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("UPDATE routes SET comment = ?, updated_at = ? WHERE id = ?", (comment, now_str, route_id))
    cursor.execute("UPDATE orders SET notes = ? WHERE route_id = ? AND status = 'Qisman qaytarildi'", (f"Qisman qaytarildi: {comment}", route_id))
    conn.commit()
    conn.close()
    return True

def add_customer(name: str, phone: str = "", address: str = "", route_id: Optional[int] = None,
                 latitude: float = 41.311081, longitude: float = 69.240562,
                 debt_balance: float = 0.0, inn: str = "", visit_order: int = 1) -> int:
    import time
    conn = get_db_connection()
    cursor = conn.cursor()
    code_1c = f"CUST-PM-{int(time.time() * 1000) % 1000000:06d}"
    cursor.execute("""
        INSERT INTO customers (code_1c, name, phone, address, route_id, latitude, longitude, debt_balance, inn, visit_order)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (code_1c, name, phone, address, route_id, latitude, longitude, debt_balance, inn, visit_order))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id

def update_customer(customer_id: int, name: Optional[str] = None, phone: Optional[str] = None,
                    address: Optional[str] = None, route_id: Optional[int] = None,
                    latitude: Optional[float] = None, longitude: Optional[float] = None,
                    debt_balance: Optional[float] = None, inn: Optional[str] = None,
                    visit_order: Optional[int] = None) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append(name)
    if phone is not None:
        updates.append("phone = ?")
        params.append(phone)
    if address is not None:
        updates.append("address = ?")
        params.append(address)
    if route_id is not None:
        updates.append("route_id = ?")
        params.append(route_id)
    if latitude is not None:
        updates.append("latitude = ?")
        params.append(latitude)
    if longitude is not None:
        updates.append("longitude = ?")
        params.append(longitude)
    if debt_balance is not None:
        updates.append("debt_balance = ?")
        params.append(debt_balance)
    if inn is not None:
        updates.append("inn = ?")
        params.append(inn)
    if visit_order is not None:
        updates.append("visit_order = ?")
        params.append(visit_order)

    if not updates:
        conn.close()
        return False

    params.append(customer_id)
    cursor.execute(f"UPDATE customers SET {', '.join(updates)} WHERE id = ?", tuple(params))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

def update_customer_location(customer_id: int, latitude: float, longitude: float, address: Optional[str] = None,
                             route_id: Optional[int] = None, visit_order: Optional[int] = None) -> bool:
    return update_customer(customer_id, address=address, route_id=route_id, latitude=latitude,
                           longitude=longitude, visit_order=visit_order)

def delete_customer(customer_id: int) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

# ----------------- Tizim va 1C Sozlamalari (Settings) -----------------
def get_setting(key: str, default: str = "") -> str:
    conn = get_db_connection()
    cursor = conn.cursor()
    row = cursor.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row[0] if row else default

def set_setting(key: str, value: str) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?", (key, value, value))
    conn.commit()
    conn.close()
    return True

# ----------------- Sessiya tokenlari (HMAC imzo bilan) -----------------
def _get_or_create_setting_secret(key: str, factory) -> str:
    conn = get_db_connection()
    cursor = conn.cursor()
    row = cursor.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row and row[0]:
        conn.close()
        return row[0]
    value = factory()
    cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?", (key, value, value))
    conn.commit()
    conn.close()
    return value

def get_auth_secret() -> str:
    return _get_or_create_setting_secret("auth_secret", lambda: secrets.token_hex(32))

def get_c1_webhook_token() -> str:
    return _get_or_create_setting_secret("c1_webhook_token", lambda: secrets.token_urlsafe(32))

def _sign_token_payload(payload: str) -> str:
    return hmac.new(get_auth_secret().encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()

def make_auth_token(user: Dict[str, Any]) -> str:
    """Foydalanuvchi uchun soxtalashtirib bo'lmaydigan (imzolangan) sessiya tokeni: id:username:permission:imzo"""
    payload = f"{user['id']}:{user['username']}:{user['permission']}"
    return f"{payload}:{_sign_token_payload(payload)}"

def verify_auth_token(token: str) -> Optional[int]:
    """Token imzosi to'g'ri bo'lsa foydalanuvchi ID sini qaytaradi, aks holda None."""
    if not token or token.count(":") < 3:
        return None
    payload, _, signature = token.rpartition(":")
    if not hmac.compare_digest(_sign_token_payload(payload), signature):
        return None
    try:
        return int(payload.split(":")[0])
    except ValueError:
        return None

def get_c1_settings() -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    rows = cursor.execute("SELECT key, value FROM settings WHERE key LIKE 'c1_%'").fetchall()
    conn.close()
    res = {r[0]: r[1] for r in rows}
    defaults = {
        "c1_server_url": "http://localhost:8080/api/mock-1c",
        "c1_username": "promeat_sync",
        "c1_password": "sync_pass_123",
        "c1_auth_type": "basic",
        "c1_enabled": "0",
        "c1_auto_sync_interval": "60",
        "c1_endpoint_stock": "/stock",
        "c1_endpoint_debts": "/debts",
        "c1_endpoint_orders": "/orders",
        "c1_endpoint_ping": "/ping"
    }
    for k, v in defaults.items():
        if k not in res:
            res[k] = v
    return res

def save_c1_settings(settings_dict: dict) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    for k, v in settings_dict.items():
        if k.startswith("c1_"):
            cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?", (k, str(v), str(v)))
    conn.commit()
    conn.close()
    return True

# ----------------- Telegram Bot Sozlamalari -----------------
def get_telegram_settings() -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    rows = cursor.execute("SELECT key, value FROM settings WHERE key LIKE 'telegram_%'").fetchall()
    conn.close()
    res = {r[0]: r[1] for r in rows}
    defaults = {
        "telegram_bot_token": "8991205092:AAGGrNpPYD-Kpf54xlxXGdavcwcxO0Y56OU",
        "telegram_chat_id": "1708845468",
        "telegram_enabled": "1"
    }
    for k, v in defaults.items():
        if k not in res or not res[k]:
            res[k] = v
    return res

def save_telegram_settings(settings_dict: dict) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    for k, v in settings_dict.items():
        if k.startswith("telegram_"):
            cursor.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?", (k, str(v), str(v)))
    conn.commit()
    conn.close()
    return True

# ----------------- Mahsulotlarni Tahrirlash va Qoldiq Boshqaruvi -----------------
def get_product_by_id(product_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.*, COALESCE(SUM(s.quantity), 0) as total_stock
        FROM products p
        LEFT JOIN stock s ON p.id = s.product_id
        WHERE p.id = ?
        GROUP BY p.id
    """, (product_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    res = dict(row)

    # Omborlar bo'yicha qoldiq
    cursor.execute("""
        SELECT w.id as warehouse_id, w.name as warehouse_name, COALESCE(s.quantity, 0) as quantity
        FROM warehouses w
        LEFT JOIN stock s ON s.warehouse_id = w.id AND s.product_id = ?
        ORDER BY w.id ASC
    """, (product_id,))
    res["warehouse_stocks"] = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return res

def update_product_full(product_id: int, data: Dict[str, Any]) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()

    # Avval mavjud tovar borligini tekshiramiz
    existing = cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not existing:
        conn.close()
        return False

    name = data.get("name", existing["name"])
    category = data.get("category", existing["category"])
    unit = data.get("unit", existing["unit"])
    currency = data.get("currency", existing["currency"] if "currency" in existing.keys() else "UZS")
    cost_price = float(data.get("cost_price", existing["cost_price"]))
    price = float(data.get("price", existing["price"]))
    wholesale_price = float(data.get("wholesale_price", existing["wholesale_price"]))
    min_stock = int(data.get("min_stock", existing["min_stock"]))
    barcode = data.get("barcode", existing["barcode"])
    code_1c = data.get("code_1c", existing["code_1c"])

    cursor.execute("""
        UPDATE products
        SET name = ?, category = ?, unit = ?, currency = ?, cost_price = ?,
            price = ?, wholesale_price = ?, min_stock = ?, barcode = ?, code_1c = ?
        WHERE id = ?
    """, (name, category, unit, currency, cost_price, price, wholesale_price, min_stock, barcode, code_1c, product_id))

    # Ombor qoldig'i berilgan bo'lsa (masalan, Asosiy ombor #1 yoki ko'rsatilgan warehouse_id)
    if "quantity" in data or "stock_quantity" in data or "initial_stock" in data:
        raw_qty = data.get("quantity")
        if raw_qty is None:
            raw_qty = data.get("stock_quantity")
        if raw_qty is None:
            raw_qty = data.get("initial_stock", 0)
        new_qty = float(raw_qty)
        warehouse_id = int(data.get("warehouse_id", 1))

        # Hozirgi qoldiqni olamiz
        stk_row = cursor.execute("SELECT id, quantity FROM stock WHERE product_id = ? AND warehouse_id = ?", (product_id, warehouse_id)).fetchone()
        old_qty = stk_row["quantity"] if stk_row else 0.0

        if stk_row:
            cursor.execute("UPDATE stock SET quantity = ? WHERE id = ?", (new_qty, stk_row["id"]))
        else:
            cursor.execute("INSERT INTO stock (product_id, warehouse_id, quantity) VALUES (?, ?, ?)", (product_id, warehouse_id, new_qty))

        diff = new_qty - old_qty
        if abs(diff) > 0.0001:
            cursor.execute("""
                INSERT INTO stock_movements (doc_type, doc_id, product_id, warehouse_id, qty_change, balance_after, notes)
                VALUES ('Korrektirovka / Tahrir', ?, ?, ?, ?, ?, 'Mahsulot kartochkasi orqali tahrirlandi')
            """, (product_id, product_id, warehouse_id, diff, new_qty))

    conn.commit()
    conn.close()
    return True

def delete_product(product_id: int) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM stock WHERE product_id = ?", (product_id,))
    cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
    rows = cursor.rowcount
    conn.commit()
    conn.close()
    return rows > 0

if __name__ == "__main__":
    init_db()
    print("Database schema initialized successfully at:", DB_PATH)

