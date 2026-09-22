import sqlite3
import datetime
from database import get_db_connection, init_db

def seed(force=False):
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    if force:
        # Barcha jadvallarni tozalash
        cursor.execute("DELETE FROM order_items")
        cursor.execute("DELETE FROM orders")
        cursor.execute("DELETE FROM supplier_invoice_items")
        cursor.execute("DELETE FROM supplier_invoices")
        cursor.execute("DELETE FROM supplier_payments")
        cursor.execute("DELETE FROM stock_movements")
        cursor.execute("DELETE FROM stock")
        cursor.execute("DELETE FROM customers")
        cursor.execute("DELETE FROM routes")
        cursor.execute("DELETE FROM products")
        cursor.execute("DELETE FROM suppliers")
        cursor.execute("DELETE FROM warehouses")
        cursor.execute("DELETE FROM c1_logs")
        try:
            cursor.execute("DELETE FROM sqlite_sequence")
        except Exception:
            pass
        conn.commit()
    else:
        cursor.execute("SELECT COUNT(*) FROM products")
        if cursor.fetchone()[0] > 0:
            print("Baza allaqachon to'ldirilgan.")
            conn.close()
            return

    print("PROMEAT kolbasa zavodi assortimenti va ma'lumotlari kiritilmoqda...")

    # 1. Omborlar (Promeat go'sht va kolbasa zavodi)
    warehouses = [
        ("WH-001", "Asosiy Ombor (Promeat Hasanboy Zavodi)", "Toshkent vil., Toshkent tumani, Hasanboy qo'rg'oni", 1),
        ("WH-002", "1-Avto Ombor (Isuzu Refrijerator №01 - Irgashev)", "Sovutgichli avtomashina", 0),
        ("WH-003", "2-Avto Ombor (Labo Refrijerator №02 - Alimov)", "Sovutgichli shahar yetkazib berish mashinasi", 0)
    ]
    cursor.executemany("INSERT INTO warehouses (code_1c, name, address, is_default) VALUES (?, ?, ?, ?)", warehouses)

    # 2. Ta'minlovchilar (Go'sht va xom-ashyo yetkazib beruvchilar)
    suppliers = [
        ("SUP-001", "Agro Go'sht Kompleks MCHJ (Mol go'shti)", "+998 71 200-11-22", "Karimov Alisher", "201122334", "Toshkent vil., Zangiota", 28500000.0),
        ("SUP-002", "BioMeat Fermer Xo'jaligi (Buzoq go'shti xom-ashyosi)", "+998 90 311-22-44", "Yusupov Jamshid", "204455667", "Sirdaryo vil., Boyovut", 16200000.0),
        ("SUP-003", "Promeat Priprava & Spetsii MCHJ (Nemis ziravorlari)", "+998 71 205-33-44", "Schmidt E.", "207788990", "Toshkent sh., Mirobod", 8900000.0),
        ("SUP-004", "Qobiq & Upakovka Servis (Kollagen va fibrus qobiqlar)", "+998 94 400-55-66", "Nazarov Bobur", "209911223", "Toshkent sh., Sergeli", 4500000.0)
    ]
    cursor.executemany("INSERT INTO suppliers (code_1c, name, phone, contact_person, inn, address, current_debt) VALUES (?, ?, ?, ?, ?, ?, ?)", suppliers)

    # 3. Promeat Kolbasa va Go'sht Mahsulotlari Assortimenti
    products = [
        # --- Qaynatilgan kolbasalar (Вареные колбасы) ---
        ("PRD-PM-001", "4780055010012", "Promeat Doktorskaya Halol 500g", "Qaynatilgan kolbasa", "dona", 28000.0, 36000.0, 33500.0, 30),
        ("PRD-PM-002", "4780055010029", "Promeat Doktorskaya Halol 1kg", "Qaynatilgan kolbasa", "kg", 54000.0, 68000.0, 64000.0, 20),
        ("PRD-PM-003", "4780055010036", "Promeat Molochnaya Premium 500g", "Qaynatilgan kolbasa", "dona", 27000.0, 35000.0, 32500.0, 25),
        ("PRD-PM-004", "4780055010043", "Promeat Teletina (Buzoq go'shtli) 600g", "Qaynatilgan kolbasa", "dona", 34000.0, 44000.0, 41000.0, 20),
        ("PRD-PM-005", "4780055010050", "Promeat Lyubitelskaya Mol Go'shti 500g", "Qaynatilgan kolbasa", "dona", 29000.0, 37000.0, 34500.0, 25),

        # --- Yarim dudlangan kolbasalar (Полукопченые колбасы) ---
        ("PRD-PM-006", "4780055010067", "Promeat Servelat Klassik 400g", "Yarim dudlangan", "dona", 38000.0, 48000.0, 45000.0, 30),
        ("PRD-PM-007", "4780055010074", "Promeat Servelat Elit RM 450g", "Yarim dudlangan", "dona", 46000.0, 59000.0, 55000.0, 20),
        ("PRD-PM-008", "4780055010081", "Promeat Zernistaya Osobaya 350g", "Yarim dudlangan", "dona", 42000.0, 54000.0, 50000.0, 25),
        ("PRD-PM-009", "4780055010098", "Promeat Salyami Premium Halol 350g", "Yarim dudlangan", "dona", 45000.0, 58000.0, 54000.0, 20),
        ("PRD-PM-010", "4780055010104", "Promeat Krakovskaya Triditsionnaya 400g", "Yarim dudlangan", "dona", 36000.0, 46000.0, 43000.0, 20),
        ("PRD-PM-011", "4780055010111", "Promeat Moskovskaya Dudlangan 400g", "Yarim dudlangan", "dona", 44000.0, 56000.0, 52000.0, 15),

        # --- Sosiska va sardelkalar (Сосиски и сардельки) ---
        ("PRD-PM-012", "4780055010128", "Promeat Sosiski Telyachie (Buzoq) 450g", "Sosiska va sardelka", "dona", 29000.0, 38000.0, 35000.0, 40),
        ("PRD-PM-013", "4780055010135", "Promeat Sosiski Molochnie Halol 450g", "Sosiska va sardelka", "dona", 27000.0, 35000.0, 32500.0, 40),
        ("PRD-PM-014", "4780055010142", "Promeat Sosiski Sirnie (Pishloqli) 400g", "Sosiska va sardelka", "dona", 31000.0, 40000.0, 37000.0, 30),
        ("PRD-PM-015", "4780055010159", "Promeat Sardelki Govyajie 600g", "Sosiska va sardelka", "dona", 35000.0, 45000.0, 42000.0, 25),
        ("PRD-PM-016", "4780055010166", "Promeat Mini Peperoni Snek 150g", "Go'shtli sneklar", "dona", 18000.0, 24000.0, 22000.0, 50),
        ("PRD-PM-017", "4780055010173", "Promeat Oxotnichi Kolbaski 300g", "Dudlangan snek", "dona", 32000.0, 42000.0, 39000.0, 30),

        # --- Delikates va Milliy go'sht mahsulotlari ---
        ("PRD-PM-018", "4780055010180", "Promeat Otborny Kazi (Qazi) 1 dona", "Milliy delikates", "dona", 85000.0, 110000.0, 102000.0, 15),
        ("PRD-PM-019", "4780055010197", "Promeat Basturma Govyajya (Vyalennaya) 1kg", "Delikates", "kg", 145000.0, 185000.0, 175000.0, 10),
        ("PRD-PM-020", "4780055010203", "Promeat Dudlangan Mol Go'shti (Kopchenaya) 1kg", "Delikates", "kg", 130000.0, 168000.0, 158000.0, 10)
    ]
    cursor.executemany("""
        INSERT INTO products (code_1c, barcode, name, category, unit, cost_price, price, wholesale_price, min_stock) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, products)

    # 4. Ombor qoldiqlari (Stock - Promeat tayyor mahsulotlar ombori)
    initial_stocks_wh1 = [
        (1, 1, 420), (2, 1, 280), (3, 1, 350), (4, 1, 190), (5, 1, 260),
        (6, 1, 310), (7, 1, 240), (8, 1, 180), (9, 1, 210), (10, 1, 170),
        (11, 1, 150), (12, 1, 480), (13, 1, 520), (14, 1, 310), (15, 1, 290),
        (16, 1, 600), (17, 1, 270), (18, 1, 85), (19, 1, 45), (20, 1, 60)
    ]
    cursor.executemany("INSERT INTO stock (product_id, warehouse_id, quantity) VALUES (?, ?, ?)", initial_stocks_wh1)

    # 1-Avto refrijerator ombori (Agent Irgashev)
    initial_stocks_wh2 = [
        (1, 2, 40), (3, 2, 35), (6, 2, 30), (7, 2, 25), (12, 2, 50), (13, 2, 45), (16, 2, 60), (18, 2, 10)
    ]
    cursor.executemany("INSERT INTO stock (product_id, warehouse_id, quantity) VALUES (?, ?, ?)", initial_stocks_wh2)

    # 5. Savdo marshrutlari (Promeat distributsiya yo'nalishlari)
    routes = [
        ("1-Marshrut: Yunusobod - Mirzo Ulug'bek", "Иргашев А.Х.", "Dushanba, Payshanba"),
        ("2-Marshrut: Chilonzor - Uchtepa", "Алимов Н.С.", "Seshanba, Juma"),
        ("3-Marshrut: Yakkasaroy - Mirobod - Sergeli", "Иргашев А.Х.", "Chorshanba, Shanba")
    ]
    cursor.executemany("INSERT INTO routes (name, agent_name, visit_day) VALUES (?, ?, ?)", routes)

    # 6. Mijozlar (Supermarketlar va Do'konlar)
    customers = [
        ("CUST-PM-001", "Korzinka.uz - Sergeli Filiali", "+998 71 140-14-14", "Sergeli 7-mavze, 22-uy", "302114455", 1, 3400000.0),
        ("CUST-PM-002", "Havas Diskaunter - Yunusobod 12", "+998 71 205-00-55", "Yunusobod 12, Ahmad Donish", "305221144", 1, 1850000.0),
        ("CUST-PM-003", "Makro Supermarket - Novza", "+998 71 205-12-34", "Muqimiy ko'chasi, Novza", "304556677", 2, 0.0),
        ("CUST-PM-004", "Promeat Firmenniy Do'koni №1 (Hasanboy)", "+998 71 209-55-22", "Hasanboy markaziy chorraha", "309887766", 1, 0.0),
        ("CUST-PM-005", "Baraka Go'sht va Kolbasa Do'koni", "+998 90 999-88-77", "Chilonzor 23-mavze", "301234567", 2, 920000.0)
    ]
    cursor.executemany("INSERT INTO customers (code_1c, name, phone, address, inn, route_id, debt_balance) VALUES (?, ?, ?, ?, ?, ?, ?)", customers)

    # 7. Ta'minlovchidan kirim nakladnoy (Mol go'shti xom-ashyosi qabul qilish)
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    today = datetime.date.today().strftime("%Y-%m-%d")

    cursor.execute("""
        INSERT INTO supplier_invoices (invoice_number, doc_date, supplier_id, warehouse_id, total_amount, notes, is_exported_to_1c)
        VALUES ('PRIH-PM-2026-001', ?, 1, 1, 28500000.0, 'Agro Go''sht Kompleksidan oliy navli mol go''shti partiyasi', 1)
    """, (yesterday,))
    inv_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO supplier_invoice_items (invoice_id, product_id, quantity, cost_price, total)
        VALUES (?, 1, 500, 28000.0, 14000000.0)
    """, (inv_id,))
    cursor.execute("""
        INSERT INTO supplier_invoice_items (invoice_id, product_id, quantity, cost_price, total)
        VALUES (?, 6, 381, 38000.0, 14500000.0)
    """, (inv_id,))

    # Harakat yozish
    cursor.execute("""
        INSERT INTO stock_movements (doc_type, doc_id, product_id, warehouse_id, qty_change, balance_after, notes)
        VALUES ('Kirim (Ta''minlovchi)', ?, 1, 1, 500, 920, 'Kirim nakladnoy PRIH-PM-2026-001')
    """, (inv_id,))

    # 8. Ta'minlovchiga to'lov (Bank to'lov topshirig'i)
    cursor.execute("""
        INSERT INTO supplier_payments (payment_number, payment_date, supplier_id, amount, payment_method, notes, is_exported_to_1c)
        VALUES ('PAY-PM-2026-088', ?, 1, 15000000.0, 'Bank', 'H/R orqali go''sht xom-ashyosi uchun to''lov', 1)
    """, (today,))

    # 9. Savdo buyurtmalari (Promeat kolbasalari yetkazib berish)
    cursor.execute("""
        INSERT INTO orders (order_number, order_date, customer_id, warehouse_id, agent_name, status, payment_type, total_amount, paid_amount, is_exported_to_1c, notes)
        VALUES ('ORD-PM-101', ?, 1, 1, 'Иргашев А.Х.', 'Yetkazildi', 'Bank', 1840000.0, 1840000.0, 1, 'Korzinka Sergeli uchun tonggi yetkazib berish')
    """, (yesterday,))
    ord1_id = cursor.lastrowid

    cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 1, 20, 36000.0, 720000.0)", (ord1_id,))
    cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 6, 15, 48000.0, 720000.0)", (ord1_id,))
    cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 12, 10, 40000.0, 400000.0)", (ord1_id,))

    cursor.execute("""
        INSERT INTO orders (order_number, order_date, customer_id, warehouse_id, agent_name, status, payment_type, total_amount, paid_amount, is_exported_to_1c, notes)
        VALUES ('ORD-PM-102', ?, 2, 1, 'Иргашев А.Х.', 'Tasdiqlandi', 'Nasiya', 1250000.0, 0.0, 0, 'Havas diskaunter - 1C ga uzatish navbatida')
    """, (today,))
    ord2_id = cursor.lastrowid
    cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 3, 20, 35000.0, 700000.0)", (ord2_id,))
    cursor.execute("INSERT INTO order_items (order_id, product_id, quantity, price, total) VALUES (?, 16, 25, 22000.0, 550000.0)", (ord2_id,))

    # 10. 1C Sinxronizatsiya logi
    cursor.execute("""
        INSERT INTO c1_logs (operation, status, details, file_path)
        VALUES ('Avtomatik Sinxronizatsiya (1C:Предприятие)', 'Muvaffaqiyatli', 'PROMEAT kolbasa buyurtmalari va xom-ashyo qoldiqlari sinxronlandi', 'exports/orders_pm.xml')
    """)

    conn.commit()
    conn.close()
    print("PROMEAT zavodi ma'lumotlari muvaffaqiyatli yuklandi!")

if __name__ == "__main__":
    seed(force=True)
