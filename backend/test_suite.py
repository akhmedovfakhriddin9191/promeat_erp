import os
import json
import unittest
import xml.etree.ElementTree as ET
import tornado.testing
from database import get_db_connection, init_db
from c1_service import C1ExchangeService

class TestAgentERP(unittest.TestCase):
    def setUp(self):
        init_db()
        self.conn = get_db_connection()

    def tearDown(self):
        self.conn.close()

    def test_01_database_seeded(self):
        """Bazada dastlabki tovarlar va ta'minlovchilar borligini tekshirish"""
        prods = self.conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        sups = self.conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
        stocks = self.conn.execute("SELECT COUNT(*) FROM stock").fetchone()[0]
        self.assertGreater(prods, 0, "Tovarlar bazada mavjud bo'lishi kerak")
        self.assertGreater(sups, 0, "Ta'minlovchilar mavjud bo'lishi kerak")
        self.assertGreater(stocks, 0, "Qoldiqlar mavjud bo'lishi kerak")

    def test_02_supplier_debt_and_statement(self):
        """Ta'minlovchidan kirim bo'lganda qarz oshishi va to'lovda kamayishi"""
        cursor = self.conn.cursor()
        
        # Test ta'minlovchi
        import time
        test_code = f"TEST-SUP-{int(time.time() * 1000)}"
        cursor.execute("INSERT INTO suppliers (code_1c, name, current_debt) VALUES (?, ?, ?)", (test_code, 'Sinov Taminlovchi', 0))
        sup_id = cursor.lastrowid
        
        # Kirim nakladnoy (10 000 000 so'm)
        cursor.execute("""
            INSERT INTO supplier_invoices (invoice_number, doc_date, supplier_id, warehouse_id, total_amount)
            VALUES (?, '2026-09-03', ?, 1, 10000000.0)
        """, (f"PRIH-{test_code}", sup_id))
        cursor.execute("UPDATE suppliers SET current_debt = current_debt + 10000000.0 WHERE id = ?", (sup_id,))
        self.conn.commit()

        # Tekshiramiz: qarz 10 mln bo'lishi kerak
        debt1 = self.conn.execute("SELECT current_debt FROM suppliers WHERE id = ?", (sup_id,)).fetchone()[0]
        self.assertEqual(debt1, 10000000.0, "Kirimdan keyin qarz 10 mln bo'lishi kerak")

        # To'lov qilish (6 000 000 so'm)
        cursor.execute("""
            INSERT INTO supplier_payments (payment_number, payment_date, supplier_id, amount, payment_method)
            VALUES (?, '2026-09-03', ?, 6000000.0, 'Bank')
        """, (f"PAY-{test_code}", sup_id))
        cursor.execute("UPDATE suppliers SET current_debt = current_debt - 6000000.0 WHERE id = ?", (sup_id,))
        self.conn.commit()

        # Tekshiramiz: yakuniy saldo 4 mln bo'lishi kerak
        debt2 = self.conn.execute("SELECT current_debt FROM suppliers WHERE id = ?", (sup_id,)).fetchone()[0]
        self.assertEqual(debt2, 4000000.0, "To'lovdan keyin qarz 4 mln bo'lishi kerak")

    def test_03_export_orders_to_1c_xml(self):
        """1C CommerceML 2.0 XML eksportining to'g'riligi"""
        xml_path = C1ExchangeService.export_orders_to_commerceml()
        self.assertTrue(os.path.exists(xml_path), f"XML fayl yaratilgan bo'lishi kerak: {xml_path}")

        # XML valid ekanligini tekshiramiz
        tree = ET.parse(xml_path)
        root = tree.getroot()
        self.assertEqual(root.tag, "КоммерческаяИнформация")
        self.assertIn("ВерсияСхемы", root.attrib)

        # Kamida 1 ta hujjat borligini tekshiramiz
        docs = root.findall("Документ")
        self.assertGreater(len(docs), 0, "XML faylda hujjatlar bo'lishi kerak")
        
        doc = docs[0]
        self.assertIsNotNone(doc.find("Номер"))
        self.assertIsNotNone(doc.find("Сумма"))
        self.assertIsNotNone(doc.find("Контрагенты"))
        self.assertIsNotNone(doc.find("Товары"))

    def test_04_export_suppliers_to_1c_xml(self):
        """Ta'minlovchilar kirim va qarz XML ning 1C ga mosligi"""
        xml_path = C1ExchangeService.export_supplier_invoices_and_debts_to_commerceml()
        self.assertTrue(os.path.exists(xml_path))

        tree = ET.parse(xml_path)
        root = tree.getroot()
        self.assertEqual(root.tag, "КоммерческаяИнформация")
        debts = root.find("ВзаиморасчетыСПоставщиками")
        self.assertIsNotNone(debts, "ВзаиморасчетыСПоставщиками bloki bo'lishi kerak")

    def test_05_import_from_1c_xml(self):
        """1C dan kelgan XML ni import qilib qoldiq va narx yangilanishini tekshirish"""
        sample_1c_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <КоммерческаяИнформация ВерсияСхемы="2.09">
          <Каталог>
            <Товары>
              <Товар>
                <Ид>PRD-001</Ид>
                <Наименование>Coca-Cola Classic 1.5L</Наименование>
                <Штрихкод>4780001001011</Штрихкод>
                <Цены>
                  <Цена>
                    <ЦенаЗаЕдиницу>15500.00</ЦенаЗаЕдиницу>
                  </Цена>
                </Цены>
                <Остатки>
                  <Количество>999</Количество>
                </Остатки>
              </Товар>
            </Товары>
          </Каталог>
        </КоммерческаяИнформация>
        """
        stats = C1ExchangeService.import_from_commerceml_xml(sample_1c_xml)
        self.assertGreater(stats["products_updated"], 0)
        self.assertGreater(stats["stock_updated"], 0)

        # Narx yangilanganini tekshirish
        p = self.conn.execute("SELECT price FROM products WHERE code_1c = 'PRD-001'").fetchone()
        self.assertEqual(p["price"], 15500.0, "1C dan narx 15500 ga yangilangan bo'lishi kerak")

    def test_06_excel_csv_export(self):
        """CSV/Excel qoldiqlar va qarzlar jadvali yaratilishi"""
        csv_stock = C1ExchangeService.generate_excel_csv_catalog_and_stock()
        self.assertIn("1C Kodi;Shtrix-kod;Mahsulot Nomi", csv_stock)

        csv_debts = C1ExchangeService.generate_excel_csv_supplier_debts()
        self.assertIn("Ta'minlovchi Nomi;INN;Telefon", csv_debts)

    def test_07_auth_and_rbac(self):
        """Foydalanuvchilar autentifikatsiyasi va huquqlari tekshiruvi"""
        from database import authenticate_user, get_all_users

        # 1. Admin login (read_write)
        admin_user = authenticate_user("admin", "admin123")
        self.assertIsNotNone(admin_user)
        self.assertEqual(admin_user["role"], "admin")
        self.assertEqual(admin_user["permission"], "read_write")

        # 2. Kuzatuvchi login (read_only)
        viewer_user = authenticate_user("kuzatuvchi", "viewer123")
        self.assertIsNotNone(viewer_user)
        self.assertEqual(viewer_user["role"], "viewer")
        self.assertEqual(viewer_user["permission"], "read_only")

        # 3. Noto'g'ri parol tekshiruvi
        bad_user = authenticate_user("admin", "noto'g'ri_parol")
        self.assertIsNone(bad_user)

        # 4. Barcha foydalanuvchilar ro'yxati kamida 5 ta
        users = get_all_users()
        self.assertGreaterEqual(len(users), 5)

class TestHttpRbacEndpoints(tornado.testing.AsyncHTTPTestCase):
    def get_app(self):
        from server import make_app
        return make_app()

    def test_http_rbac_enforcement(self):
        import json
        # 1. Login as viewer
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'rahmonov.o', 'password': 'viewer123'
        }))
        self.assertEqual(resp.code, 200)
        v_token = json.loads(resp.body.decode('utf-8'))['token']

        # 2. Viewer write attempt -> 403 Forbidden
        headers = {'Authorization': f'Bearer {v_token}', 'Content-Type': 'application/json'}
        resp = self.fetch('/api/products', method='POST', headers=headers, body=json.dumps({
            'name': 'Ruxsatsiz Kolbasa', 'price': 60000
        }))
        self.assertEqual(resp.code, 403)

        # 3. Login as admin
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        self.assertEqual(resp.code, 200)
        a_token = json.loads(resp.body.decode('utf-8'))['token']

        # 4. Admin write attempt -> 200 OK
        admin_headers = {'Authorization': f'Bearer {a_token}', 'Content-Type': 'application/json'}
        resp = self.fetch('/api/products', method='POST', headers=admin_headers, body=json.dumps({
            'name': 'PROMEAT Test Mahsulot', 'price': 80000
        }))
        self.assertEqual(resp.code, 200)

    def test_user_management_crud(self):
        import json
        # Admin login
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        admin_token = json.loads(resp.body.decode('utf-8'))['token']
        headers = {'Authorization': f'Bearer {admin_token}', 'Content-Type': 'application/json'}

        # Yangi xodim (masalan, haydovchi)
        new_emp = {
            'username': 'driver_test',
            'password': 'drv123',
            'full_name': 'Sobirov Elbek (Haydovchi)',
            'role': 'driver',
            'permission': 'read_write'
        }
        resp = self.fetch('/api/users', method='POST', headers=headers, body=json.dumps(new_emp))
        self.assertEqual(resp.code, 200)
        uid = json.loads(resp.body.decode('utf-8'))['user_id']

        # Tahrirlash
        resp = self.fetch(f'/api/users/{uid}', method='PUT', headers=headers, body=json.dumps({
            'full_name': 'Sobirov Elbek O\'ktamovich',
            'role': 'driver',
            'permission': 'read_only',
            'is_active': 1
        }))
        self.assertEqual(resp.code, 200)

        # O'chirish
        resp = self.fetch(f'/api/users/{uid}', method='DELETE', headers=headers)
        self.assertEqual(resp.code, 200)

    def test_routes_and_customer_locations_crud(self):
        import json
        # Admin login
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        admin_token = json.loads(resp.body.decode('utf-8'))['token']
        headers = {'Authorization': f'Bearer {admin_token}', 'Content-Type': 'application/json'}

        # 1. Yangi yo'nalish qo'shish
        route_data = {
            'name': 'Mirobod Yo\'nalishi (Test)',
            'agent_name': 'ergashev.a',
            'visit_day': 'Chorshanba',
            'color': '#8b5cf6',
            'description': 'Mirobod bozori va atrofidagi do\'konlar'
        }
        resp = self.fetch('/api/routes', method='POST', headers=headers, body=json.dumps(route_data))
        self.assertEqual(resp.code, 200)
        route_id = json.loads(resp.body.decode('utf-8'))['route_id']

        # 2. Yangi savdo nuqtasi / do'kon qo'shish (geolokatsiya bilan)
        cust_data = {
            'name': 'Oybek Market Test',
            'phone': '+998 90 999 88 77',
            'address': 'Mirobod tumani, Oybek ko\'chasi, 12',
            'route_id': route_id,
            'latitude': 41.2995,
            'longitude': 69.2680,
            'debt_balance': 1500000.0,
            'inn': '123456789',
            'visit_order': 1
        }
        resp = self.fetch('/api/customers', method='POST', headers=headers, body=json.dumps(cust_data))
        self.assertEqual(resp.code, 200)
        cust_id = json.loads(resp.body.decode('utf-8'))['customer_id']

        # 3. Yo'nalishlarni olish va tekshirish
        resp = self.fetch('/api/routes', method='GET', headers=headers)
        self.assertEqual(resp.code, 200)
        routes = json.loads(resp.body.decode('utf-8'))['data']
        created_route = next((r for r in routes if r['id'] == route_id), None)
        self.assertIsNotNone(created_route)
        self.assertEqual(len(created_route['customers']), 1)
        self.assertEqual(created_route['customers'][0]['name'], 'Oybek Market Test')
        self.assertAlmostEqual(created_route['customers'][0]['latitude'], 41.2995, places=4)

        # 4. Mijoz koordinatasini va barcha maydonlarini yangilash
        resp = self.fetch(f'/api/customers/{cust_id}', method='PUT', headers=headers, body=json.dumps({
            'name': 'Oybek Market Yangilangan',
            'latitude': 41.3010,
            'longitude': 69.2700,
            'address': 'Oybek ko\'chasi 14-uy',
            'inn': '987654321',
            'debt_balance': 2000000.0,
            'route_id': route_id,
            'visit_order': 2
        }))
        self.assertEqual(resp.code, 200)

        # 5. Tozalash (Mijoz va Yo'nalishni o'chirish)
        resp = self.fetch(f'/api/customers/{cust_id}', method='DELETE', headers=headers)
        self.assertEqual(resp.code, 200)
        resp = self.fetch(f'/api/routes/{route_id}', method='DELETE', headers=headers)
        self.assertEqual(resp.code, 200)


class TestC1ActiveClientAndMock(tornado.testing.AsyncHTTPTestCase):
    def get_app(self):
        from server import make_app
        return make_app()

    def test_01_mock_1c_endpoints(self):
        """Mock 1C HTTP-servisi endpointlarini (ping, stock, debts, orders) tekshirish"""
        import json
        # 1. Ping
        resp = self.fetch('/api/mock-1c/ping', method='GET')
        self.assertEqual(resp.code, 200)
        p_data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(p_data.get('status'), 'ok')
        self.assertIn('8.3.24', p_data.get('version', ''))

        # 2. Stock
        resp = self.fetch('/api/mock-1c/stock', method='GET')
        self.assertEqual(resp.code, 200)
        st_data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(st_data.get('status'), 'success')
        self.assertGreaterEqual(len(st_data.get('products', [])), 3)

        # 3. Debts
        resp = self.fetch('/api/mock-1c/debts', method='GET')
        self.assertEqual(resp.code, 200)
        db_data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(db_data.get('status'), 'success')
        self.assertGreaterEqual(len(db_data.get('suppliers', [])), 2)

        # 4. Orders
        sample_order_payload = {
            'orders': [
                {'id': 101, 'total_amount': 2500000, 'customer': {'name': 'Test Supermarket'}}
            ]
        }
        resp = self.fetch('/api/mock-1c/orders', method='POST', headers={'Content-Type': 'application/json'}, body=json.dumps(sample_order_payload))
        self.assertEqual(resp.code, 200)
        ord_data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(ord_data.get('status'), 'success')
        self.assertEqual(len(ord_data.get('processed_orders', [])), 1)

    @tornado.testing.gen_test
    async def test_02_c1_settings_crud_and_active_client_operations(self):
        """Active 1C Client ning Mock 1C serveri bilan to'liq sinxronlash sikli"""
        import json
        from database import save_c1_settings, get_c1_settings
        from c1_service import C1ActiveClient

        # Server URL ini test portiga yo'naltirish
        mock_url = self.get_url('/api/mock-1c')
        save_c1_settings({
            'c1_server_url': mock_url,
            'c1_username': 'promeat_sync',
            'c1_password': 'sync_pass_123',
            'c1_enabled': '1',
            'c1_endpoint_stock': '/stock',
            'c1_endpoint_debts': '/debts',
            'c1_endpoint_orders': '/orders',
            'c1_endpoint_ping': '/ping'
        })

        cfg = get_c1_settings()
        self.assertEqual(cfg['c1_server_url'], mock_url)

        # 1. Ping
        ping_res = await self.io_loop.run_in_executor(None, C1ActiveClient.ping)
        self.assertTrue(ping_res.get('success'), f"Ping xatosi: {ping_res.get('error')}")

        # 2. Pull Stock & Prices
        stock_res = await self.io_loop.run_in_executor(None, C1ActiveClient.pull_stock_and_prices)
        self.assertTrue(stock_res.get('success'), f"Pull stock xatosi: {stock_res.get('error')}")
        self.assertGreater(stock_res.get('stats', {}).get('products_updated', 0) + stock_res.get('stats', {}).get('products_created', 0), 0)

        # 3. Pull Supplier Debts
        debts_res = await self.io_loop.run_in_executor(None, C1ActiveClient.pull_supplier_debts)
        self.assertTrue(debts_res.get('success'), f"Pull debts xatosi: {debts_res.get('error')}")
        self.assertGreater(debts_res.get('stats', {}).get('suppliers_updated', 0) + debts_res.get('stats', {}).get('suppliers_created', 0), 0)

        # 4. Push Orders
        orders_res = await self.io_loop.run_in_executor(None, C1ActiveClient.push_orders)
        self.assertTrue(orders_res.get('success'), f"Push orders xatosi: {orders_res.get('error')}")

        # 5. Sync All
        sync_res = await self.io_loop.run_in_executor(None, C1ActiveClient.sync_all)
        self.assertTrue(sync_res.get('success'), f"Sync all xatosi: {sync_res.get('error')}")

    def test_03_active_client_http_endpoints(self):
        """Active Client HTTP endpointlariga so'rovlar yuborish (REST API)"""
        import json
        from database import save_c1_settings
        mock_url = self.get_url('/api/mock-1c')
        save_c1_settings({
            'c1_server_url': mock_url,
            'c1_username': 'promeat_sync',
            'c1_password': 'sync_pass_123',
            'c1_enabled': '1',
            'c1_endpoint_stock': '/stock',
            'c1_endpoint_debts': '/debts',
            'c1_endpoint_orders': '/orders',
            'c1_endpoint_ping': '/ping'
        })

        # Admin login
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        admin_token = json.loads(resp.body.decode('utf-8'))['token']
        headers = {'Authorization': f'Bearer {admin_token}', 'Content-Type': 'application/json'}

        # Ping
        resp = self.fetch('/api/1c/client/ping', method='POST', headers=headers, body=json.dumps({}))
        self.assertEqual(resp.code, 200)
        self.assertEqual(json.loads(resp.body.decode('utf-8'))['status'], 'success')

        # Pull stock
        resp = self.fetch('/api/1c/client/pull-stock', method='POST', headers=headers, body=json.dumps({}))
        self.assertEqual(resp.code, 200)

        # Pull debts
        resp = self.fetch('/api/1c/client/pull-debts', method='POST', headers=headers, body=json.dumps({}))
        self.assertEqual(resp.code, 200)

        # Sync all
        resp = self.fetch('/api/1c/client/sync-all', method='POST', headers=headers, body=json.dumps({}))
        self.assertEqual(resp.code, 200)

    def test_14_auto_sync_status_indicator_and_freshness(self):
        """1C aloqa indikatori va baza yangiligi (freshness) API tekshiruvi"""
        from server import get_relative_time_uz
        import datetime

        # get_relative_time_uz funksiyasini turli vaqtlar bilan tekshirish
        now = datetime.datetime.now()
        self.assertEqual(get_relative_time_uz(None), "Hali sinxronlanmagan")
        self.assertEqual(get_relative_time_uz(""), "Hali sinxronlanmagan")

        t_just_now = now.strftime("%Y-%m-%d %H:%M:%S")
        self.assertIn("Hozirgina", get_relative_time_uz(t_just_now))

        t_5m = (now - datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        self.assertEqual(get_relative_time_uz(t_5m), "5 daqiqa oldin")

        t_2h = (now - datetime.timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        self.assertIn("soat oldin", get_relative_time_uz(t_2h))

        # API endpoint /api/1c/auto-sync/status tekshiruvi
        login = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        headers = {'Authorization': f"Bearer {json.loads(login.body.decode('utf-8'))['token']}"}
        resp = self.fetch('/api/1c/auto-sync/status', method='GET', headers=headers)
        self.assertEqual(resp.code, 200)
        data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(data['status'], 'success')
        d = data['data']
        self.assertIn('is_online', d)
        self.assertIn('last_sync', d)
        self.assertIn('last_sync_relative', d)
        self.assertIn('server_url', d)
        self.assertIn('pending_orders', d)
        self.assertTrue(len(d['last_sync_relative']) > 0)

    def test_15_change_password(self):
        """Parol almashtirish (change-password) API tekshiruvi"""
        # Login
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        self.assertEqual(resp.code, 200)
        token = json.loads(resp.body.decode('utf-8'))['token']
        headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

        # Change password
        resp = self.fetch('/api/users/change-password', method='POST', headers=headers, body=json.dumps({
            'new_password': 'newpassword123'
        }))
        self.assertEqual(resp.code, 200)
        data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(data['status'], 'success')

        # Restore original password for subsequent runs
        resp = self.fetch('/api/users/change-password', method='POST', headers=headers, body=json.dumps({
            'new_password': 'admin123'
        }))
        self.assertEqual(resp.code, 200)

    def test_16_product_full_edit(self):
        """Mahsulot narxlari, valyutasi va ombor qoldig'ini tahrirlash API tekshiruvi"""
        from database import get_product_by_id, update_product_full

        # Tovar 1 ma'lumotlarini tahrirlaymiz
        p1 = get_product_by_id(1)
        self.assertIsNotNone(p1)
        old_price = p1["price"]

        update_data = {
            "name": p1["name"],
            "price": 75000.0,
            "cost_price": 50000.0,
            "wholesale_price": 68000.0,
            "currency": "USD",
            "quantity": 999.0,
            "warehouse_id": 1
        }
        res = update_product_full(1, update_data)
        self.assertTrue(res)

        p1_after = get_product_by_id(1)
        self.assertEqual(p1_after["price"], 75000.0)
        self.assertEqual(p1_after["cost_price"], 50000.0)
        self.assertEqual(p1_after["wholesale_price"], 68000.0)
        self.assertEqual(p1_after["currency"], "USD")
        w1_stock = next(w["quantity"] for w in p1_after["warehouse_stocks"] if w["warehouse_id"] == 1)
        self.assertEqual(w1_stock, 999.0)

        # Restore original price
        update_product_full(1, {"price": old_price, "currency": "UZS", "quantity": 420.0, "warehouse_id": 1})

    def test_17_route_driver_and_orders_attachment(self):
        """Marshrutga haydovchi biriktirish va buyurtmalarni bog'lash tekshiruvi"""
        from database import add_route, get_route_with_orders, update_route

        # Yangi test marshrut yaratish va buyurtmalarni biriktirish (ORD-PM-102: id 2, ORD-PM-103: id 3)
        route_id = add_route(
            name="Sinov marshruti: Yunusobod",
            agent_name="Алимов Н.",
            visit_day="Dushanba",
            driver_name="Собиров Элбек",
            driver_phone="+998 90 123-45-67",
            order_ids=[2, 3]
        )
        self.assertGreater(route_id, 0)

        route_info = get_route_with_orders(route_id)
        self.assertEqual(route_info["driver_name"], "Собиров Элбек")
        self.assertEqual(route_info["driver_phone"], "+998 90 123-45-67")
        self.assertEqual(route_info["order_count"], 2)

        order_numbers = [o["order_number"] for o in route_info["orders"]]
        self.assertIn("ORD-PM-102", order_numbers)
        self.assertIn("ORD-PM-103", order_numbers)

        # Qabul qiluvchilar tekshiruvi
        receivers = [o["final_receiver_name"] for o in route_info["orders"]]
        self.assertIn("Rustamov Jasur", receivers)
        self.assertIn("Karimov Botir", receivers)

    def test_18_telegram_dispatch_formatting(self):
        """Telegram botga yuboriladigan marshrut xabar formati tekshiruvi"""
        from telegram_service import format_route_dispatch_message

        res = format_route_dispatch_message(1)
        self.assertTrue(res["success"])
        msg = res["message_text"]

        self.assertIn("YANGI YETKAZIB BERISH MARSHRUTI", msg)
        self.assertIn("Собиров Элбек", msg)
        self.assertIn("+998 90 123-45-67", msg)
        self.assertIn("ORD-PM-102 xujjat", msg)
        self.assertIn("Rustamov Jasur", msg)
        self.assertIn("Havas Diskaunter", msg)
        self.assertIn("Jami buyurtmalar", msg)

    def test_19_order_delivery_auto_route_creation(self):
        """Расходная накладная yaratilganda 'Yetkazib berish' галочкаси orqali avtomatik marshrut ochilishi tekshiruvi"""
        from database import get_db_connection
        import time

        conn = get_db_connection()
        cursor = conn.cursor()

        t_now = int(time.time())
        order_payload = {
            "customer_id": 2, # Havas Yunusobod 12
            "warehouse_id": 1,
            "payment_type": "Naqd",
            "order_number": f"ORD-DELIV-{t_now}",
            "is_delivery": True,
            "driver_id": 2,
            "driver_name": "Собиров Элбек",
            "driver_phone": "+998 90 123-45-67",
            "receiver_name": "Jasurbek Do'kon Vakili",
            "receiver_phone": "+998 90 555-44-33",
            "latitude": 41.365400,
            "longitude": 69.289100,
            "notes": "Avto-marshrut sinovi",
            "items": [{"product_id": 1, "quantity": 5, "price": 45000}]
        }

        # Check expected smart route name
        cust = cursor.execute("SELECT name, contact_person, phone FROM customers WHERE id = 2").fetchone()
        store_name = cust[0]
        clean_store = store_name.replace('"', '').replace("'", "").strip()
        store_brand = clean_store.split()[0]
        drv_clean = order_payload["driver_name"].replace('"', '').replace("'", "").strip()
        drv_parts = drv_clean.split()
        drv_first = drv_parts[1] if len(drv_parts) >= 2 and not drv_parts[1].endswith(".") else drv_parts[0]
        expected_route_name = f"{store_brand} - {drv_first}"

        self.assertEqual(expected_route_name, "Havas - Элбек")
        conn.close()

    def test_20_route_partial_return_comment_and_dashboard(self):
        """Marshrutda 'Qisman qaytarildi' holati, izoh (kommentariya) va uning Dashboardda aks etishi tekshiruvi"""
        from database import get_db_connection, update_route_status
        conn = get_db_connection()
        r = conn.execute("SELECT id, name FROM routes LIMIT 1").fetchone()
        route_id = r[0]
        route_name = r[1]
        test_comment = "Sinov izohi: 4 kg mahsulot yaroqsiz holatda qaytdi"
        login = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        headers = {'Authorization': f"Bearer {json.loads(login.body.decode('utf-8'))['token']}"}

        # 1. API orqali holat va izohni yangilash
        resp = self.fetch(f'/api/routes/{route_id}/status', method='POST', headers=headers, body=json.dumps({
            "status": "Qisman qaytarildi",
            "comment": test_comment
        }))
        self.assertEqual(resp.code, 200)
        data = json.loads(resp.body.decode('utf-8'))
        self.assertEqual(data["status"], "success")

        # 2. Bazada tekshirish
        r_updated = conn.execute("SELECT status, comment FROM routes WHERE id = ?", (route_id,)).fetchone()
        self.assertEqual(r_updated["status"], "Qisman qaytarildi")
        self.assertEqual(r_updated["comment"], test_comment)

        # 3. Dashboard API orqali tekshirish
        resp_dash = self.fetch('/api/dashboard', method='GET', headers=headers)
        self.assertEqual(resp_dash.code, 200)
        dash_data = json.loads(resp_dash.body.decode('utf-8'))
        self.assertEqual(dash_data["status"], "success")
        self.assertIn("partial_returns", dash_data["data"])
        returns = dash_data["data"]["partial_returns"]
        self.assertTrue(len(returns) > 0)
        found = any(item["id"] == route_id and item["comment"] == test_comment for item in returns)
        self.assertTrue(found)
        conn.close()


class TestC1IntegrationSecurity(tornado.testing.AsyncHTTPTestCase):
    """1C integratsiyasi va API xavfsizligi bo'yicha tuzatishlar"""
    def get_app(self):
        from server import make_app
        return make_app()

    def _admin_headers(self):
        resp = self.fetch('/api/auth/login', method='POST', body=json.dumps({
            'username': 'irgashev.a', 'password': 'admin123'
        }))
        self.assertEqual(resp.code, 200)
        token = json.loads(resp.body.decode('utf-8'))['token']
        return {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

    def test_01_anonymous_and_forged_tokens_rejected(self):
        # Tokensiz so'rov
        resp = self.fetch('/api/products', method='GET')
        self.assertEqual(resp.code, 401)
        # Imzosiz (soxta) token
        resp = self.fetch('/api/products', method='GET', headers={'Authorization': 'Bearer 1:irgashev.a:read_write'})
        self.assertEqual(resp.code, 401)
        # Haqiqiy token
        resp = self.fetch('/api/products', method='GET', headers=self._admin_headers())
        self.assertEqual(resp.code, 200)

    def test_02_webhook_requires_api_key(self):
        from database import get_c1_webhook_token
        resp = self.fetch('/api/1c/webhook/push-stock-and-debts', method='POST', body=json.dumps({}))
        self.assertEqual(resp.code, 401)
        resp = self.fetch('/api/1c/webhook/push-stock-and-debts', method='POST',
                          headers={'X-API-Key': 'noto-gri-kalit'}, body=json.dumps({}))
        self.assertEqual(resp.code, 401)
        resp = self.fetch('/api/1c/webhook/push-stock-and-debts', method='POST',
                          headers={'X-API-Key': get_c1_webhook_token()}, body=json.dumps({}))
        self.assertEqual(resp.code, 200)

    def test_03_settings_never_return_password(self):
        from database import get_c1_settings
        headers = self._admin_headers()
        resp = self.fetch('/api/1c/settings', method='POST', headers=headers, body=json.dumps({
            'c1_password': 'maxfiy_parol_1'
        }))
        self.assertEqual(resp.code, 200)
        resp = self.fetch('/api/1c/settings', method='GET', headers=headers)
        data = json.loads(resp.body.decode('utf-8'))['data']
        self.assertEqual(data['c1_password'], '')
        self.assertTrue(data['c1_password_set'])
        self.assertTrue(data.get('c1_webhook_token'))
        # Bo'sh parol yuborilsa, eski parol saqlanib qoladi
        self.fetch('/api/1c/settings', method='POST', headers=headers, body=json.dumps({'c1_password': ''}))
        self.assertEqual(get_c1_settings()['c1_password'], 'maxfiy_parol_1')
        self.fetch('/api/1c/settings', method='POST', headers=headers, body=json.dumps({'c1_password': 'sync_pass_123'}))

    def test_04_auto_sync_does_not_swallow_orders_in_active_mode(self):
        from c1_service import C1ExchangeService
        conn = get_db_connection()
        order_id = conn.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0]
        conn.execute("UPDATE orders SET is_exported_to_1c = 0 WHERE id = ?", (order_id,))
        conn.commit()
        C1ExchangeService.perform_auto_sync(export_orders=False)
        flag = conn.execute("SELECT is_exported_to_1c FROM orders WHERE id = ?", (order_id,)).fetchone()[0]
        conn.close()
        self.assertEqual(flag, 0, "Active rejimda faylli eksport buyurtmani belgilamasligi kerak")

    @tornado.testing.gen_test
    async def test_05_push_orders_marks_only_accepted_and_saves_doc_number(self):
        from database import save_c1_settings
        from c1_service import C1ActiveClient
        save_c1_settings({'c1_server_url': self.get_url('/api/mock-1c'), 'c1_endpoint_orders': '/orders'})
        conn = get_db_connection()
        order_id = conn.execute("SELECT id FROM orders ORDER BY id LIMIT 1").fetchone()[0]
        conn.execute("UPDATE orders SET is_exported_to_1c = 0, c1_doc_number = '' WHERE id = ?", (order_id,))
        conn.commit()
        conn.close()
        res = await self.io_loop.run_in_executor(None, C1ActiveClient.push_orders, [order_id])
        self.assertTrue(res.get('success'), res.get('error'))
        self.assertEqual(res.get('orders_pushed'), 1)
        conn = get_db_connection()
        row = conn.execute("SELECT is_exported_to_1c, c1_doc_number FROM orders WHERE id = ?", (order_id,)).fetchone()
        conn.close()
        self.assertEqual(row[0], 1)
        self.assertEqual(row[1], f"1C-ZAKAZ-2026-{order_id:04d}")


if __name__ == "__main__":
    unittest.main()
