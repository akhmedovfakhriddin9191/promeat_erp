import os
import json
import datetime
import time
import tornado.ioloop
import tornado.web
import tornado.httputil
from database import get_db_connection, init_db, get_c1_settings, save_c1_settings, make_auth_token, verify_auth_token, get_c1_webhook_token
from c1_service import C1ExchangeService, C1ActiveClient, EXPORTS_DIR, IMPORTS_DIR

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
DIST_DIR = os.path.join(BASE_DIR, "windows", "dist")

GLOBAL_SYNC_VERSION = int(time.time() * 1000)
LATEST_SYSTEM_NOTIFICATION = None

# Tizimga kirmasdan (token talab qilinmasdan) ochiq bo'lgan API yo'llari.
# /api/1c/webhook/ o'zining alohida API kaliti (c1_webhook_token) bilan himoyalangan.
PUBLIC_API_PREFIXES = (
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/me",
    "/api/system/sync-status",
    "/api/mock-1c/",
    "/api/1c/webhook/",
)

def bump_sync_version():
    global GLOBAL_SYNC_VERSION
    GLOBAL_SYNC_VERSION = int(time.time() * 1000)
    return GLOBAL_SYNC_VERSION

class BaseHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Content-Type", "application/json; charset=UTF-8")
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def options(self, *args, **kwargs):
        self.set_status(204)
        self.finish()

    def prepare(self):
        # Barcha /api/ so'rovlari uchun imzolangan sessiya tokeni talab qilinadi
        if self.request.method == "OPTIONS":
            return
        path = self.request.path
        if not path.startswith("/api/") or path.startswith(PUBLIC_API_PREFIXES):
            return
        user = self.get_current_user()
        if not user:
            self.set_status(401)
            self.finish(json.dumps({"status": "error", "message": "Avval tizimga kiring (login talab qilinadi)!"}))
            return
        if self.request.method in ("POST", "PUT", "DELETE", "PATCH") and user.get("permission") == "read_only":
            self.set_status(403)
            self.finish(json.dumps({
                "status": "error",
                "message": "Sizda ma'lumotlarni o'zgartirish huquqi yo'q! (Faqat ko'rish / Read-only rejimi)"
            }))

    def on_finish(self):
        # Agar ma'lumotlar o'zgartirilgan bo'lsa (POST/PUT/DELETE) va xato bo'lmasa, sinxronizatsiya versiyasini oshiramiz
        if self.request.method in ("POST", "PUT", "DELETE", "PATCH"):
            status = self.get_status()
            if 200 <= status < 300:
                p = self.request.path
                if not (p.startswith("/api/telegram/test") or p.startswith("/api/telegram/auto-detect") or p.startswith("/api/1c/client/ping") or p.startswith("/api/auth/login")):
                    bump_sync_version()

    def get_json_body(self):
        try:
            return json.loads(self.request.body.decode("utf-8"))
        except Exception:
            return {}

    def get_current_user(self):
        auth_header = self.request.headers.get("Authorization")
        token = None
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
        if not token:
            token = self.get_cookie("promeat_session")
        
        if token:
            try:
                user_id = verify_auth_token(token)
                if user_id is not None:
                    from database import get_user_by_id
                    user = get_user_by_id(user_id)
                    if user and user.get("is_active"):
                        return user
            except Exception:
                pass
        return None

    def require_permission(self, needed="read_write"):
        user = self.get_current_user()
        if not user:
            self.set_status(401)
            self.write(json.dumps({"status": "error", "message": "Avval tizimga kiring (login talab qilinadi)!"}))
            return False
        if user.get("permission") == "read_only" and needed == "read_write":
            self.set_status(403)
            self.write(json.dumps({
                "status": "error",
                "message": "Sizda ma'lumotlarni o'zgartirish huquqi yo'q! (Faqat ko'rish / Read-only rejimi)"
            }))
            return False
        return True

class NoCacheStaticFileHandler(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path):
        self.set_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
        self.set_header("Pragma", "no-cache")
        self.set_header("Expires", "0")

# ----------------- Auth & Users Handlers -----------------
class AuthLoginHandler(BaseHandler):
    def post(self):
        body = self.get_json_body()
        username = body.get("username", "").strip()
        password = body.get("password", "").strip()
        
        from database import authenticate_user
        user = authenticate_user(username, password)
        if not user:
            self.set_status(401)
            self.write(json.dumps({"status": "error", "message": "Noto'g'ri login yoki parol!"}))
            return
        
        token = make_auth_token(user)
        self.set_cookie("promeat_session", token, path="/", expires_days=30, httponly=True)
        self.write(json.dumps({
            "status": "success",
            "message": f"Xush kelibsiz, {user['full_name']}!",
            "token": token,
            "user": user
        }))

class AuthLogoutHandler(BaseHandler):
    def post(self):
        self.clear_cookie("promeat_session", path="/")
        self.write(json.dumps({"status": "success", "message": "Tizimdan muvaffaqiyatli chiqildi."}))

class AuthMeHandler(BaseHandler):
    def get(self):
        user = self.get_current_user()
        if not user:
            # Agar login qilinmagan bo'lsa
            self.write(json.dumps({"status": "guest", "user": None}))
            return
        self.write(json.dumps({"status": "success", "user": user}))

class UsersHandler(BaseHandler):
    def get(self):
        from database import get_all_users
        self.write(json.dumps({"status": "success", "data": get_all_users()}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        user = self.get_current_user()
        if user and user.get("role") != "admin":
            self.set_status(403)
            self.write(json.dumps({"status": "error", "message": "Faqat Administrator yangi foydalanuvchi yarata oladi!"}))
            return
        body = self.get_json_body()
        username = (body.get("username") or "").strip()
        password = (body.get("password") or "").strip()
        full_name = (body.get("full_name") or "").strip()
        role = body.get("role", "agent")
        permission = body.get("permission", "read_write")

        if not username or not password or not full_name:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Login, parol va F.I.Sh to'ldirilishi shart!"}))
            return

        from database import create_user
        try:
            uid = create_user(
                username=username,
                password=password,
                full_name=full_name,
                role=role,
                permission=permission
            )
            self.write(json.dumps({
                "status": "success",
                "message": f"Yangi xodim '{full_name}' muvaffaqiyatli qo'shildi!",
                "user_id": uid
            }))
        except Exception as e:
            self.set_status(400)
            msg = str(e)
            if "UNIQUE constraint failed" in msg:
                msg = f"'{username}' logini allaqachon band! Boshqa login tanlang."
            self.write(json.dumps({"status": "error", "message": msg}))

class SingleUserHandler(BaseHandler):
    def put(self, user_id_str):
        if not self.require_permission("read_write"):
            return
        user = self.get_current_user()
        if user and user.get("role") != "admin":
            self.set_status(403)
            self.write(json.dumps({"status": "error", "message": "Faqat Administrator xodim ma'lumotlarini tahrirlay oladi!"}))
            return
        
        user_id = int(user_id_str)
        body = self.get_json_body()
        full_name = (body.get("full_name") or "").strip()
        role = body.get("role", "agent")
        permission = body.get("permission", "read_write")
        is_active = int(body.get("is_active", 1))
        password = body.get("password")

        if not full_name:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "F.I.Sh kiritilishi shart!"}))
            return

        from database import update_user
        try:
            success = update_user(
                user_id=user_id,
                full_name=full_name,
                role=role,
                permission=permission,
                is_active=is_active,
                password=password
            )
            if success:
                self.write(json.dumps({"status": "success", "message": "Xodim ma'lumotlari muvaffaqiyatli yangilandi!"}))
            else:
                self.set_status(404)
                self.write(json.dumps({"status": "error", "message": "Xodim topilmadi"}))
        except Exception as e:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

    def delete(self, user_id_str):
        if not self.require_permission("read_write"):
            return
        user = self.get_current_user()
        if user and user.get("role") != "admin":
            self.set_status(403)
            self.write(json.dumps({"status": "error", "message": "Faqat Administrator xodimni o'chira oladi!"}))
            return

        user_id = int(user_id_str)
        if user_id == 1:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Asosiy Administrator (ID: 1) hisobini o'chirib bo'lmaydi!"}))
            return

        from database import delete_user
        try:
            success = delete_user(user_id)
            if success:
                self.write(json.dumps({"status": "success", "message": "Xodim tizimdan o'chirildi!"}))
            else:
                self.set_status(404)
                self.write(json.dumps({"status": "error", "message": "Xodim topilmadi"}))
        except Exception as e:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class ChangePasswordHandler(BaseHandler):
    def post(self):
        user = self.get_current_user()
        if not user:
            self.set_status(401)
            self.write(json.dumps({"status": "error", "message": "Avtorizatsiyadan o'tilmagan"}))
            return
        body = self.get_json_body()
        new_password = (body.get("new_password") or "").strip()
        if not new_password or len(new_password) < 3:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Yangi parol kamida 3 ta belgidan iborat bo'lishi kerak!"}))
            return
        
        from database import change_user_password
        try:
            success = change_user_password(user["id"], new_password)
            if success:
                self.write(json.dumps({"status": "success", "message": "Parol muvaffaqiyatli yangilandi!"}))
            else:
                self.set_status(404)
                self.write(json.dumps({"status": "error", "message": "Foydalanuvchi topilmadi"}))
        except Exception as e:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

