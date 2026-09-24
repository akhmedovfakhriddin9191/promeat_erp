import os
import datetime
import xml.etree.ElementTree as ET
import csv
import io
import json
import urllib.request
import urllib.error
import base64
import time
from database import get_db_connection, get_c1_settings, save_c1_settings

EXPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")
IMPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "imports")

os.makedirs(EXPORTS_DIR, exist_ok=True)
os.makedirs(IMPORTS_DIR, exist_ok=True)

class C1ExchangeService:
    @staticmethod
    def export_orders_to_commerceml(order_ids=None) -> str:
        """
        1C:Korxona (1С:Управление торговлей, 1С:УТ, 1С:ERP, 1C:Бухгалтерия)
        uchun CommerceML 2.09 standartida buyurtmalarni XML qilib chiqaradi.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT o.*, c.name as customer_name, c.inn as customer_inn, c.phone as customer_phone,
                   c.address as customer_address,
                   COALESCE(NULLIF(o.receiver_name, ''), c.contact_person, 'Do''kon vakili') as receiver_name,
                   COALESCE(NULLIF(o.receiver_phone, ''), c.phone, '') as receiver_phone,
                   w.name as warehouse_name,
                   r.name as route_name, r.driver_name, r.driver_phone
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            JOIN warehouses w ON o.warehouse_id = w.id
            LEFT JOIN routes r ON o.route_id = r.id
        """
        params = []
        if order_ids:
            placeholders = ",".join(["?"] * len(order_ids))
            query += f" WHERE o.id IN ({placeholders})"
            params = order_ids

        orders = cursor.execute(query, params).fetchall()

        root = ET.Element("КоммерческаяИнформация", {
            "ВерсияСхемы": "2.09",
            "ДатаФормирования": datetime.datetime.now().isoformat()
        })

        for order in orders:
            doc = ET.SubElement(root, "Документ")
            ET.SubElement(doc, "Ид").text = f"ORD-{order['id']}"
            ET.SubElement(doc, "Номер").text = str(order["order_number"])
            ET.SubElement(doc, "Дата").text = str(order["order_date"])
            ET.SubElement(doc, "ХозОперация").text = "Заказ товара"
            ET.SubElement(doc, "Роль").text = "Продавец"
            ET.SubElement(doc, "Валюта").text = "UZS"
            ET.SubElement(doc, "Курс").text = "1"
            ET.SubElement(doc, "Сумма").text = f"{order['total_amount']:.2f}"
            ET.SubElement(doc, "Статус").text = str(order["status"])
            ET.SubElement(doc, "Менеджер").text = str(order["agent_name"])
            ET.SubElement(doc, "Склад").text = str(order["warehouse_name"])
            ET.SubElement(doc, "Комментарий").text = str(order["notes"] or "")

            # Marshrut va Yetkazib beruvchi ma'lumotlari (1C integratsiya)
            if order["route_name"]:
                ET.SubElement(doc, "Маршрут").text = str(order["route_name"])
            if order["driver_name"]:
                ET.SubElement(doc, "Водитель").text = str(order["driver_name"])
                if order["driver_phone"]:
                    ET.SubElement(doc, "ТелефонВодителя").text = str(order["driver_phone"])
            if order["receiver_name"]:
                ET.SubElement(doc, "Получатель").text = str(order["receiver_name"])
                if order["receiver_phone"]:
                    ET.SubElement(doc, "ТелефонПолучателя").text = str(order["receiver_phone"])

            # Kontragent (Xaridor)
            contractors = ET.SubElement(doc, "Контрагенты")
            contractor = ET.SubElement(contractors, "Контрагент")
            ET.SubElement(contractor, "Ид").text = f"CUST-{order['customer_id']}"
            ET.SubElement(contractor, "Наименование").text = str(order["customer_name"])
            ET.SubElement(contractor, "Роль").text = "Покупатель"
            if order["customer_phone"]:
                ET.SubElement(contractor, "Контакты").text = str(order["customer_phone"])

            # Buyurtma tovarlari
            items_query = """
                SELECT oi.*, p.name as product_name, p.barcode, p.unit, p.code_1c
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id = ?
            """
            items = cursor.execute(items_query, (order["id"],)).fetchall()

            products_el = ET.SubElement(doc, "Товары")
            for item in items:
                prod_el = ET.SubElement(products_el, "Товар")
                ET.SubElement(prod_el, "Ид").text = str(item["code_1c"] or f"PRD-{item['product_id']}")
                if item["barcode"]:
                    ET.SubElement(prod_el, "Штрихкод").text = str(item["barcode"])
                ET.SubElement(prod_el, "Наименование").text = str(item["product_name"])
                ET.SubElement(prod_el, "БазоваяЕдиница").text = str(item["unit"] or "dona")
                ET.SubElement(prod_el, "ЦенаЗаЕдиницу").text = f"{item['price']:.2f}"
                ET.SubElement(prod_el, "Количество").text = f"{item['quantity']:.2f}"
                ET.SubElement(prod_el, "Сумма").text = f"{item['total']:.2f}"

        # XML string yasash
        xml_str = ET.tostring(root, encoding="utf-8", method="xml").decode("utf-8")
        filename = f"1c_orders_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
        filepath = os.path.join(EXPORTS_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str)

        # Log yozish
        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details, file_path)
            VALUES (?, ?, ?, ?)
        """, (
            "Eksport 1C (CommerceML XML - Buyurtmalar)",
            "Muvaffaqiyatli",
            f"{len(orders)} ta buyurtma XML ga eksport qilindi",
            filepath
        ))
        conn.commit()
        conn.close()

        return filepath

    @staticmethod
    def export_supplier_invoices_and_debts_to_commerceml() -> str:
        """
        Ta'minlovchilar kirim nakladnoylari va qarzdorliklarini 1C uchun XML qilib chiqarish.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        invoices = cursor.execute("""
            SELECT si.*, s.name as supplier_name, s.inn as supplier_inn, s.code_1c as supplier_code,
                   w.name as warehouse_name
            FROM supplier_invoices si
            JOIN suppliers s ON si.supplier_id = s.id
            JOIN warehouses w ON si.warehouse_id = w.id
        """).fetchall()

        root = ET.Element("КоммерческаяИнформация", {
            "ВерсияСхемы": "2.09",
            "ДатаФормирования": datetime.datetime.now().isoformat()
        })

        # Kirim hujjatlari
        for inv in invoices:
            doc = ET.SubElement(root, "Документ")
            ET.SubElement(doc, "Ид").text = f"INV-{inv['id']}"
            ET.SubElement(doc, "Номер").text = str(inv["invoice_number"])
            ET.SubElement(doc, "Дата").text = str(inv["doc_date"])
            ET.SubElement(doc, "ХозОперация").text = "Поступление товаров"
            ET.SubElement(doc, "Роль").text = "Покупатель" # biz xaridormiz
            ET.SubElement(doc, "Валюта").text = "UZS"
            ET.SubElement(doc, "Сумма").text = f"{inv['total_amount']:.2f}"
            ET.SubElement(doc, "Склад").text = str(inv["warehouse_name"])
            ET.SubElement(doc, "Комментарий").text = str(inv["notes"] or "")

            contractors = ET.SubElement(doc, "Контрагенты")
            contractor = ET.SubElement(contractors, "Контрагент")
            ET.SubElement(contractor, "Ид").text = str(inv["supplier_code"] or f"SUP-{inv['supplier_id']}")
            ET.SubElement(contractor, "Наименование").text = str(inv["supplier_name"])
            ET.SubElement(contractor, "ИНН").text = str(inv["supplier_inn"] or "")
            ET.SubElement(contractor, "Роль").text = "Поставщик"

            # Tovar pozitsiyalari
            items = cursor.execute("""
                SELECT sii.*, p.name as product_name, p.barcode, p.unit, p.code_1c
                FROM supplier_invoice_items sii
                JOIN products p ON sii.product_id = p.id
                WHERE sii.invoice_id = ?
            """, (inv["id"],)).fetchall()

            prods = ET.SubElement(doc, "Товары")
            for item in items:
                p = ET.SubElement(prods, "Товар")
                ET.SubElement(p, "Ид").text = str(item["code_1c"] or f"PRD-{item['product_id']}")
                ET.SubElement(p, "Наименование").text = str(item["product_name"])
                ET.SubElement(p, "Количество").text = f"{item['quantity']:.2f}"
                ET.SubElement(p, "ЦенаЗаЕдиницу").text = f"{item['cost_price']:.2f}"
                ET.SubElement(p, "Сумма").text = f"{item['total']:.2f}"

        # Ta'minlovchilar joriy qarzlari ro'yxati (Взаиморасчеты)
        debts_el = ET.SubElement(root, "ВзаиморасчетыСПоставщиками")
        suppliers = cursor.execute("SELECT * FROM suppliers").fetchall()
        for sup in suppliers:
            s_el = ET.SubElement(debts_el, "Поставщик")
            ET.SubElement(s_el, "Ид").text = str(sup["code_1c"] or f"SUP-{sup['id']}")
            ET.SubElement(s_el, "Наименование").text = str(sup["name"])
            ET.SubElement(s_el, "ИНН").text = str(sup["inn"] or "")
            ET.SubElement(s_el, "ТекущаяЗадолженность").text = f"{sup['current_debt']:.2f}"

        xml_str = ET.tostring(root, encoding="utf-8", method="xml").decode("utf-8")
        filename = f"1c_suppliers_debts_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
        filepath = os.path.join(EXPORTS_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str)

        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details, file_path)
            VALUES (?, ?, ?, ?)
        """, (
            "Eksport 1C (Kirim & Ta'minlovchilar qarzi)",
            "Muvaffaqiyatli",
            f"{len(invoices)} ta kirim nakladnoy va {len(suppliers)} ta ta'minlovchi XML ga chiqarildi",
            filepath
        ))
        conn.commit()
        conn.close()

        return filepath

    @staticmethod
    def import_from_commerceml_xml(xml_content: str) -> dict:
        """
        1C dan kelgan XML (CommerceML) faylni tahlil qilib bazadagi qoldiqlar,
        narxlar yoki ta'minlovchilar qarzini yangilash.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        stats = {
            "products_updated": 0,
            "stock_updated": 0,
            "debts_updated": 0
        }

        try:
            root = ET.fromstring(xml_content)

            # 1. Tovarlar va qoldiqlar
            for tovar in root.iter("Товар"):
                c1_id = tovar.findtext("Ид")
                name = tovar.findtext("Наименование")
                barcode = tovar.findtext("Штрихкод")
                price_el = tovar.find(".//ЦенаЗаЕдиницу")
                price = float(price_el.text) if price_el is not None and price_el.text else None
                qty_el = tovar.find(".//Количество")
                qty = float(qty_el.text) if qty_el is not None and qty_el.text else None

                # Bazada tovar bormi tekshiramiz
                prod = None
                if c1_id:
                    prod = cursor.execute("SELECT * FROM products WHERE code_1c = ?", (c1_id,)).fetchone()
                if not prod and barcode:
                    prod = cursor.execute("SELECT * FROM products WHERE barcode = ?", (barcode,)).fetchone()
                if not prod and name:
                    prod = cursor.execute("SELECT * FROM products WHERE name = ?", (name,)).fetchone()

                if prod:
                    prod_id = prod["id"]
                    if price is not None:
                        cursor.execute("UPDATE products SET price = ? WHERE id = ?", (price, prod_id))
                        stats["products_updated"] += 1
                else:
                    if name:
                        cursor.execute("""
                            INSERT INTO products (code_1c, barcode, name, price, cost_price)
                            VALUES (?, ?, ?, ?, ?)
                        """, (c1_id, barcode, name, price or 0.0, (price or 0.0) * 0.8))
                        prod_id = cursor.lastrowid
                        stats["products_updated"] += 1
                    else:
                        continue

                # Qoldiqni yangilash (Asosiy ombor id=1)
                if qty is not None and prod_id:
                    cursor.execute("""
                        INSERT INTO stock (product_id, warehouse_id, quantity)
                        VALUES (?, 1, ?)
                        ON CONFLICT(product_id, warehouse_id) DO UPDATE SET quantity = ?
                    """, (prod_id, qty, qty))
                    stats["stock_updated"] += 1

            # 2. Ta'minlovchilar qarzdorligi (Взаиморасчеты / Поставщики)
            for sup_el in root.iter("Поставщик"):
                sup_id = sup_el.findtext("Ид")
                sup_name = sup_el.findtext("Наименование")
                debt_str = sup_el.findtext("ТекущаяЗадолженность") or sup_el.findtext("Задолженность")

                if debt_str is not None:
                    debt = float(debt_str)
                    supplier = None
                    if sup_id:
                        supplier = cursor.execute("SELECT * FROM suppliers WHERE code_1c = ?", (sup_id,)).fetchone()
                    if not supplier and sup_name:
                        supplier = cursor.execute("SELECT * FROM suppliers WHERE name = ?", (sup_name,)).fetchone()

                    if supplier:
                        cursor.execute("UPDATE suppliers SET current_debt = ? WHERE id = ?", (debt, supplier["id"]))
                        stats["debts_updated"] += 1
                    elif sup_name:
                        cursor.execute("""
                            INSERT INTO suppliers (code_1c, name, current_debt)
                            VALUES (?, ?, ?)
                        """, (sup_id, sup_name, debt))
                        stats["debts_updated"] += 1

            cursor.execute("""
                INSERT INTO c1_logs (operation, status, details)
                VALUES (?, ?, ?)
            """, (
                "Import 1C (CommerceML XML)",
                "Muvaffaqiyatli",
                f"Yangilandi: {stats['products_updated']} tovar, {stats['stock_updated']} qoldiq, {stats['debts_updated']} ta'minlovchi qarzi"
            ))
            conn.commit()
        except Exception as e:
            cursor.execute("""
                INSERT INTO c1_logs (operation, status, details)
                VALUES (?, ?, ?)
            """, ("Import 1C (CommerceML XML)", "Xatolik", str(e)))
            conn.commit()
            conn.close()
            raise e

        conn.close()
        return stats

    @staticmethod
    def generate_excel_csv_catalog_and_stock() -> str:
        """
        1C va Excel uchun tovarlar va ombor qoldiqlari ro'yxati (CSV/Excel formatida).
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT p.code_1c, p.barcode, p.name, p.category, p.unit, p.cost_price, p.price,
                   w.name as warehouse_name, COALESCE(s.quantity, 0) as quantity,
                   (COALESCE(s.quantity, 0) * p.cost_price) as total_cost
            FROM products p
            CROSS JOIN warehouses w
            LEFT JOIN stock s ON s.product_id = p.id AND s.warehouse_id = w.id
            ORDER BY p.name, w.name
        """
        rows = cursor.execute(query).fetchall()
        conn.close()

        output = io.StringIO()
        writer = csv.writer(output, delimiter=';')
        writer.writerow([
            "1C Kodi", "Shtrix-kod", "Mahsulot Nomi", "Kategoriya", "Birlik",
            "Tannarx (so'm)", "Sotuv Narxi (so'm)", "Ombor Nomi", "Qoldiq Soni", "Umumiy Summasi"
        ])

        for r in rows:
            writer.writerow([
                r["code_1c"] or "",
                r["barcode"] or "",
                r["name"],
                r["category"],
                r["unit"],
                f"{r['cost_price']:.2f}",
                f"{r['price']:.2f}",
                r["warehouse_name"],
                f"{r['quantity']:.2f}",
                f"{r['total_cost']:.2f}"
            ])

        return output.getvalue()

    @staticmethod
    def generate_excel_csv_supplier_debts() -> str:
        """
        Ta'minlovchilar qarzdorligi ro'yxati (1C va Excel uchun).
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        suppliers = cursor.execute("""
            SELECT s.*,
                   (SELECT COUNT(*) FROM supplier_invoices si WHERE si.supplier_id = s.id) as invoice_count,
                   (SELECT COALESCE(SUM(total_amount), 0) FROM supplier_invoices si WHERE si.supplier_id = s.id) as total_invoiced,
                   (SELECT COALESCE(SUM(amount), 0) FROM supplier_payments sp WHERE sp.supplier_id = s.id) as total_paid
            FROM suppliers s
            ORDER BY s.current_debt DESC
        """).fetchall()
        conn.close()

        output = io.StringIO()
        writer = csv.writer(output, delimiter=';')
        writer.writerow([
            "1C Kodi", "Ta'minlovchi Nomi", "INN", "Telefon", "Kontakt Shaxs",
            "Jami Kirim Summasi", "Jami To'langan", "Joriy Qarz (Saldo)"
        ])

        for s in suppliers:
            writer.writerow([
                s["code_1c"] or "",
                s["name"],
                s["inn"] or "",
                s["phone"] or "",
                s["contact_person"] or "",
                f"{s['total_invoiced']:.2f}",
                f"{s['total_paid']:.2f}",
                f"{s['current_debt']:.2f}"
            ])

        return output.getvalue()

    @staticmethod
    def perform_auto_sync(export_orders: bool = True) -> dict:
        """
        Avtomatik foniy sinxronizatsiya:
        1. 1C ga hali bormagan yangi buyurtmalarni avtomatik XML qilib chiqaradi va eksport papkasiga joylaydi
           (export_orders=False bo'lsa o'tkazib yuboriladi — Active Client rejimida buyurtmalar HTTP orqali yuboriladi).
        2. Ta'minlovchilar kirim hujjatlarini chiqaradi.
        3. Imports (hotfolder) papkasida 1C dan kelgan yangi XML fayllar bo'lsa, avtomatik o'qib qoldiq va qarzlarni yangilaydi.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Eksport qilinmagan buyurtmalarni aniqlash
        pending_orders = cursor.execute("SELECT id FROM orders WHERE is_exported_to_1c = 0").fetchall() if export_orders else []
        exported_orders_count = 0
        if pending_orders:
            order_ids = [r["id"] for r in pending_orders]
            C1ExchangeService.export_orders_to_commerceml(order_ids)
            placeholders = ",".join(["?"] * len(order_ids))
            cursor.execute(f"UPDATE orders SET is_exported_to_1c = 1 WHERE id IN ({placeholders})", order_ids)
            conn.commit()
            exported_orders_count = len(order_ids)

        # 2. Imports jildidagi yangi XML fayllarni avtomatik tekshirish
        imported_files_count = 0
        import_stats = {"products_updated": 0, "stock_updated": 0, "debts_updated": 0}
        if os.path.exists(IMPORTS_DIR):
            for fname in os.listdir(IMPORTS_DIR):
                if fname.endswith(".xml"):
                    fpath = os.path.join(IMPORTS_DIR, fname)
                    try:
                        with open(fpath, "r", encoding="utf-8") as f:
                            content = f.read()
                        st = C1ExchangeService.import_from_commerceml_xml(content)
                        for k in import_stats:
                            import_stats[k] += st[k]
                        imported_files_count += 1
                        # Faylni arxivga ko'chirish
                        archive_dir = os.path.join(IMPORTS_DIR, "archive")
                        os.makedirs(archive_dir, exist_ok=True)
                        os.rename(fpath, os.path.join(archive_dir, fname))
                    except Exception as err:
                        print(f"Avtomatik importda xatolik ({fname}):", err)

        # 3. Log yozish
        summary_msg = f"Avtomatik sinxronizatsiya: {exported_orders_count} ta yangi buyurtma 1C ga uzatildi, {imported_files_count} ta 1C fayli qayta ishlandi."
        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES ('Avtomatik Sinxronizatsiya (Daemon)', 'Muvaffaqiyatli', ?)
        """, (summary_msg,))
        conn.commit()
        conn.close()

        return {
            "exported_orders": exported_orders_count,
            "imported_files": imported_files_count,
            "stats": import_stats,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }


class C1ActiveClient:
    """
    ERP dasturining o'zidan 1C:Korxona tizimiga faol (Active Client) so'rovlar yuboruvchi sinf.
    Urllib kutubxonasi yordamida 1C HTTP-servislariga GET/POST so'rovlar yuboradi va olingan javoblarni
    to'g'ridan-to'g'ri ERP ma'lumotlar bazasiga sinxronlashtiradi.
    """

    @staticmethod
    def _make_request(endpoint: str, method: str = "GET", data: dict = None, timeout: int = 15) -> dict:
        """
        1C serveriga HTTP so'rov yuborish uchun yagona xizmat funksiyasi.
        Basic Auth va xatoliklarni xavfsiz boshqaradi.
        """
        settings = get_c1_settings()
        server_url = (settings.get("c1_server_url") or "").rstrip("/")
        if not server_url:
            return {"success": False, "error": "1C Server URL manzili sozlanmagan"}

        clean_endpoint = endpoint.strip()
        if not clean_endpoint.startswith("/"):
            clean_endpoint = "/" + clean_endpoint
        url = server_url + clean_endpoint

        headers = {
            "Accept": "application/json",
            "User-Agent": "ProMeat-ERP-ActiveClient/1.0"
        }

        # Basic Auth
        username = settings.get("c1_username") or ""
        password = settings.get("c1_password") or ""
        if username or password:
            creds = f"{username}:{password}".encode("utf-8")
            headers["Authorization"] = f"Basic {base64.b64encode(creds).decode('utf-8')}"

        req_body = None
        if data is not None:
            req_body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"

        start_time = time.time()
        try:
            req = urllib.request.Request(url, data=req_body, headers=headers, method=method.upper())
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = resp.getcode()
                resp_data = resp.read().decode("utf-8")
                elapsed_ms = int((time.time() - start_time) * 1000)

                parsed_json = None
                if resp_data:
                    try:
                        parsed_json = json.loads(resp_data)
                    except json.JSONDecodeError:
                        parsed_json = {"raw_text": resp_data}

                return {
                    "success": 200 <= status_code < 300,
                    "status_code": status_code,
                    "elapsed_ms": elapsed_ms,
                    "data": parsed_json,
                    "url": url
                }
        except urllib.error.HTTPError as he:
            elapsed_ms = int((time.time() - start_time) * 1000)
            err_body = ""
            try:
                err_body = he.read().decode("utf-8")
            except Exception:
                pass
            return {
                "success": False,
                "status_code": he.code,
                "elapsed_ms": elapsed_ms,
                "error": f"HTTP {he.code}: {he.reason}. {err_body[:200]}",
                "url": url
            }
        except urllib.error.URLError as ue:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return {
                "success": False,
                "status_code": None,
                "elapsed_ms": elapsed_ms,
                "error": f"Ulanish xatosi (URLError): {ue.reason}",
                "url": url
            }
        except Exception as e:
            elapsed_ms = int((time.time() - start_time) * 1000)
            return {
                "success": False,
                "status_code": None,
                "elapsed_ms": elapsed_ms,
                "error": f"Noma'lum xatolik: {str(e)}",
                "url": url
            }

    @staticmethod
    def _resolve_warehouse_id(cursor, stk: dict):
        """1C dan kelgan ombor yozuvini ERP omboriga moslash: avval code_1c, keyin nomi, keyin ID bo'yicha."""
        w_code = str(stk.get("warehouse_code_1c") or "").strip()
        if w_code:
            row = cursor.execute("SELECT id FROM warehouses WHERE code_1c = ?", (w_code,)).fetchone()
            if row:
                return row["id"]
        w_name = str(stk.get("warehouse_name") or "").strip()
        if w_name:
            row = cursor.execute("SELECT id FROM warehouses WHERE name = ?", (w_name,)).fetchone()
            if row:
                return row["id"]
        w_id = stk.get("warehouse_id")
        if w_id:
            row = cursor.execute("SELECT id FROM warehouses WHERE id = ?", (w_id,)).fetchone()
            if row:
                return row["id"]
        return None

    @staticmethod
    def ping() -> dict:
        """
        1C Server bilan aloqani tekshirish (Ping / Health check).
        """
        settings = get_c1_settings()
        endpoint = settings.get("c1_endpoint_ping") or "/ping"
        res = C1ActiveClient._make_request(endpoint, method="GET", timeout=7)

        conn = get_db_connection()
        cursor = conn.cursor()
        status_txt = "Muvaffaqiyatli" if res.get("success") else "Xatolik"
        details_txt = f"1C Ping: {res.get('url')} - {res.get('elapsed_ms', 0)}ms. "
        if res.get("success"):
            details_txt += f"Javob: {json.dumps(res.get('data', {}), ensure_ascii=False)[:150]}"
        else:
            details_txt += f"Xato: {res.get('error')}"

        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES ('1C Ulanish Tekshiruvi (Ping)', ?, ?)
        """, (status_txt, details_txt))
        conn.commit()
        conn.close()

        return res

    @staticmethod
    def pull_stock_and_prices() -> dict:
        """
        1C:Korxona serveridan joriy qoldiqlar va yangilangan narxlarni so'rab olib (Active GET),
        ERP bazasidagi mahsulotlar va ombor qoldiqlari bilan sinxronlashtiradi.
        """
        settings = get_c1_settings()
        endpoint = settings.get("c1_endpoint_stock") or "/stock"
        res = C1ActiveClient._make_request(endpoint, method="GET", timeout=20)

        if not res.get("success"):
            # Xatolik logi
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO c1_logs (operation, status, details)
                VALUES ('1C dan qoldiq va narxlarni olish (Active GET)', 'Xatolik', ?)
            """, (f"URL: {res.get('url')}. Xatolik: {res.get('error')}",))
            conn.commit()
            conn.close()
            return res

        data = res.get("data") or {}
        products_list = data.get("products", [])
        if not isinstance(products_list, list):
            return {"success": False, "error": "1C qaytargan ma'lumot formati noto'g'ri (products massiv bo'lishi kerak)"}

        conn = get_db_connection()
        cursor = conn.cursor()

        stats = {
            "products_created": 0,
            "products_updated": 0,
            "stock_records_updated": 0,
            "stock_records_skipped": 0
        }
        unknown_warehouses = set()

        for item in products_list:
            code_1c = str(item.get("code_1c") or "").strip()
            name = str(item.get("name") or "").strip()
            barcode = str(item.get("barcode") or "").strip()
            category = str(item.get("category") or "Boshqa").strip()
            unit = str(item.get("unit") or "kg").strip()
            sale_price = float(item.get("sale_price") or 0)
            cost_price = float(item.get("cost_price") or 0)

            if not name and not code_1c:
                continue

            # Mahsulotni qidirish
            existing = None
            if code_1c:
                existing = cursor.execute("SELECT id FROM products WHERE code_1c = ?", (code_1c,)).fetchone()
            if not existing and barcode:
                existing = cursor.execute("SELECT id FROM products WHERE barcode = ?", (barcode,)).fetchone()
            if not existing and name:
                existing = cursor.execute("SELECT id FROM products WHERE name = ?", (name,)).fetchone()

            currency = str(item.get("currency") or "UZS").strip()

            if existing:
                p_id = existing["id"]
                cursor.execute("""
                    UPDATE products
                    SET name = COALESCE(NULLIF(?, ''), name),
                        price = CASE WHEN ? > 0 THEN ? ELSE price END,
                        cost_price = CASE WHEN ? > 0 THEN ? ELSE cost_price END,
                        unit = COALESCE(NULLIF(?, ''), unit),
                        currency = COALESCE(NULLIF(?, ''), currency),
                        code_1c = COALESCE(NULLIF(?, ''), code_1c),
                        barcode = COALESCE(NULLIF(?, ''), barcode)
                    WHERE id = ?
                """, (name, sale_price, sale_price, cost_price, cost_price, unit, currency, code_1c, barcode, p_id))
                stats["products_updated"] += 1
            else:
                cursor.execute("""
                    INSERT INTO products (code_1c, name, category, unit, currency, barcode, price, cost_price)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (code_1c, name, category, unit, currency, barcode, sale_price, cost_price))
                p_id = cursor.lastrowid
                stats["products_created"] += 1

            # Ombor qoldiqlarini yangilash
            stocks = item.get("stocks")
            if isinstance(stocks, list):
                for stk in stocks:
                    qty = float(stk.get("quantity") or 0)
                    w_id = C1ActiveClient._resolve_warehouse_id(cursor, stk)
                    if not w_id:
                        # Ombor ERP da topilmadi — qoldiqni boshqa omborga noto'g'ri yozmaslik uchun o'tkazib yuboramiz
                        stats["stock_records_skipped"] += 1
                        unknown_warehouses.add(str(stk.get("warehouse_code_1c") or stk.get("warehouse_name") or stk.get("warehouse_id") or "?"))
                        continue

                    # Stock jadvalini yangilash
                    stk_row = cursor.execute(
                        "SELECT id FROM stock WHERE product_id = ? AND warehouse_id = ?",
                        (p_id, w_id)
                    ).fetchone()
                    if stk_row:
                        cursor.execute("""
                            UPDATE stock
                            SET quantity = ?
                            WHERE id = ?
                        """, (qty, stk_row["id"]))
                    else:
                        cursor.execute("""
                            INSERT INTO stock (product_id, warehouse_id, quantity)
                            VALUES (?, ?, ?)
                        """, (p_id, w_id, qty))
                    stats["stock_records_updated"] += 1

        # Muvaffaqiyatli log
        details_txt = (
            f"1C dan {len(products_list)} ta mahsulot ma'lumoti olindi. "
            f"Yangilandi: {stats['products_updated']}, Yangi qo'shildi: {stats['products_created']}, "
            f"Qoldiqlar yozildi: {stats['stock_records_updated']}"
        )
        if unknown_warehouses:
            details_txt += (
                f". O'tkazib yuborilgan qoldiqlar: {stats['stock_records_skipped']} "
                f"(ERP da topilmagan omborlar: {', '.join(sorted(unknown_warehouses))})"
            )
        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES ('1C dan qoldiq va narxlarni olish (Active GET)', 'Muvaffaqiyatli', ?)
        """, (details_txt,))

        conn.commit()
        conn.close()

        res["stats"] = stats
        return res

    @staticmethod
    def pull_supplier_debts() -> dict:
        """
        1C:Korxona serveridan ta'minlovchilar bo'yicha joriy qarzdorliklarni so'rab olib (Active GET),
        ERP bazasidagi ta'minlovchilar balansi bilan sinxronlashtiradi.
        """
        settings = get_c1_settings()
        endpoint = settings.get("c1_endpoint_debts") or "/debts"
        res = C1ActiveClient._make_request(endpoint, method="GET", timeout=20)

        if not res.get("success"):
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO c1_logs (operation, status, details)
                VALUES (?, ?, ?)
            """, ("1C dan ta'minlovchi qarzdorliklarini olish (Active GET)", "Xatolik", f"URL: {res.get('url')}. Xatolik: {res.get('error')}"))
            conn.commit()
            conn.close()
            return res

        data = res.get("data") or {}
        suppliers_list = data.get("suppliers", [])
        if not isinstance(suppliers_list, list):
            return {"success": False, "error": "1C qaytargan format noto'g'ri (suppliers massiv bo'lishi kerak)"}

        conn = get_db_connection()
        cursor = conn.cursor()

        stats = {
            "suppliers_updated": 0,
            "suppliers_created": 0
        }

        for sup in suppliers_list:
            code_1c = str(sup.get("code_1c") or "").strip()
            inn = str(sup.get("inn") or "").strip()
            name = str(sup.get("name") or "").strip()
            debt = float(sup.get("current_debt") or 0)
            phone = str(sup.get("phone") or "").strip()

            if not name and not code_1c and not inn:
                continue

            existing = None
            if code_1c:
                existing = cursor.execute("SELECT id FROM suppliers WHERE code_1c = ?", (code_1c,)).fetchone()
            if not existing and inn:
                existing = cursor.execute("SELECT id FROM suppliers WHERE inn = ?", (inn,)).fetchone()
            if not existing and name:
                existing = cursor.execute("SELECT id FROM suppliers WHERE name = ?", (name,)).fetchone()

            if existing:
                cursor.execute("""
                    UPDATE suppliers
                    SET current_debt = ?,
                        code_1c = COALESCE(NULLIF(?, ''), code_1c),
                        inn = COALESCE(NULLIF(?, ''), inn),
                        phone = COALESCE(NULLIF(?, ''), phone)
                    WHERE id = ?
                """, (debt, code_1c, inn, phone, existing["id"]))
                stats["suppliers_updated"] += 1
            else:
                cursor.execute("""
                    INSERT INTO suppliers (name, inn, phone, code_1c, current_debt)
                    VALUES (?, ?, ?, ?, ?)
                """, (name or f"1C Ta'minotchi ({code_1c})", inn, phone, code_1c, debt))
                stats["suppliers_created"] += 1

        details_txt = (
            f"1C dan {len(suppliers_list)} ta ta'minlovchi ma'lumoti olindi. "
            f"Qarzdorliklar yangilandi: {stats['suppliers_updated']}, Yangi kiritildi: {stats['suppliers_created']}"
        )
        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES (?, ?, ?)
        """, ("1C dan ta'minlovchi qarzdorliklarini olish (Active GET)", "Muvaffaqiyatli", details_txt))

        conn.commit()
        conn.close()

        res["stats"] = stats
        return res

    @staticmethod
    def push_orders(order_ids: list = None) -> dict:
        """
        ERP dasturida yig'ilgan buyurtmalarni (yoki ko'rsatilgan order_ids) 1C:Korxona serveriga
        Active POST so'rovi orqali to'g'ridan-to'g'ri jo'natadi va javobiga qarab bazani yangilaydi.
        """
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT o.*, c.name as customer_name, c.inn as customer_inn, c.phone as customer_phone,
                   c.code_1c as customer_code_1c, c.address as customer_address,
                   COALESCE(NULLIF(o.receiver_name, ''), c.contact_person, 'Do''kon vakili') as receiver_name,
                   COALESCE(NULLIF(o.receiver_phone, ''), c.phone, '') as receiver_phone,
                   w.name as warehouse_name,
                   r.name as route_name, r.driver_name, r.driver_phone
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            JOIN warehouses w ON o.warehouse_id = w.id
            LEFT JOIN routes r ON o.route_id = r.id
        """
        params = []
        if order_ids:
            placeholders = ",".join(["?"] * len(order_ids))
            query += f" WHERE o.id IN ({placeholders})"
            params = order_ids
        else:
            query += " WHERE o.is_exported_to_1c = 0"

        orders = cursor.execute(query, params).fetchall()
        if not orders:
            conn.close()
            return {"success": True, "message": "1C ga yuborish uchun yangi buyurtmalar mavjud emas", "orders_pushed": 0}

        orders_payload = []
        for o in orders:
            items = cursor.execute("""
                SELECT oi.*, p.name as product_name, p.code_1c as product_code_1c, p.unit, p.barcode
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id = ?
            """, (o["id"],)).fetchall()

            order_dict = {
                "id": o["id"],
                "order_number": o["order_number"],
                "order_date": str(o["order_date"]),
                "delivery_date": str(o["delivery_date"] or "") if "delivery_date" in o.keys() else "",
                "status": o["status"],
                "payment_type": o["payment_type"],
                "total_amount": float(o["total_amount"] or 0),
                "notes": o["notes"] or "",
                "route": {
                    "id": o["route_id"],
                    "name": o["route_name"] or "",
                    "driver_name": o["driver_name"] or "",
                    "driver_phone": o["driver_phone"] or ""
                },
                "receiver": {
                    "name": o["receiver_name"] or "",
                    "phone": o["receiver_phone"] or ""
                },
                "warehouse": {
                    "id": o["warehouse_id"],
                    "name": o["warehouse_name"]
                },
                "customer": {
                    "id": o["customer_id"],
                    "name": o["customer_name"],
                    "inn": o["customer_inn"] or "",
                    "phone": o["customer_phone"] or "",
                    "code_1c": o["customer_code_1c"] or "",
                    "address": o["customer_address"] or ""
                },
                "items": [
                    {
                        "product_id": it["product_id"],
                        "name": it["product_name"],
                        "code_1c": it["product_code_1c"] or "",
                        "unit": it["unit"],
                        "quantity": float(it["quantity"]),
                        "price": float(it["price"]),
                        "total": float(it["total"])
                    } for it in items
                ]
            }
            orders_payload.append(order_dict)

        payload = {
            "source": "ProMeat-ERP",
            "timestamp": datetime.datetime.now().isoformat(),
            "orders": orders_payload
        }

        settings = get_c1_settings()
        endpoint = settings.get("c1_endpoint_orders") or "/orders"
        res = C1ActiveClient._make_request(endpoint, method="POST", data=payload, timeout=25)

        status_txt = "Muvaffaqiyatli" if res.get("success") else "Xatolik"
        sent_count = len(orders_payload)
        details_txt = f"1C ga {sent_count} ta buyurtma jo'natildi. "

        pushed_ids = []
        failed_ids = []
        if res.get("success"):
            sent_ids = [o["id"] for o in orders]
            resp_data = res.get("data") if isinstance(res.get("data"), dict) else {}
            processed = resp_data.get("processed_orders")
            if isinstance(processed, list):
                # 1C har bir buyurtma bo'yicha natija qaytardi: faqat qabul qilinganlarini belgilaymiz
                accepted = {}
                for p in processed:
                    if not isinstance(p, dict):
                        continue
                    p_id = p.get("erp_order_id", p.get("id"))
                    p_status = str(p.get("status") or "accepted").lower()
                    try:
                        p_id = int(p_id)
                    except (TypeError, ValueError):
                        continue
                    if p_status in ("accepted", "saved_draft", "ok", "success", "created", "updated"):
                        accepted[p_id] = str(p.get("c1_doc_number") or "")
                for o_id in sent_ids:
                    if o_id in accepted:
                        cursor.execute(
                            "UPDATE orders SET is_exported_to_1c = 1, c1_doc_number = ? WHERE id = ?",
                            (accepted[o_id], o_id)
                        )
                        pushed_ids.append(o_id)
                    else:
                        failed_ids.append(o_id)
            else:
                # Eski formatdagi javob (processed_orders yo'q): HTTP 2xx bo'lsa hammasi qabul qilingan deb hisoblanadi
                placeholders = ",".join(["?"] * len(sent_ids))
                cursor.execute(f"UPDATE orders SET is_exported_to_1c = 1 WHERE id IN ({placeholders})", sent_ids)
                pushed_ids = sent_ids
            details_txt += f"1C qabul qildi: {len(pushed_ids)} ta (IDlar: {pushed_ids})."
            if failed_ids:
                status_txt = "Qisman muvaffaqiyatli"
                details_txt += f" 1C qabul qilmadi, keyingi sinxronlashda qayta yuboriladi: {failed_ids}."
        else:
            details_txt += f"Xatolik yuz berdi: {res.get('error')}"

        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES ('1C ga buyurtmalarni yuborish (Active POST)', ?, ?)
        """, (status_txt, details_txt))

        conn.commit()
        conn.close()

        res["orders_pushed"] = len(pushed_ids)
        res["orders_failed"] = failed_ids
        return res

    @staticmethod
    def sync_all() -> dict:
        """
        To'liq sinxronizatsiya sikli:
        1. 1C dan qoldiq va yangilangan narxlarni tortib olish (Pull Stock & Prices)
        2. 1C dan ta'minlovchilar qarzdorliklarini tortib olish (Pull Supplier Debts)
        3. ERP dagi yangi buyurtmalarni 1C ga topshirish (Push Pending Orders)
        """
        start_t = time.time()
        results = {}

        # 1. Ping
        ping_res = C1ActiveClient.ping()
        results["ping"] = ping_res
        if not ping_res.get("success"):
            return {
                "success": False,
                "error": f"1C Server bilan aloqa o'rnatib bo'lmadi: {ping_res.get('error')}",
                "results": results
            }

        # 2. Pull Stock
        results["stock"] = C1ActiveClient.pull_stock_and_prices()

        # 3. Pull Debts
        results["debts"] = C1ActiveClient.pull_supplier_debts()

        # 4. Push Orders
        results["orders"] = C1ActiveClient.push_orders()

        elapsed_ms = int((time.time() - start_t) * 1000)
        all_success = all([
            results["stock"].get("success", False),
            results["debts"].get("success", False),
            results["orders"].get("success", False)
        ])

        conn = get_db_connection()
        cursor = conn.cursor()
        status_txt = "Muvaffaqiyatli" if all_success else "Qisman muvaffaqiyatli"
        summary_details = (
            f"Active 1C to'liq sinxronizatsiya yakunlandi ({elapsed_ms}ms). "
            f"Mahsulotlar yangilandi: {results['stock'].get('stats', {}).get('products_updated', 0)}, "
            f"Ta'minlovchilar: {results['debts'].get('stats', {}).get('suppliers_updated', 0)}, "
            f"Uzatilgan buyurtmalar: {results['orders'].get('orders_pushed', 0)}"
        )
        cursor.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES (?, ?, ?)
        """, ("To'liq Sinxronizatsiya (Active Client)", status_txt, summary_details))
        conn.commit()
        conn.close()

        return {
            "success": all_success,
            "elapsed_ms": elapsed_ms,
            "results": results,
            "summary": summary_details,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