# ----------------- Dashboard & Reports -----------------
class DashboardHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()

        # Statistika
        total_products = cursor.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        total_suppliers = cursor.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        total_orders = cursor.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        
        # Jami ta'minlovchilardan qarzdorlik
        supplier_debt = cursor.execute("SELECT COALESCE(SUM(current_debt), 0) FROM suppliers").fetchone()[0]
        
        # Jami ombordagi tovarlar qiymati (tannarxda)
        stock_value = cursor.execute("""
            SELECT COALESCE(SUM(s.quantity * p.cost_price), 0)
            FROM stock s
            JOIN products p ON s.product_id = p.id
        """).fetchone()[0]

        # Jami sotuv va tushum
        sales_total = cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE status != 'Bekor qilindi'
        """).fetchone()[0]

        # Kam qolgan tovarlar
        low_stock = cursor.execute("""
            SELECT p.id, p.name, p.min_stock, COALESCE(SUM(s.quantity), 0) as current_stock
            FROM products p
            LEFT JOIN stock s ON p.id = s.product_id
            GROUP BY p.id
            HAVING current_stock <= p.min_stock
        """).fetchall()

        # Oxirgi buyurtmalar
        recent_orders = cursor.execute("""
            SELECT o.*, c.name as customer_name
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            ORDER BY o.id DESC LIMIT 5
        """).fetchall()

        # Qisman qaytarilgan va izohli marshrutlar (Dashboard uchun)
        partial_returns = cursor.execute("""
            SELECT r.id, r.name, r.agent_name, r.driver_name, r.driver_phone, r.status,
                   COALESCE(r.comment, '') as comment,
                   r.updated_at,
                   (SELECT COUNT(*) FROM orders o WHERE o.route_id = r.id) as order_count,
                   (SELECT COALESCE(SUM(total_amount), 0) FROM orders o WHERE o.route_id = r.id) as total_amount,
                   (SELECT GROUP_CONCAT(c.name, ', ') FROM customers c WHERE c.route_id = r.id) as stores
            FROM routes r
            WHERE r.status = 'Qisman qaytarildi' OR (r.comment IS NOT NULL AND r.comment != '')
            ORDER BY r.id DESC LIMIT 15
        """).fetchall()

        conn.close()

        self.write(json.dumps({
            "status": "success",
            "data": {
                "total_products": total_products,
                "total_suppliers": total_suppliers,
                "total_orders": total_orders,
                "supplier_debt": supplier_debt,
                "stock_value": stock_value,
                "sales_total": sales_total,
                "low_stock": [dict(r) for r in low_stock],
                "recent_orders": [dict(r) for r in recent_orders],
                "partial_returns": [dict(r) for r in partial_returns],
                "partial_returns_count": len(partial_returns)
            }
        }))

# ----------------- Mahsulotlar (МД_Товары) -----------------
class ProductsHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT p.*,
                   COALESCE(SUM(s.quantity), 0) as total_stock
            FROM products p
            LEFT JOIN stock s ON p.id = s.product_id
            GROUP BY p.id
            ORDER BY p.name ASC
        """
        products = cursor.execute(query).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(p) for p in products]}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO products (code_1c, barcode, name, category, unit, currency, cost_price, price, wholesale_price, min_stock)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("code_1c") or f"PRD-{datetime.datetime.now().strftime('%M%S')}",
                data.get("barcode"),
                data["name"],
                data.get("category", "Umumiy"),
                data.get("unit", "dona"),
                data.get("currency", "UZS"),
                float(data.get("cost_price", 0)),
                float(data["price"]),
                float(data.get("wholesale_price", 0)),
                int(data.get("min_stock", 10))
            ))
            new_id = cursor.lastrowid
            # Standart Asosiy omborga qoldiq kiritamiz
            cursor.execute("INSERT INTO stock (product_id, warehouse_id, quantity) VALUES (?, 1, ?)", (new_id, float(data.get("initial_stock", 0))))
            conn.commit()
            conn.close()
            self.write(json.dumps({"status": "success", "message": "Mahsulot muvaffaqiyatli saqlandi", "id": new_id}))
        except Exception as e:
            conn.close()
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class SingleProductHandler(BaseHandler):
    def get(self, product_id_str):
        from database import get_product_by_id
        prod = get_product_by_id(int(product_id_str))
        if prod:
            self.write(json.dumps({"status": "success", "data": prod}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Mahsulot topilmadi"}))

    def put(self, product_id_str):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        from database import update_product_full
        success = update_product_full(int(product_id_str), data)
        if success:
            self.write(json.dumps({"status": "success", "message": "Mahsulot ma'lumotlari muvaffaqiyatli yangilandi!"}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Mahsulot topilmadi"}))

    def delete(self, product_id_str):
        if not self.require_permission("read_write"):
            return
        user = self.get_current_user()
        if user and user.get("role") != "admin":
            self.set_status(403)
            self.write(json.dumps({"status": "error", "message": "Faqat administrator tovarlarni o'chira oladi"}))
            return
        from database import delete_product
        success = delete_product(int(product_id_str))
        if success:
            self.write(json.dumps({"status": "success", "message": "Mahsulot muvaffaqiyatli o'chirildi!"}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Mahsulot topilmadi"}))

# ----------------- Ombor va Qoldiqlar (МД_Склад, МД_Количество_продукции) -----------------
class StockHandler(BaseHandler):
    def get(self):
        warehouse_id = self.get_argument("warehouse_id", None)
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT p.id as product_id, p.code_1c, p.barcode, p.name, p.category, p.unit, p.cost_price, p.price,
                   w.id as warehouse_id, w.name as warehouse_name,
                   COALESCE(s.quantity, 0) as quantity,
                   (COALESCE(s.quantity, 0) * p.cost_price) as total_cost_value,
                   (COALESCE(s.quantity, 0) * p.price) as total_retail_value,
                   p.min_stock
            FROM products p
            CROSS JOIN warehouses w
            LEFT JOIN stock s ON s.product_id = p.id AND s.warehouse_id = w.id
        """
        params = []
        if warehouse_id:
            query += " WHERE w.id = ?"
            params.append(warehouse_id)

        query += " ORDER BY p.name, w.name"
        rows = cursor.execute(query, params).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

class WarehousesHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM warehouses ORDER BY id").fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

# ----------------- Ta'minlovchilar va Qarzdorlik -----------------
class SuppliersHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT s.*,
                   (SELECT COUNT(*) FROM supplier_invoices si WHERE si.supplier_id = s.id) as invoice_count,
                   (SELECT COALESCE(SUM(total_amount), 0) FROM supplier_invoices si WHERE si.supplier_id = s.id) as total_invoices_sum,
                   (SELECT COALESCE(SUM(amount), 0) FROM supplier_payments sp WHERE sp.supplier_id = s.id) as total_paid_sum
            FROM suppliers s
            ORDER BY s.current_debt DESC
        """
        suppliers = cursor.execute(query).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(s) for s in suppliers]}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO suppliers (code_1c, name, phone, contact_person, inn, address, current_debt)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("code_1c") or f"SUP-{datetime.datetime.now().strftime('%M%S')}",
                data["name"],
                data.get("phone"),
                data.get("contact_person"),
                data.get("inn"),
                data.get("address"),
                float(data.get("current_debt", 0.0))
            ))
            new_id = cursor.lastrowid
            conn.commit()
            conn.close()
            self.write(json.dumps({"status": "success", "message": "Ta'minlovchi qo'shildi", "id": new_id}))
        except Exception as e:
            conn.close()
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class SupplierStatementHandler(BaseHandler):
    """
    Ta'minlovchi bilan o'zaro hisob-kitoblar solishtirma dalolatnomasi (Акт сверки).
    Kirim nakladnoylari (Kredit - qarz ortishi) va To'lovlar (Debet - qarz kamayishi)
    """
    def get(self, supplier_id):
        conn = get_db_connection()
        cursor = conn.cursor()

        supplier = cursor.execute("SELECT * FROM suppliers WHERE id = ?", (supplier_id,)).fetchone()
        if not supplier:
            conn.close()
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Ta'minlovchi topilmadi"}))
            return

        invoices = cursor.execute("""
            SELECT id, invoice_number as doc_number, doc_date, total_amount as credit, 0.0 as debit,
                   'Kirim nakladnoy' as operation, notes
            FROM supplier_invoices
            WHERE supplier_id = ?
        """, (supplier_id,)).fetchall()

        payments = cursor.execute("""
            SELECT id, payment_number as doc_number, payment_date as doc_date, 0.0 as credit, amount as debit,
                   'To''lov (' || payment_method || ')' as operation, notes
            FROM supplier_payments
            WHERE supplier_id = ?
        """, (supplier_id,)).fetchall()

        # Barchasini sanasi bo'yicha tartiblash
        operations = sorted(
            [dict(i) for i in invoices] + [dict(p) for p in payments],
            key=lambda x: x["doc_date"]
        )

        running_saldo = 0.0
        for op in operations:
            running_saldo += (op["credit"] - op["debit"])
            op["saldo_after"] = running_saldo

        conn.close()
        self.write(json.dumps({
            "status": "success",
            "data": {
                "supplier": dict(supplier),
                "statement": operations,
                "current_saldo": running_saldo
            }
        }))

class SupplierInvoicesHandler(BaseHandler):
    """Kirim nakladnoy yaratish (ta'minlovchidan tovar qabul qilish va omborga qo'shish)"""
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT si.*, s.name as supplier_name, w.name as warehouse_name
            FROM supplier_invoices si
            JOIN suppliers s ON si.supplier_id = s.id
            JOIN warehouses w ON si.warehouse_id = w.id
            ORDER BY si.id DESC
        """
        rows = cursor.execute(query).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            supplier_id = int(data["supplier_id"])
            warehouse_id = int(data.get("warehouse_id", 1))
            doc_date = data.get("doc_date", datetime.date.today().strftime("%Y-%m-%d"))
            inv_num = data.get("invoice_number") or f"PRIH-{datetime.datetime.now().strftime('%Y%m%d-%H%M')}"
            items = data.get("items", [])
            total_amount = float(data.get("total_amount", sum(float(i["quantity"]) * float(i["cost_price"]) for i in items)))

            cursor.execute("""
                INSERT INTO supplier_invoices (invoice_number, doc_date, supplier_id, warehouse_id, total_amount, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (inv_num, doc_date, supplier_id, warehouse_id, total_amount, data.get("notes", "")))
            invoice_id = cursor.lastrowid

            for itm in items:
                p_id = int(itm["product_id"])
                qty = float(itm["quantity"])
                cost = float(itm["cost_price"])
                total = qty * cost

                cursor.execute("""
                    INSERT INTO supplier_invoice_items (invoice_id, product_id, quantity, cost_price, total)
                    VALUES (?, ?, ?, ?, ?)
                """, (invoice_id, p_id, qty, cost, total))

                # Ombor qoldig'ini oshirish
                cursor.execute("""
                    INSERT INTO stock (product_id, warehouse_id, quantity)
                    VALUES (?, ?, ?)
                    ON CONFLICT(product_id, warehouse_id) DO UPDATE SET quantity = quantity + ?
                """, (p_id, warehouse_id, qty, qty))

                # Harakat yozish
                cursor.execute("""
                    INSERT INTO stock_movements (doc_type, doc_id, product_id, warehouse_id, qty_change, notes)
                    VALUES ('Kirim (Ta''minlovchi)', ?, ?, ?, ?, ?)
                """, (invoice_id, p_id, warehouse_id, qty, f"Kirim nakladnoy №{inv_num}"))

            # Ta'minlovchining qarzini oshirish (chunki tovar yetkazib berdi)
            cursor.execute("""
                UPDATE suppliers SET current_debt = current_debt + ? WHERE id = ?
            """, (total_amount, supplier_id))

            conn.commit()
            conn.close()
            self.write(json.dumps({"status": "success", "message": "Kirim hujjati saqlandi", "id": invoice_id}))
        except Exception as e:
            conn.rollback()
            conn.close()
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class SupplierPaymentsHandler(BaseHandler):
    """Ta'minlovchiga to'lov qilish (qarzni kamaytirish)"""
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT sp.*, s.name as supplier_name
            FROM supplier_payments sp
            JOIN suppliers s ON sp.supplier_id = s.id
            ORDER BY sp.id DESC
        """
        rows = cursor.execute(query).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            supplier_id = int(data["supplier_id"])
            amount = float(data["amount"])
            payment_method = data.get("payment_method", "Bank")
            pay_num = data.get("payment_number") or f"PAY-{datetime.datetime.now().strftime('%Y%m%d-%H%M')}"
            pay_date = data.get("payment_date", datetime.date.today().strftime("%Y-%m-%d"))

            cursor.execute("""
                INSERT INTO supplier_payments (payment_number, payment_date, supplier_id, amount, payment_method, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (pay_num, pay_date, supplier_id, amount, payment_method, data.get("notes", "")))
            pay_id = cursor.lastrowid

            # Ta'minlovchi qarzini kamaytirish
            cursor.execute("""
                UPDATE suppliers SET current_debt = current_debt - ? WHERE id = ?
            """, (amount, supplier_id))

            conn.commit()
            conn.close()
            self.write(json.dumps({"status": "success", "message": "To'lov muvaffaqiyatli amalga oshirildi", "id": pay_id}))
        except Exception as e:
            conn.rollback()
            conn.close()
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

# ----------------- Buyurtmalar (МД_Заказ va МД_Заказы на редактирования) -----------------
class OrdersHandler(BaseHandler):
    def get(self):
        status_filter = self.get_argument("status", None)
        route_filter = self.get_argument("route_id", None)
        unassigned_or_route = self.get_argument("unassigned_or_route", None)

        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT o.*, c.name as customer_name, c.phone as customer_phone, c.address as customer_address,
                   COALESCE(NULLIF(o.receiver_name, ''), c.contact_person, 'Do''kon vakili') as final_receiver_name,
                   COALESCE(NULLIF(o.receiver_phone, ''), c.phone, '') as final_receiver_phone,
                   w.name as warehouse_name, r.name as route_name
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            JOIN warehouses w ON o.warehouse_id = w.id
            LEFT JOIN routes r ON o.route_id = r.id
        """
        params = []
        where_clauses = []
        if status_filter == "editing":
            where_clauses.append("o.status = 'Tahrirda'")
        elif status_filter:
            where_clauses.append("o.status = ?")
            params.append(status_filter)
        if route_filter:
            where_clauses.append("o.route_id = ?")
            params.append(route_filter)
        if unassigned_or_route:
            where_clauses.append("(o.route_id IS NULL OR o.route_id = ?)")
            params.append(unassigned_or_route)

        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)

        query += " ORDER BY o.id DESC"
        orders = cursor.execute(query, params).fetchall()
        result = []
        for ord_row in orders:
            o_dict = dict(ord_row)
            items = cursor.execute("""
                SELECT oi.*, p.name as product_name, p.unit
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id = ?
            """, (ord_row["id"],)).fetchall()
            o_dict["items"] = [dict(i) for i in items]
            result.append(o_dict)

        conn.close()
        self.write(json.dumps({"status": "success", "data": result}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            customer_id = int(data["customer_id"])
            warehouse_id = int(data.get("warehouse_id", 1))
            agent_name = data.get("agent_name", "Иргашев А.Х.")
            status = data.get("status", "Tasdiqlandi")
            payment_type = data.get("payment_type", "Naqd")
            ord_num = data.get("order_number") or f"ORD-{datetime.datetime.now().strftime('%Y%m%d-%H%M')}"
            ord_date = data.get("order_date", datetime.date.today().strftime("%Y-%m-%d"))
            route_id = data.get("route_id")
            receiver_name = (data.get("receiver_name") or "").strip()
            receiver_phone = (data.get("receiver_phone") or "").strip()
            items = data.get("items", [])

            is_delivery = bool(data.get("is_delivery", False))
            driver_id = data.get("driver_id")
            driver_name = (data.get("driver_name") or "").strip()
            driver_phone = (data.get("driver_phone") or "").strip()
            latitude = data.get("latitude")
            longitude = data.get("longitude")
            route_name = (data.get("route_name") or "").strip()
            send_telegram = bool(data.get("send_telegram", False))

            # Mijoz (do'kon) ma'lumotlarini tekshiramiz
            cursor.execute("SELECT id, name, phone, address, contact_person, latitude, longitude FROM customers WHERE id = ?", (customer_id,))
            cust_row = cursor.fetchone()
            cust_dict = dict(cust_row) if cust_row else {}
            cust_store_name = cust_dict.get("name", "Do'kon")

            if not receiver_name:
                receiver_name = cust_dict.get("contact_person") or "Do'kon vakili"
            if not receiver_phone:
                receiver_phone = cust_dict.get("phone") or ""

            # Koordinatalar kiritilgan bo'lsa, xaridor jadvaliga yangilaymiz
            if latitude is not None and longitude is not None:
                try:
                    f_lat = float(latitude)
                    f_lon = float(longitude)
                    cursor.execute("""
                        UPDATE customers
                        SET latitude = ?, longitude = ?,
                            contact_person = CASE WHEN ? != '' THEN ? ELSE contact_person END,
                            phone = CASE WHEN ? != '' THEN ? ELSE phone END
                        WHERE id = ?
                    """, (f_lat, f_lon, receiver_name, receiver_name, receiver_phone, receiver_phone, customer_id))
                except (ValueError, TypeError):
                    pass

            auto_route_id = None
            if is_delivery:
                # Marshrut nomini shakllantirish: "<Do'kon> - <Haydovchi>"
                if not route_name:
                    clean_store = cust_store_name.replace('"', '').replace("'", "").strip()
                    store_brand = clean_store.split()[0] if clean_store else "Havas"
                    drv_clean = driver_name.replace('"', '').replace("'", "").strip()
                    drv_parts = drv_clean.split()
                    if len(drv_parts) >= 2 and not drv_parts[1].endswith("."):
                        drv_first = drv_parts[1]
                    elif drv_parts:
                        drv_first = drv_parts[0]
                    else:
                        drv_first = "Alisher"
                    drv_first = drv_first.replace(".", "").strip()
                    route_name = f"{store_brand} - {drv_first}"

                day_names = ["Du", "Se", "Chor", "Pay", "Jum", "Shan", "Yak"]
                now_dt = datetime.datetime.now()
                visit_day = day_names[now_dt.weekday()]

                cursor.execute("""
                    INSERT INTO routes (name, agent_name, visit_day, color, description, driver_id, driver_name, driver_phone, status)
                    VALUES (?, ?, ?, '#2563eb', ?, ?, ?, ?, 'Yangi')
                """, (route_name, agent_name, visit_day, f"Расходная накладная №{ord_num} uchun avto-marshrut", driver_id, driver_name, driver_phone))
                auto_route_id = cursor.lastrowid
                route_id = auto_route_id

                cursor.execute("UPDATE customers SET route_id = ? WHERE id = ?", (auto_route_id, customer_id))

            total_amount = sum(float(i["quantity"]) * float(i["price"]) for i in items)
            paid_amount = total_amount if payment_type == "Naqd" else float(data.get("paid_amount", 0.0))

            cursor.execute("""
                INSERT INTO orders (order_number, order_date, customer_id, warehouse_id, agent_name, status, payment_type, total_amount, paid_amount, notes, route_id, receiver_name, receiver_phone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (ord_num, ord_date, customer_id, warehouse_id, agent_name, status, payment_type, total_amount, paid_amount, data.get("notes", ""), route_id, receiver_name, receiver_phone))
            order_id = cursor.lastrowid

            for item in items:
                p_id = int(item["product_id"])
                qty = float(item["quantity"])
                prc = float(item["price"])
                tot = qty * prc
                cursor.execute("""
                    INSERT INTO order_items (order_id, product_id, quantity, price, total)
                    VALUES (?, ?, ?, ?, ?)
                """, (order_id, p_id, qty, prc, tot))

                # Ombor qoldig'idan ayirish (agar bekor qilinmagan bo'lsa)
                if status != "Bekor qilindi":
                    cursor.execute("""
                        UPDATE stock SET quantity = quantity - ? WHERE product_id = ? AND warehouse_id = ?
                    """, (qty, p_id, warehouse_id))
                    cursor.execute("""
                        INSERT INTO stock_movements (doc_type, doc_id, product_id, warehouse_id, qty_change, notes)
                        VALUES ('Chiqim/Sotuv', ?, ?, ?, ?, ?)
                    """, (order_id, p_id, warehouse_id, -qty, f"Buyurtma №{ord_num}"))

            # Agar nasiya bo'lsa mijoz qarzini oshirish
            if paid_amount < total_amount:
                unpaid = total_amount - paid_amount
                cursor.execute("UPDATE customers SET debt_balance = debt_balance + ? WHERE id = ?", (unpaid, customer_id))

            conn.commit()

            telegram_res = None
            if is_delivery and auto_route_id and send_telegram:
                try:
                    from telegram_service import send_route_dispatch
                    telegram_res = send_route_dispatch(auto_route_id)
                except Exception as te:
                    telegram_res = {"success": False, "error": str(te)}

            if is_delivery and auto_route_id:
                global LATEST_SYSTEM_NOTIFICATION
                LATEST_SYSTEM_NOTIFICATION = {
                    "title": "🚚 Yangi avto-marshrut yaratildi",
                    "message": f"'{route_name}' marshruti yaratildi (Расходная накладная №{ord_num})",
                    "time": datetime.datetime.now().strftime("%H:%M:%S"),
                    "route_id": auto_route_id,
                    "order_id": order_id
                }

            conn.close()
            resp = {
                "status": "success",
                "message": f"Расходная накладная №{ord_num} va '{route_name}' marshruti muvaffaqiyatli yaratildi!" if is_delivery else f"Расходная накладная №{ord_num} saqlandi",
                "id": order_id,
                "route_id": auto_route_id,
                "telegram": telegram_res
            }
            self.write(json.dumps(resp))
        except Exception as e:
            conn.rollback()
            conn.close()
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class OrderUpdateHandler(BaseHandler):
    def put(self, order_id):
        if not self.require_permission("read_write"):
            return
        data = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        updates = []
        params = []

        if "status" in data:
            updates.append("status = ?")
            params.append(data["status"])
        if "route_id" in data:
            updates.append("route_id = ?")
            params.append(data["route_id"])
        if "receiver_name" in data:
            updates.append("receiver_name = ?")
            params.append(data["receiver_name"])
        if "receiver_phone" in data:
            updates.append("receiver_phone = ?")
            params.append(data["receiver_phone"])

        if updates:
            params.append(order_id)
            cursor.execute(f"UPDATE orders SET {', '.join(updates)} WHERE id = ?", tuple(params))
            conn.commit()
        conn.close()
        self.write(json.dumps({"status": "success", "message": "Buyurtma holati yangilandi"}))

# ----------------- Savdo Yo'nalishlari va Mijozlar Lokatsiyasi -----------------
class RoutesHandler(BaseHandler):
    def get(self):
        from database import get_all_routes
        self.write(json.dumps({"status": "success", "data": get_all_routes()}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body()
        name = (body.get("name") or "").strip()
        agent_name = (body.get("agent_name") or "").strip()
        visit_day = (body.get("visit_day") or "").strip()
        color = (body.get("color") or "#2563eb").strip()
        description = (body.get("description") or "").strip()
        driver_id = body.get("driver_id")
        driver_name = (body.get("driver_name") or "").strip()
        driver_phone = (body.get("driver_phone") or "").strip()
        order_ids = body.get("order_ids")
        order_items = body.get("order_items")
        send_telegram = bool(body.get("send_telegram", False))

        if not name:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Yo'nalish nomi kiritilishi shart!"}))
            return

        from database import add_route
        route_id = add_route(name, agent_name, visit_day, color, description,
                             driver_id=driver_id, driver_name=driver_name, driver_phone=driver_phone,
                             order_ids=order_ids, order_items=order_items)

        telegram_res = None
        if send_telegram:
            try:
                from telegram_service import send_route_dispatch
                telegram_res = send_route_dispatch(route_id)
            except Exception as te:
                telegram_res = {"success": False, "error": str(te)}

        self.write(json.dumps({
            "status": "success",
            "message": f"'{name}' yo'nalishi muvaffaqiyatli qo'shildi!",
            "route_id": route_id,
            "telegram": telegram_res
        }))

class SingleRouteHandler(BaseHandler):
    def get(self, route_id_str):
        if not self.require_permission("read_only"):
            return
        route_id = int(route_id_str)
        from database import get_route_with_orders
        r = get_route_with_orders(route_id)
        if r:
            self.write(json.dumps({"status": "success", "data": r}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Yo'nalish topilmadi"}))

    def put(self, route_id_str):
        if not self.require_permission("read_write"):
            return
        route_id = int(route_id_str)
        body = self.get_json_body()
        name = (body.get("name") or "").strip()
        agent_name = (body.get("agent_name") or "").strip()
        visit_day = (body.get("visit_day") or "").strip()
        color = (body.get("color") or "#2563eb").strip()
        description = (body.get("description") or "").strip()
        driver_id = body.get("driver_id")
        driver_name = (body.get("driver_name") or "").strip()
        driver_phone = (body.get("driver_phone") or "").strip()
        order_ids = body.get("order_ids")
        order_items = body.get("order_items")
        send_telegram = bool(body.get("send_telegram", False))

        if not name:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Yo'nalish nomi kiritilishi shart!"}))
            return

        from database import update_route
        success = update_route(route_id, name, agent_name, visit_day, color, description,
                               driver_id=driver_id, driver_name=driver_name, driver_phone=driver_phone,
                               order_ids=order_ids, order_items=order_items)
        if success:
            telegram_res = None
            if send_telegram:
                try:
                    from telegram_service import send_route_dispatch
                    telegram_res = send_route_dispatch(route_id)
                except Exception as te:
                    telegram_res = {"success": False, "error": str(te)}
            self.write(json.dumps({
                "status": "success",
                "message": "Yo'nalish ma'lumotlari yangilandi!",
                "telegram": telegram_res
            }))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Yo'nalish topilmadi"}))

    def delete(self, route_id_str):
        if not self.require_permission("read_write"):
            return
        route_id = int(route_id_str)
        from database import delete_route
        success = delete_route(route_id)
        if success:
            self.write(json.dumps({"status": "success", "message": "Yo'nalish o'chirildi!"}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Yo'nalish topilmadi"}))

class RouteStatusHandler(BaseHandler):
    def post(self, route_id_str):
        if not self.require_permission("read_write"):
            return
        route_id = int(route_id_str)
        body = self.get_json_body()
        status = (body.get("status") or "").strip()
        comment = (body.get("comment") or "").strip()

        if not status:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Holat ko'rsatilmadi"}))
            return

        from database import update_route_status, get_route_with_orders
        r_info = get_route_with_orders(route_id)
        if not r_info:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Marshrut topilmadi"}))
            return

        update_route_status(route_id, status, comment=comment)

        # Log yozish
        conn = get_db_connection()
        conn.execute("""
            INSERT INTO c1_logs (operation, status, details)
            VALUES ('Marshrut Holati', ?, ?)
        """, (status, f"Marshrut '{r_info.get('name')}' holati '{status}' ga o'zgartirildi. Izoh: {comment or 'Mavjud emas'}."))
        conn.commit()
        conn.close()

        bump_sync_version()
        self.write(json.dumps({
            "status": "success",
            "message": "Marshrut holati va izohi muvaffaqiyatli saqlandi!"
        }))

# ----------------- Telegram Bot Xizmati API Handlerlari -----------------
class RouteTelegramDispatchHandler(BaseHandler):
    def post(self, route_id_str):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body() if self.request.body else {}
        chat_id = body.get("chat_id")
        route_id = int(route_id_str)
        try:
            from telegram_service import send_route_dispatch
            res = send_route_dispatch(route_id, chat_id=chat_id)
            if res.get("success"):
                self.write(json.dumps({"status": "success", **res}))
            else:
                self.write(json.dumps({"status": "error", **res}))
        except Exception as e:
            self.set_status(500)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class TelegramSettingsHandler(BaseHandler):
    def get(self):
        from database import get_telegram_settings
        self.write(json.dumps({"status": "success", "data": get_telegram_settings()}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body()
        from database import save_telegram_settings
        save_telegram_settings(body)
        self.write(json.dumps({"status": "success", "message": "Telegram sozlamalari muvaffaqiyatli saqlandi!"}))

class TelegramTestHandler(BaseHandler):
    def post(self):
        body = self.get_json_body() if self.request.body else {}
        bot_token = body.get("bot_token")
        chat_id = body.get("chat_id")
        try:
            from telegram_service import test_telegram_connection
            res = test_telegram_connection(bot_token=bot_token, chat_id=chat_id)
            self.write(json.dumps(res))
        except Exception as e:
            self.set_status(500)
            self.write(json.dumps({"success": False, "error": str(e)}))

class TelegramAutoDetectChatHandler(BaseHandler):
    def post(self):
        body = self.get_json_body() if self.request.body else {}
        bot_token = body.get("bot_token")
        try:
            from telegram_service import auto_detect_chat_id
            res = auto_detect_chat_id(bot_token=bot_token)
            self.write(json.dumps(res))
        except Exception as e:
            self.set_status(500)
            self.write(json.dumps({"success": False, "error": str(e)}))

class CustomersHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        rows = cursor.execute("SELECT * FROM customers ORDER BY route_id, visit_order, name").fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body()
        name = (body.get("name") or "").strip()
        phone = (body.get("phone") or "").strip()
        address = (body.get("address") or "").strip()
        route_id = body.get("route_id")
        if route_id:
            try:
                route_id = int(route_id)
            except Exception:
                route_id = None
        latitude = float(body.get("latitude", 41.311081))
        longitude = float(body.get("longitude", 69.240562))
        debt_balance = float(body.get("debt_balance", 0.0))
        inn = (body.get("inn") or "").strip()
        visit_order = int(body.get("visit_order", 1))

        if not name:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": "Do'kon/Mijoz nomi kiritilishi shart!"}))
            return

        from database import add_customer
        cid = add_customer(name, phone, address, route_id, latitude, longitude, debt_balance, inn, visit_order)
        self.write(json.dumps({
            "status": "success",
            "message": f"'{name}' savdo nuqtasi muvaffaqiyatli qo'shildi!",
            "customer_id": cid
        }))

class SingleCustomerHandler(BaseHandler):
    def put(self, customer_id_str):
        if not self.require_permission("read_write"):
            return
        customer_id = int(customer_id_str)
        body = self.get_json_body()
        name = body.get("name")
        phone = body.get("phone")
        address = body.get("address")
        inn = body.get("inn")
        latitude = float(body["latitude"]) if "latitude" in body and body["latitude"] is not None else None
        longitude = float(body["longitude"]) if "longitude" in body and body["longitude"] is not None else None
        debt_balance = float(body["debt_balance"]) if "debt_balance" in body and body["debt_balance"] is not None else None
        route_id = body.get("route_id")
        if route_id is not None:
            try:
                route_id = int(route_id)
            except Exception:
                route_id = None
        visit_order = body.get("visit_order")
        if visit_order is not None:
            visit_order = int(visit_order)

        from database import update_customer
        success = update_customer(
            customer_id=customer_id,
            name=name,
            phone=phone,
            address=address,
            route_id=route_id,
            latitude=latitude,
            longitude=longitude,
            debt_balance=debt_balance,
            inn=inn,
            visit_order=visit_order
        )
        if success:
            self.write(json.dumps({"status": "success", "message": "Buyurtmachi ma'lumotlari muvaffaqiyatli yangilandi!"}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Buyurtmachi topilmadi"}))

    def delete(self, customer_id_str):
        if not self.require_permission("read_write"):
            return
        user = self.get_current_user()
        if user and user.get("role") != "admin":
            self.set_status(403)
            self.write(json.dumps({"status": "error", "message": "Faqat Administrator mijozni o'chira oladi!"}))
            return
        customer_id = int(customer_id_str)
        from database import delete_customer
        success = delete_customer(customer_id)
        if success:
            self.write(json.dumps({"status": "success", "message": "Mijoz o'chirildi!"}))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": "Mijoz topilmadi"}))

# ----------------- Realizatsiya hisoboti (Отчет по реализации) -----------------
class RealizationReportHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            SELECT p.id as product_id, p.name as product_name, p.category, p.unit, p.cost_price,
                   SUM(oi.quantity) as sold_quantity,
                   SUM(oi.total) as total_sales_amount,
                   SUM(oi.quantity * p.cost_price) as total_cost_amount,
                   (SUM(oi.total) - SUM(oi.quantity * p.cost_price)) as gross_profit
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            JOIN products p ON oi.product_id = p.id
            WHERE o.status != 'Bekor qilindi'
            GROUP BY p.id
            ORDER BY total_sales_amount DESC
        """
        rows = cursor.execute(query).fetchall()
        conn.close()
        self.write(json.dumps({"status": "success", "data": [dict(r) for r in rows]}))

# ----------------- 1C Integratsiyasi (МД_Выгрузка в 1с) -----------------
class C1ExportOrdersHandler(BaseHandler):
    def post(self):
        if not self.require_permission("read_write"):
            return
        try:
            filepath = C1ExchangeService.export_orders_to_commerceml()
            filename = os.path.basename(filepath)
            self.write(json.dumps({
                "status": "success",
                "message": "Buyurtmalar 1C CommerceML XML formatiga muvaffaqiyatli chiqarildi",
                "file_name": filename,
                "download_url": f"/exports/{filename}"
            }))
        except Exception as e:
            self.set_status(500)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class C1ExportSuppliersHandler(BaseHandler):
    def post(self):
        if not self.require_permission("read_write"):
            return
        try:
            filepath = C1ExchangeService.export_supplier_invoices_and_debts_to_commerceml()
            filename = os.path.basename(filepath)
            self.write(json.dumps({
                "status": "success",
                "message": "Ta'minlovchilar kirim hujjati va qarzdorliklari 1C XML formatiga chiqarildi",
                "file_name": filename,
                "download_url": f"/exports/{filename}"
            }))
        except Exception as e:
            self.set_status(500)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class C1ImportXmlHandler(BaseHandler):
    def post(self):
        if not self.require_permission("read_write"):
            return
        try:
            # Fayl yuklangan bo'lsa yoki raw XML body yuborilgan bo'lsa
            if "file" in self.request.files:
                file_info = self.request.files["file"][0]
                xml_content = file_info["body"].decode("utf-8")
            else:
                data = self.get_json_body()
                xml_content = data.get("xml_content", "")

            if not xml_content:
                raise ValueError("XML ma'lumoti topilmadi")

            stats = C1ExchangeService.import_from_commerceml_xml(xml_content)
            self.write(json.dumps({
                "status": "success",
                "message": f"1C dan ma'lumotlar muvaffaqiyatli yangilandi: {stats['products_updated']} ta tovar, {stats['stock_updated']} ta qoldiq, {stats['debts_updated']} ta ta'minlovchi qarzi",
                "stats": stats
            }))
        except Exception as e:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

class C1ExportExcelStockHandler(BaseHandler):
    def get(self):
        csv_data = C1ExchangeService.generate_excel_csv_catalog_and_stock()
        self.set_header("Content-Type", "text/csv; charset=UTF-8")
        self.set_header("Content-Disposition", "attachment; filename=1c_ombor_qoldiqlari.csv")
        self.write(csv_data.encode("utf-8-sig")) # Excel UTF-8 BOM bilan ochilishi uchun

class C1ExportExcelDebtsHandler(BaseHandler):
    def get(self):
        csv_data = C1ExchangeService.generate_excel_csv_supplier_debts()
        self.set_header("Content-Type", "text/csv; charset=UTF-8")
        self.set_header("Content-Disposition", "attachment; filename=1c_taminlovchilar_qarzdorligi.csv")
        self.write(csv_data.encode("utf-8-sig"))

class C1LogsHandler(BaseHandler):
    def get(self):
        try:
            limit = int(self.get_argument("limit", 100))
        except (ValueError, TypeError):
            limit = 100
        status_filter = self.get_argument("status", None)
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if status_filter and status_filter != "all":
            logs = cursor.execute("SELECT * FROM c1_logs WHERE status = ? ORDER BY id DESC LIMIT ?", (status_filter, limit)).fetchall()
        else:
            logs = cursor.execute("SELECT * FROM c1_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            
        total_count = cursor.execute("SELECT COUNT(*) FROM c1_logs").fetchone()[0]
        success_count = cursor.execute("SELECT COUNT(*) FROM c1_logs WHERE status = 'Muvaffaqiyatli'").fetchone()[0]
        error_count = cursor.execute("SELECT COUNT(*) FROM c1_logs WHERE status = 'Xatolik'").fetchone()[0]
        conn.close()
        
        self.write(json.dumps({
            "status": "success", 
            "data": [dict(l) for l in logs],
            "stats": {
                "total": total_count,
                "success": success_count,
                "error": error_count
            }
        }))

    def delete(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            DELETE FROM c1_logs WHERE id NOT IN (
                SELECT id FROM c1_logs ORDER BY id DESC LIMIT 100
            )
        """)
        conn.commit()
        conn.close()
        self.write(json.dumps({"status": "success", "message": "Eski loglar tozalandi, so'nggi 100 ta log saqlandi."}))

# ----------------- Avtomatik 1C Sinxronizatsiya (Auto-Sync) -----------------
def get_relative_time_uz(timestamp_str):
    if not timestamp_str or timestamp_str in ("Hali bajarilmagan", "None", ""):
        return "Hali sinxronlanmagan"
    try:
        dt = datetime.datetime.fromisoformat(str(timestamp_str).replace(" ", "T"))
        now = datetime.datetime.now()
        diff = (now - dt).total_seconds()
        if diff < 60:
            return "Hozirgina (Ayni damda yangi)"
        mins = int(diff // 60)
        if mins < 60:
            return f"{mins} daqiqa oldin"
        hours = int(mins // 60)
        if hours < 24 and dt.date() == now.date():
            return f"Bugun {dt.strftime('%H:%M')} ({hours} soat oldin)"
        elif hours < 48:
            return f"Kecha {dt.strftime('%H:%M')}"
        else:
            days = int(hours // 24)
            return f"{days} kun oldin ({dt.strftime('%d.%m.%Y %H:%M')})"
    except Exception:
        return str(timestamp_str)

AUTO_SYNC_STATE = {
    "enabled": True,
    "interval_sec": 30, # Har 30 soniyada avtomatik tekshirish
    "last_sync": None,
    "last_result": None,
    "in_progress": False,
    "is_online": None,
    "last_ping_ms": None,
    "last_successful_sync": None,
    "last_sync_details": None
}

def _run_auto_sync_job():
    if AUTO_SYNC_STATE.get("in_progress"):
        return
    AUTO_SYNC_STATE["in_progress"] = True
    try:
        settings = get_c1_settings()
        active_enabled = settings.get("c1_enabled") == "1" and bool(settings.get("c1_server_url"))

        # 1. Standart faylli almashinuv (CommerceML Hotfolder).
        # Active rejim yoqilgan bo'lsa, buyurtmalar HTTP orqali yuboriladi, shuning uchun
        # bu yerda ularni XML ga chiqarib "eksport qilindi" deb belgilamaymiz.
        res = C1ExchangeService.perform_auto_sync(export_orders=not active_enabled)
        AUTO_SYNC_STATE["last_sync"] = res["timestamp"]
        AUTO_SYNC_STATE["last_result"] = res

        # 2. Active 1C Client rejimi (agar yoqilgan va server URL belgilangan bo'lsa)
        if active_enabled:
            try:
                active_res = C1ActiveClient.sync_all()
                AUTO_SYNC_STATE["last_active_sync"] = active_res
                ping_res = active_res.get("results", {}).get("ping", {})
                is_on = bool(active_res.get("success") or ping_res.get("success"))
                AUTO_SYNC_STATE["is_online"] = is_on
                AUTO_SYNC_STATE["last_ping_ms"] = ping_res.get("elapsed_ms")
                if active_res.get("success") or is_on:
                    AUTO_SYNC_STATE["last_successful_sync"] = active_res.get("timestamp") or res["timestamp"]
                    AUTO_SYNC_STATE["last_sync_details"] = active_res.get("summary")
            except Exception as act_err:
                AUTO_SYNC_STATE["is_online"] = False
                print("Active 1C Client sinxronizatsiya xatosi:", act_err)
    except Exception as e:
        print("Auto-sync xatosi:", e)
    finally:
        AUTO_SYNC_STATE["in_progress"] = False

def auto_sync_worker():
    if not AUTO_SYNC_STATE["enabled"]:
        return
    try:
        tornado.ioloop.IOLoop.current().run_in_executor(None, _run_auto_sync_job)
    except Exception as e:
        print("Auto-sync executor ishga tushirishda xato:", e)

class AutoSyncStatusHandler(BaseHandler):
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        pending = cursor.execute("SELECT COUNT(*) FROM orders WHERE is_exported_to_1c = 0").fetchone()[0]

        # Eng oxirgi muvaffaqiyatli sinxronizatsiya logi
        last_success_log = cursor.execute("""
            SELECT datetime(timestamp, 'localtime') as timestamp, operation, details 
            FROM c1_logs 
            WHERE status = 'Muvaffaqiyatli' AND (operation LIKE '%Sinxronizatsiya%' OR operation LIKE '%qoldiq%' OR operation LIKE '%1C%')
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        # Eng oxirgi ping logi
        last_ping_log = cursor.execute("""
            SELECT datetime(timestamp, 'localtime') as timestamp, status, details 
            FROM c1_logs 
            WHERE operation LIKE '%Ping%' OR operation LIKE '%1C Ulanish%'
            ORDER BY id DESC LIMIT 1
        """).fetchone()

        conn.close()

        settings = get_c1_settings()
        is_online = AUTO_SYNC_STATE.get("is_online")
        if is_online is None and last_ping_log:
            is_online = (last_ping_log["status"] == "Muvaffaqiyatli")

        last_sync_ts = AUTO_SYNC_STATE.get("last_successful_sync")
        last_details = AUTO_SYNC_STATE.get("last_sync_details")
        if not last_sync_ts and last_success_log:
            last_sync_ts = last_success_log["timestamp"]
            last_details = last_success_log["details"]

        relative_time = get_relative_time_uz(last_sync_ts)

        self.write(json.dumps({
            "status": "success",
            "data": {
                "enabled": AUTO_SYNC_STATE["enabled"],
                "in_progress": AUTO_SYNC_STATE.get("in_progress", False),
                "is_online": bool(is_online),
                "ping_ms": AUTO_SYNC_STATE.get("last_ping_ms"),
                "interval_sec": AUTO_SYNC_STATE["interval_sec"],
                "last_sync": last_sync_ts or "Hali bajarilmagan",
                "last_sync_relative": relative_time,
                "last_sync_details": last_details or "1C bilan sinxronlash ma'lumoti",
                "pending_orders": pending,
                "server_url": settings.get("c1_server_url", ""),
                "server_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        }))

class AutoSyncToggleHandler(BaseHandler):
    def post(self):
        data = self.get_json_body()
        if "enabled" in data:
            AUTO_SYNC_STATE["enabled"] = bool(data["enabled"])
        if "interval_sec" in data:
            AUTO_SYNC_STATE["interval_sec"] = int(data["interval_sec"])
        self.write(json.dumps({"status": "success", "data": AUTO_SYNC_STATE}))

class AutoSyncTriggerHandler(BaseHandler):
    def post(self):
        if not self.require_permission("read_write"):
            return
        settings = get_c1_settings()
        active_enabled = settings.get("c1_enabled") == "1" and bool(settings.get("c1_server_url"))
        res = C1ExchangeService.perform_auto_sync(export_orders=not active_enabled)
        AUTO_SYNC_STATE["last_sync"] = res["timestamp"]
        AUTO_SYNC_STATE["last_result"] = res
        self.write(json.dumps({
            "status": "success",
            "message": "Avtomatik sinxronizatsiya muvaffaqiyatli bajarildi!",
            "result": res
        }))

# 1C Webhook / REST API: 1C HTTP-servisi to'g'ridan-to'g'ri bog'lanishi uchun
class C1WebhookBaseHandler(BaseHandler):
    """
    1C webhook so'rovlari uchun API kalit tekshiruvi.
    Kalit "X-API-Key" sarlavhasida yoki "?api_key=" parametrida yuboriladi
    (qiymati: 1C sozlamalaridagi c1_webhook_token). Tizimga kirgan read_write foydalanuvchiga ham ruxsat.
    """
    def prepare(self):
        if self.request.method == "OPTIONS":
            return
        import hmac
        supplied = self.request.headers.get("X-API-Key") or self.get_query_argument("api_key", "")
        if supplied and hmac.compare_digest(supplied, get_c1_webhook_token()):
            return
        user = self.get_current_user()
        if user and user.get("permission") == "read_write":
            return
        self.set_status(401)
        self.finish(json.dumps({"status": "error", "message": "1C webhook API kaliti noto'g'ri yoki yuborilmagan (X-API-Key)"}))

class C1WebhookOrdersHandler(C1WebhookBaseHandler):
    """1C serveri buyurtmalarni HTTP GET orqali avtomat tortib olishi uchun"""
    def get(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        pending = cursor.execute("""
            SELECT o.*, c.name as customer_name, c.inn as customer_inn, w.name as warehouse_name
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            JOIN warehouses w ON o.warehouse_id = w.id
            WHERE o.is_exported_to_1c = 0
        """).fetchall()

        orders_list = []
        for p in pending:
            p_dict = dict(p)
            items = cursor.execute("""
                SELECT oi.*, pr.name as product_name, pr.barcode, pr.code_1c
                FROM order_items oi
                JOIN products pr ON oi.product_id = pr.id
                WHERE oi.order_id = ?
            """, (p_dict["id"],)).fetchall()
            p_dict["items"] = [dict(i) for i in items]
            orders_list.append(p_dict)

        # 1C ga berilgach, eksport qilindi deb belgilash
        if orders_list:
            ids = [o["id"] for o in orders_list]
            placeholders = ",".join(["?"] * len(ids))
            cursor.execute(f"UPDATE orders SET is_exported_to_1c = 1 WHERE id IN ({placeholders})", ids)
            conn.commit()

        conn.close()
        self.write(json.dumps({
            "status": "success",
            "count": len(orders_list),
            "data": orders_list
        }))

class C1WebhookPushStockDebtsHandler(C1WebhookBaseHandler):
    """1C serveri qoldiqlar va qarzdorlikni HTTP POST orqali yuborishi uchun"""
    def post(self):
        body = self.get_json_body()
        conn = get_db_connection()
        cursor = conn.cursor()
        stats = {"stock_updated": 0, "debts_updated": 0}

        try:
            # 1. Qoldiqlarni yangilash
            if "stock" in body and isinstance(body["stock"], list):
                for item in body["stock"]:
                    code_1c = item.get("product_code_1c")
                    qty = float(item.get("quantity", 0))
                    wh_code = item.get("warehouse_code_1c", "WH-001")

                    p = cursor.execute("SELECT id FROM products WHERE code_1c = ?", (code_1c,)).fetchone()
                    w = cursor.execute("SELECT id FROM warehouses WHERE code_1c = ?", (wh_code,)).fetchone()
                    if p and w:
                        cursor.execute("""
                            INSERT INTO stock (product_id, warehouse_id, quantity) VALUES (?, ?, ?)
                            ON CONFLICT(product_id, warehouse_id) DO UPDATE SET quantity = ?
                        """, (p[0], w[0], qty, qty))
                        stats["stock_updated"] += 1

            # 2. Qarzdorlikni yangilash
            if "supplier_debts" in body and isinstance(body["supplier_debts"], list):
                for debt in body["supplier_debts"]:
                    s_code = debt.get("supplier_code_1c")
                    amt = float(debt.get("debt", 0))
                    cursor.execute("UPDATE suppliers SET current_debt = ? WHERE code_1c = ?", (amt, s_code))
                    stats["debts_updated"] += cursor.rowcount

            conn.commit()
            conn.close()

            # Log yozish
            try:
                conn = get_db_connection()
                conn.execute("""
                    INSERT INTO c1_logs (operation, status, details, file_path)
                    VALUES ('1C Webhook Push (Avtomat)', 'Muvaffaqiyatli', ?, '')
                """, (f"1C dan qoldiqlar: {stats['stock_updated']} ta, qarzlar: {stats['debts_updated']} ta yangilandi",))
                conn.commit()
                conn.close()
            except Exception:
                pass

            self.write(json.dumps({"status": "success", "message": "Ma'lumotlar qabul qilindi", "stats": stats}))
        except Exception as e:
            self.set_status(400)
            self.write(json.dumps({"status": "error", "message": str(e)}))

# ----------------- Active 1C Client API Handlers -----------------
class C1SettingsHandler(BaseHandler):
    def _public_settings(self):
        # Parol hech qachon javobda qaytarilmaydi; webhook kaliti faqat read_write foydalanuvchiga ko'rsatiladi
        settings = get_c1_settings()
        settings["c1_password_set"] = bool(settings.get("c1_password"))
        settings["c1_password"] = ""
        user = self.get_current_user()
        if user and user.get("permission") == "read_write":
            settings["c1_webhook_token"] = get_c1_webhook_token()
        else:
            settings.pop("c1_webhook_token", None)
        return settings

    def get(self):
        self.write(json.dumps({"status": "success", "data": self._public_settings()}))

    def post(self):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body()
        # Bo'sh parol yuborilsa, mavjud parol saqlanib qoladi; webhook kaliti bu yerda o'zgartirilmaydi
        if not body.get("c1_password"):
            body.pop("c1_password", None)
        body.pop("c1_webhook_token", None)
        body.pop("c1_password_set", None)
        save_c1_settings(body)
        self.write(json.dumps({
            "status": "success",
            "message": "1C ulanish sozlamalari muvaffaqiyatli saqlandi!",
            "data": self._public_settings()
        }))

class C1ClientPingHandler(BaseHandler):
    async def post(self):
        res = await tornado.ioloop.IOLoop.current().run_in_executor(None, C1ActiveClient.ping)
        AUTO_SYNC_STATE["is_online"] = bool(res.get("success"))
        AUTO_SYNC_STATE["last_ping_ms"] = res.get("elapsed_ms")
        self.write(json.dumps({
            "status": "success" if res.get("success") else "error",
            "result": res
        }))

class C1ClientPullStockHandler(BaseHandler):
    async def post(self):
        if not self.require_permission("read_write"):
            return
        res = await tornado.ioloop.IOLoop.current().run_in_executor(None, C1ActiveClient.pull_stock_and_prices)
        if res.get("success"):
            AUTO_SYNC_STATE["is_online"] = True
            AUTO_SYNC_STATE["last_successful_sync"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.write(json.dumps({
            "status": "success" if res.get("success") else "error",
            "result": res
        }))

class C1ClientPullDebtsHandler(BaseHandler):
    async def post(self):
        if not self.require_permission("read_write"):
            return
        res = await tornado.ioloop.IOLoop.current().run_in_executor(None, C1ActiveClient.pull_supplier_debts)
        if res.get("success"):
            AUTO_SYNC_STATE["is_online"] = True
            AUTO_SYNC_STATE["last_successful_sync"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.write(json.dumps({
            "status": "success" if res.get("success") else "error",
            "result": res
        }))

class C1ClientPushOrdersHandler(BaseHandler):
    async def post(self):
        if not self.require_permission("read_write"):
            return
        body = self.get_json_body()
        order_ids = body.get("order_ids")
        res = await tornado.ioloop.IOLoop.current().run_in_executor(None, C1ActiveClient.push_orders, order_ids)
        if res.get("success"):
            AUTO_SYNC_STATE["is_online"] = True
            AUTO_SYNC_STATE["last_successful_sync"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.write(json.dumps({
            "status": "success" if res.get("success") else "error",
            "result": res
        }))

class C1ClientSyncAllHandler(BaseHandler):
    async def post(self):
        if not self.require_permission("read_write"):
            return
        res = await tornado.ioloop.IOLoop.current().run_in_executor(None, C1ActiveClient.sync_all)
        ping_success = res.get("results", {}).get("ping", {}).get("success", False)
        is_on = bool(res.get("success") or ping_success)
        AUTO_SYNC_STATE["is_online"] = is_on
        AUTO_SYNC_STATE["last_ping_ms"] = res.get("results", {}).get("ping", {}).get("elapsed_ms")
        if res.get("success") or is_on:
            AUTO_SYNC_STATE["last_successful_sync"] = res.get("timestamp") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            AUTO_SYNC_STATE["last_sync_details"] = res.get("summary")
        self.write(json.dumps({
            "status": "success" if res.get("success") else "error",
            "result": res
        }))

# ----------------- Built-in Mock 1C Server (Sinov va Offline Rejim uchun) -----------------
class Mock1CServerHandler(BaseHandler):
    """
    1C:Korxona serveri o'rnatilmagan yoki test paytida foydalanish uchun o'rnatilgan Mock 1C HTTP-servisi.
    Haqiqiy 1C:Enterprise REST/HTTP-service javob formatlarini to'liq simulyatsiya qiladi.
    """
    def get(self, path):
        path = (path or "").strip().rstrip("/")
        if path == "ping":
            self.write(json.dumps({
                "status": "ok",
                "service": "1C:Enterprise Mock HTTP Service",
                "version": "8.3.24.1667",
                "configuration": "1C:Trade Management (УТ) 11.5",
                "timestamp": datetime.datetime.now().isoformat()
            }))
        elif path == "stock":
            self.write(json.dumps({
                "status": "success",
                "source": "1C:Mock Enterprise",
                "timestamp": datetime.datetime.now().isoformat(),
                "products": [
                    {
                        "code_1c": "1C-PRD-001",
                        "name": "Mol go'shti lahm (1C)",
                        "category": "Mol go'shti",
                        "unit": "kg",
                        "barcode": "478001001001",
                        "sale_price": 98000.0,
                        "cost_price": 84000.0,
                        "stocks": [
                            {"warehouse_id": 1, "warehouse_name": "Asosiy go'sht ombori", "quantity": 185.5},
                            {"warehouse_id": 2, "warehouse_name": "Muzlatgich omborxona", "quantity": 420.0}
                        ]
                    },
                    {
                        "code_1c": "1C-PRD-002",
                        "name": "Qo'y go'shti to'shi (1C)",
                        "category": "Qo'y go'shti",
                        "unit": "kg",
                        "barcode": "478001001002",
                        "sale_price": 105000.0,
                        "cost_price": 92000.0,
                        "stocks": [
                            {"warehouse_id": 1, "warehouse_name": "Asosiy go'sht ombori", "quantity": 78.0}
                        ]
                    },
                    {
                        "code_1c": "1C-PRD-003",
                        "name": "Mol qiyma a'lo nav (1C)",
                        "category": "Yarim fabrikatlar",
                        "unit": "kg",
                        "barcode": "478001001003",
                        "sale_price": 92000.0,
                        "cost_price": 79000.0,
                        "stocks": [
                            {"warehouse_id": 1, "warehouse_name": "Asosiy go'sht ombori", "quantity": 210.0}
                        ]
                    },
                    {
                        "code_1c": "1C-PRD-004",
                        "name": "Pishirilgan kolbasa 'Doktorskaya' (1C)",
                        "category": "Kolbasa mahsulotlari",
                        "unit": "dona",
                        "barcode": "478001001004",
                        "sale_price": 45000.0,
                        "cost_price": 36000.0,
                        "stocks": [
                            {"warehouse_id": 1, "warehouse_name": "Asosiy go'sht ombori", "quantity": 350.0}
                        ]
                    }
                ]
            }))
        elif path == "debts":
            self.write(json.dumps({
                "status": "success",
                "source": "1C:Mock Enterprise",
                "timestamp": datetime.datetime.now().isoformat(),
                "suppliers": [
                    {
                        "code_1c": "SUP-1C-01",
                        "inn": "301234567",
                        "name": "Agro Go'sht Ta'minot MCHJ",
                        "current_debt": 48500000.0,
                        "phone": "+998901234567"
                    },
                    {
                        "code_1c": "SUP-1C-02",
                        "inn": "309876543",
                        "name": "Chorva Naslchilik Fermasi",
                        "current_debt": 23000000.0,
                        "phone": "+998939876543"
                    },
                    {
                        "code_1c": "SUP-1C-03",
                        "inn": "304445566",
                        "name": "Baraka Chorvachilik XK",
                        "current_debt": 15200000.0,
                        "phone": "+998971112233"
                    }
                ]
            }))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": f"Noma'lum Mock 1C endpoint: /{path}"}))

    def post(self, path):
        path = (path or "").strip().rstrip("/")
        if path == "orders":
            body = self.get_json_body()
            orders = body.get("orders", [])
            processed = []
            for idx, o in enumerate(orders):
                ord_id = o.get("id") or idx + 1
                processed.append({
                    "erp_order_id": ord_id,
                    "c1_doc_number": f"1C-ZAKAZ-2026-{ord_id:04d}",
                    "status": "accepted"
                })
            self.write(json.dumps({
                "status": "success",
                "service": "1C:Enterprise Mock HTTP Service",
                "message": f"1C tizimiga {len(orders)} ta buyurtma muvaffaqiyatli qabul qilindi",
                "processed_orders": processed,
                "timestamp": datetime.datetime.now().isoformat()
            }))
        else:
            self.set_status(404)
            self.write(json.dumps({"status": "error", "message": f"Noma'lum Mock 1C POST endpoint: /{path}"}))

class SystemSyncStatusHandler(BaseHandler):
    def get(self):
        global LATEST_SYSTEM_NOTIFICATION
        try:
            conn = get_db_connection()
            routes_count = conn.execute("SELECT COUNT(*) FROM routes").fetchone()[0]
            orders_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            products_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            c1_logs_count = conn.execute("SELECT COUNT(*) FROM c1_logs").fetchone()[0]
            last_order_row = conn.execute("SELECT COALESCE(MAX(id), 0), COALESCE(MAX(order_number), '') FROM orders").fetchone()
            conn.close()

            self.write(json.dumps({
                "status": "success",
                "sync_version": GLOBAL_SYNC_VERSION,
                "server_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "latest_notification": LATEST_SYSTEM_NOTIFICATION,
                "stats": {
                    "routes_count": routes_count,
                    "orders_count": orders_count,
                    "products_count": products_count,
                    "c1_logs_count": c1_logs_count,
                    "last_order_id": last_order_row[0],
                    "last_order_num": last_order_row[1]
                }
            }))
        except Exception as e:
            self.write(json.dumps({
                "status": "error",
                "sync_version": GLOBAL_SYNC_VERSION,
                "message": str(e)
            }))

async def telegram_poll_worker():
    global LATEST_SYSTEM_NOTIFICATION
    try:
        from telegram_service import process_telegram_updates
        notifs = await tornado.ioloop.IOLoop.current().run_in_executor(None, process_telegram_updates)
        if notifs:
            for n in notifs:
                LATEST_SYSTEM_NOTIFICATION = n
            bump_sync_version()
            print(f"[TelegramWorker] Yangi habarnoma: {notifs[-1]['message']}")
    except Exception as e:
        pass

def make_app():
    init_db()
    try:
        from seed_data import seed
        seed(force=False)
    except Exception as e:
        print("Auto-seed xabari:", e)
    return tornado.web.Application([
        # Jonli Sinxronizatsiya va Tizim statusi
        (r"/api/system/sync-status", SystemSyncStatusHandler),

        # Auth & Foydalanuvchilar
        (r"/api/auth/login", AuthLoginHandler),
        (r"/api/auth/logout", AuthLogoutHandler),
        (r"/api/auth/me", AuthMeHandler),
        (r"/api/users/change-password", ChangePasswordHandler),
        (r"/api/users", UsersHandler),
        (r"/api/users/([0-9]+)", SingleUserHandler),

        (r"/api/dashboard", DashboardHandler),
        (r"/api/products", ProductsHandler),
        (r"/api/products/([0-9]+)", SingleProductHandler),
        (r"/api/warehouses", WarehousesHandler),
        (r"/api/stock", StockHandler),
        (r"/api/suppliers", SuppliersHandler),
        (r"/api/suppliers/([0-9]+)/statement", SupplierStatementHandler),
        (r"/api/suppliers/invoices", SupplierInvoicesHandler),
        (r"/api/suppliers/payments", SupplierPaymentsHandler),
        (r"/api/orders", OrdersHandler),
        (r"/api/orders/([0-9]+)", OrderUpdateHandler),
        (r"/api/routes", RoutesHandler),
        (r"/api/routes/([0-9]+)", SingleRouteHandler),
        (r"/api/routes/([0-9]+)/status", RouteStatusHandler),
        (r"/api/routes/([0-9]+)/send-telegram", RouteTelegramDispatchHandler),
        (r"/api/customers", CustomersHandler),
        (r"/api/customers/([0-9]+)", SingleCustomerHandler),
        (r"/api/reports/realization", RealizationReportHandler),
        (r"/api/1c/export/orders", C1ExportOrdersHandler),
        (r"/api/1c/export/suppliers", C1ExportSuppliersHandler),
        (r"/api/1c/import/xml", C1ImportXmlHandler),
        (r"/api/1c/export/excel/stock", C1ExportExcelStockHandler),
        (r"/api/1c/export/excel/debts", C1ExportExcelDebtsHandler),
        (r"/api/1c/logs", C1LogsHandler),

        # Telegram Bot Sozlamalari va Sinov API lari
        (r"/api/telegram/settings", TelegramSettingsHandler),
        (r"/api/telegram/test", TelegramTestHandler),
        (r"/api/telegram/auto-detect", TelegramAutoDetectChatHandler),

        # Avtomatik sinxronizatsiya API lari
        (r"/api/1c/auto-sync/status", AutoSyncStatusHandler),
        (r"/api/1c/auto-sync/toggle", AutoSyncToggleHandler),
        (r"/api/1c/auto-sync/trigger", AutoSyncTriggerHandler),
        (r"/api/1c/webhook/pending-orders", C1WebhookOrdersHandler),
        (r"/api/1c/webhook/push-stock-and-debts", C1WebhookPushStockDebtsHandler),

        # Active 1C Client va Mock Server API lari
        (r"/api/1c/settings", C1SettingsHandler),
        (r"/api/1c/client/ping", C1ClientPingHandler),
        (r"/api/1c/client/pull-stock", C1ClientPullStockHandler),
        (r"/api/1c/client/pull-debts", C1ClientPullDebtsHandler),
        (r"/api/1c/client/push-orders", C1ClientPushOrdersHandler),
        (r"/api/1c/client/sync-all", C1ClientSyncAllHandler),
        (r"/api/mock-1c/(.*)", Mock1CServerHandler),

        # Statik fayllar, Eksport va Dastur yuklab olish papkalari
        (r"/downloads/(.*)", tornado.web.StaticFileHandler, {"path": DIST_DIR}),
        (r"/exports/(.*)", tornado.web.StaticFileHandler, {"path": EXPORTS_DIR}),
        (r"/(.*)", NoCacheStaticFileHandler, {"path": FRONTEND_DIR, "default_filename": "index.html"}),
    ])

if __name__ == "__main__":
    import argparse
    default_port = int(os.environ.get("PORT", 8080))
    parser = argparse.ArgumentParser(description="PROMEAT ERP Server")
    parser.add_argument("--port", type=int, default=default_port, help="Port to listen on")
    args = parser.parse_args()

    app = make_app()
    candidate_ports = [args.port, 8000, 8081, 8082, 8085]
    bound_port = None
    for p in candidate_ports:
        try:
            app.listen(p, address="0.0.0.0")
            bound_port = p
            print(f"PROMEAT ERP serveri muvaffaqiyatli ishga tushdi: http://localhost:{p}")
            break
        except OSError:
            continue

    if not bound_port:
        raise OSError(f"Ko'rsatilgan portlar ({candidate_ports}) band!")
    
    # Har 15 soniyada fonda avtomatik sinxronizatsiyani ishga tushiruvchi taymer
    periodic = tornado.ioloop.PeriodicCallback(auto_sync_worker, 15000)
    periodic.start()
    print("Avtomatik 1C sinxronizatsiya foni (PeriodicCallback 15s) faollashtirildi.")

    # Har 3 soniyada fonda Telegram bot callbacklarini tekshiruvchi taymer
    tg_periodic = tornado.ioloop.PeriodicCallback(telegram_poll_worker, 3000)
    tg_periodic.start()
    print("Telegram bot yangilanishlari foni (PeriodicCallback 3s) faollashtirildi.")

    tornado.ioloop.IOLoop.current().start()
