# 🔄 PROMEAT ERP 2.0 va 1C:Предприятие Integratsiya Qo'llanmasi

Ushbu hujjat **PROMEAT ERP** tizimini **1C:Предприятие** (1С:УТ 11, 1С:ERP 2, 1С:Комплексная автоматизация, 1С:Бухгалтерия) bilan bog'lash bo'yicha to'liq texnik qo'llanma hisoblanadi.

Dasturda integratsiya ikki tomonlama quvvatlanadi:
1. **Active Client rejimi (Asosiy / Tavsiya etiladi)** — ERP dasturi o'zi 1C serveriga so'rov (HTTP GET/POST) yuboradi, qoldiqlarni, narxlarni va qarz saldosini tortib oladi hamda yangi buyurtmalarni 1C ga topshiradi.
2. **Passive Webhook rejimi** — 1C o'zi ERP serveriga kelib ma'lumot oladi yoki qoldiq quyadi.
3. **CommerceML 2.09 XML / Excel** — Fayllar orqali qo'lda yoki umumiy papka (hotfolder) orqali almashinuv.
4. **Ichki Mock 1C Server** — Haqiqiy 1C bo'lmagan paytda ham to'liq sinab ko'rish imkoniyati.

---

## ⚡ 1-USUL: ERP Faol So'rov Yuboruvchi (Active Client Rejimi)

Ushbu rejimda ERP dasturidagi **"1C bilan almashinuv"** sahifasidan 1C server manzili va foydalanuvchi ma'lumotlari kiritiladi. ERP barcha so'rovlarni 1C ga o'zi yuboradi.

### 📋 ERP yuboradigan so'rovlar spetsifikatsiyasi:

| Amaliyot | HTTP Metod | 1C Endpoint | Maqsadi |
|---|---|---|---|
| **Aloqa tekshiruvi** | `GET` | `/ping` | 1C serveri ishlayotganini va tarmoq mavjudligini tekshirish |
| **Qoldiq va narxlar** | `GET` | `/stock` | 1C dagi eng so'nggi tovar narxlari va ombor qoldiqlarini ERP ga yuklash |
| **Qarzdorliklar** | `GET` | `/debts` | 1C dagi ta'minlovchilar bo'yicha hisob-kitob saldolarini ERP ga tortish |
| **Buyurtmalar uzatish** | `POST` | `/orders` | ERP da agentlar qabul qilgan buyurtmalarni 1C da avtomat hujjat qilish |

---

### 💻 1C Dasturchisi uchun: 1C da HTTP-servis yaratish

1C:Предприятие конфигураториda **"Общие" -> "HTTP-сервисы"** bo'limida yangi HTTP-servis qo'shing:
* **Имя (Nomi):** `ERPExchange`
* **Корневой URL (Root URL):** `erp` (yoki o'zingiz istagan prefiks)
* **Доступные роли:** Autentifikatsiya qilingan foydalanuvchi roli

#### 1C HTTP-servis shablonlari (URL Шаблоны):

1. **Шаблон: `ping`** (URL: `/ping`)
   * **Метод: `GET`** -> Обработчик: `pingGET`
2. **Шаблон: `stock`** (URL: `/stock`)
   * **Метод: `GET`** -> Обработчик: `stockGET`
3. **Шаблон: `debts`** (URL: `/debts`)
   * **Метод: `GET`** -> Обработчик: `debtsGET`
4. **Шаблон: `orders`** (URL: `/orders`)
   * **Метод: `POST`** -> Обработчик: `ordersPOST`

---

### 📝 1C Modulidagi tayyor BSL kodi (To'liq nusxalab olish uchun):

```bsl
// -------------------------------------------------------------
// 1C:Enterprise HTTP-сервис модуля ERPExchange
// -------------------------------------------------------------

// 1. GET /ping - Aloqani tekshirish
Функция pingGET(Запрос)
    Ответ = Новый HTTPСервисОтвет(200);
    Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
    
    СтруктураОтвета = Новый Структура;
    СтруктураОтвета.Вставить("status", "ok");
    СтруктураОтвета.Вставить("service", "1C:Enterprise ProMeat Service");
    СтруктураОтвета.Вставить("timestamp", XMLСтрока(ТекущаяДата()));
    
    ЗаписьJSON = Новый ЗаписьJSON;
    ЗаписьJSON.УстановитьСтроку();
    ЗаписатьJSON(ЗаписьJSON, СтруктураОтвета);
    
    Ответ.УстановитьТелоИзСтроки(ЗаписьJSON.Закрыть());
    Возврат Ответ;
КонецФункции

// 2. GET /stock - Tovar qoldiqlari va narxlarini ERP ga berish
Функция stockGET(Запрос)
    Ответ = Новый HTTPСервисОтвет(200);
    Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
    
    МассивТоваров = Новый Массив;
    
    // 1C registrlaridan qoldiq va narxlarni so'rov orqali olish (Namunaviy zapros)
    Запрос1С = Новый Запрос;
    Запрос1С.Текст = 
        "ВЫБРАТЬ
        |   Номенклатура.Код КАК code_1c,
        |   Номенклатура.Наименование КАК name,
        |   Номенклатура.Артикул КАК barcode,
        |   Номенклатура.ЕдиницаИзмерения.Наименование КАК unit,
        |   Цены.Цена КАК sale_price,
        |   Остатки.ВНаличииОстаток КАК quantity,
        |   Остатки.Склад.Наименование КАК warehouse_name
        |ИЗ
        |   Справочник.Номенклатура КАК Номенклатура
        |   ЛЕВОЕ СОЕДИНЕНИЕ РегистрСведений.ЦеныНоменклатуры.СрезПоследних(&ТекДата, ) КАК Цены
        |       ПО Цены.Номенклатура = Номенклатура.Ссылка
        |   ЛЕВОЕ СОЕДИНЕНИЕ РегистрНакопления.ТоварыНаСкладах.Остатки(&ТекДата, ) КАК Остатки
        |       ПО Остатки.Номенклатура = Номенклатура.Ссылка";
    Запрос1С.УстановитьПараметр("ТекДата", ТекущаяДата());
    
    Выборка = Запрос1С.Выполнить().Выбрать();
    Пока Выборка.Следующий() Цикл
        СтрТовар = Новый Структура;
        СтрТовар.Вставить("code_1c", СокрЛП(Выборка.code_1c));
        СтрТовар.Вставить("name", СокрЛП(Выборка.name));
        СтрТовар.Вставить("barcode", СокрЛП(Выборка.barcode));
        СтрТовар.Вставить("unit", ?(ЗначениеЗаполнено(Выборка.unit), СокрЛП(Выборка.unit), "kg"));
        СтрТовар.Вставить("sale_price", ?(Выборка.sale_price <> NULL, Выборка.sale_price, 0));
        СтрТовар.Вставить("cost_price", 0);
        
        МассивСкладов = Новый Массив;
        СтрСклад = Новый Структура("warehouse_id,warehouse_name,quantity", 1, Выборка.warehouse_name, ?(Выборка.quantity <> NULL, Выборка.quantity, 0));
        МассивСкладов.Добавить(СтрСклад);
        
        СтрТовар.Вставить("stocks", МассивСкладов);
        МассивТоваров.Добавить(СтрТовар);
    КонецЦикла;
    
    Результат = Новый Структура("status,products", "success", МассивТоваров);
    
    ЗаписьJSON = Новый ЗаписьJSON;
    ЗаписьJSON.УстановитьСтроку();
    ЗаписатьJSON(ЗаписьJSON, Результат);
    
    Ответ.УстановитьТелоИзСтроки(ЗаписьJSON.Закрыть());
    Возврат Ответ;
КонецФункции

// 3. GET /debts - Ta'minlovchilar bo'yicha qarzdorlik saldosini berish
Функция debtsGET(Запрос)
    Ответ = Новый HTTPСервисОтвет(200);
    Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
    
    МассивПоставщиков = Новый Массив;
    
    // O'zaro hisob-kitoblar registridan qoldiq olish
    Запрос1С = Новый Запрос;
    Запрос1С.Текст = 
        "ВЫБРАТЬ
        |   Партнеры.Код КАК code_1c,
        |   Партнеры.Наименование КАК name,
        |   Партнеры.ИНН КАК inn,
        |   Взаиморасчеты.СуммаОстаток КАК current_debt
        |ИЗ
        |   Справочник.Партнеры КАК Партнеры
        |   ЛЕВОЕ СОЕДИНЕНИЕ РегистрНакопления.РасчетыСПоставщиками.Остатки(&ТекДата, ) КАК Взаиморасчеты
        |       ПО Взаиморасчеты.Поставщик = Партнеры.Ссылка
        |ГДЕ
        |   Партнеры.Поставщик = ИСТИНА";
    Запрос1С.УстановитьПараметр("ТекДата", ТекущаяДата());
    
    Выборка = Запрос1С.Выполнить().Выбрать();
    Пока Выборка.Следующий() Цикл
        СтрПост = Новый Структура;
        СтрПост.Вставить("code_1c", СокрЛП(Выборка.code_1c));
        СтрПост.Вставить("name", СокрЛП(Выборка.name));
        СтрПост.Вставить("inn", СокрЛП(Выборка.inn));
        СтрПост.Вставить("current_debt", ?(Выборка.current_debt <> NULL, Выборка.current_debt, 0));
        МассивПоставщиков.Добавить(СтрПост);
    КонецЦикла;
    
    Результат = Новый Структура("status,suppliers", "success", МассивПоставщиков);
    
    ЗаписьJSON = Новый ЗаписьJSON;
    ЗаписьJSON.УстановитьСтроку();
    ЗаписатьJSON(ЗаписьJSON, Результат);
    
    Ответ.УстановитьТелоИзСтроки(ЗаписьJSON.Закрыть());
    Возврат Ответ;
КонецФункции

// 4. POST /orders - ERP dan yuborilgan buyurtmalarni 1C da yaratish
Функция ordersPOST(Запрос)
    Ответ = Новый HTTPСервисОтвет(200);
    Ответ.Заголовки.Вставить("Content-Type", "application/json; charset=utf-8");
    
    ТелоСтрока = Запрос.ПолучитьТелоКакСтроку();
    ЧтениеJSON = Новый ЧтениеJSON;
    ЧтениеJSON.УстановитьСтроку(ТелоСтрока);
    Данные = ПрочитатьJSON(ЧтениеJSON);
    
    Обработанные = Новый Массив;
    
    Если Данные.Свойство("orders") Тогда
        Для Каждого СтрЗаказ Из Данные.orders Цикл
            // 1C da "Заказ клиента" hujjati yaratish
            НовыйДок = Документы.ЗаказКлиента.СоздатьДокумент();
            НовыйДок.Дата = ТекущаяДата();
            НовыйДок.Комментарий = "PROMEAT ERP buyurtmasi № " + СтрЗаказ.order_number;
            
            // Xaridorni INN yoki kodi bo'yicha topish
            КлиентСсылка = Справочники.Партнеры.НайтиПоНаименованию(СтрЗаказ.customer.name);
            Если ЗначениеЗаполнено(КлиентСсылка) Тогда
                НовыйДок.Партнер = КлиентСсылка;
            КонецЕсли;
            
            // Tovar qatorlarini to'ldirish
            Для Каждого ТЧ Из СтрЗаказ.items Цикл
                СтрокаТЧ = НовыйДок.Товары.Добавить();
                ТоварСсылка = Справочники.Номенклатура.НайтиПоКоду(ТЧ.code_1c);
                Если ЗначениеЗаполнено(ТоварСсылка) Тогда
                    СтрокаТЧ.Номенклатура = ТоварСсылка;
                КонецЕсли;
                СтрокаТЧ.Количество = ТЧ.quantity;
                СтрокаТЧ.Цена       = ТЧ.price;
                СтрокаТЧ.Сумма      = ТЧ.total;
            КонецЦикла;
            
            Попытка
                НовыйДок.Записать(РежимЗаписиДокумента.Проведение);
                Обработанные.Добавить(Новый Структура("id,status,c1_doc_number", СтрЗаказ.id, "accepted", НовыйДок.Номер));
            Исключение
                НовыйДок.Записать(РежимЗаписиДокумента.Запись);
                Обработанные.Добавить(Новый Структура("id,status,c1_doc_number", СтрЗаказ.id, "saved_draft", НовыйДок.Номер));
            КонецПопытки;
        КонецЦикла;
    КонецЕсли;
    
    Результат = Новый Структура("status,processed_orders", "success", Обработанные);
    
    ЗаписьJSON = Новый ЗаписьJSON;
    ЗаписьJSON.УстановитьСтроку();
    ЗаписатьJSON(ЗаписьJSON, Результат);
    
    Ответ.УстановитьТелоИзСтроки(ЗаписьJSON.Закрыть());
    Возврат Ответ;
КонецФункции
```

---

### 📨 `POST /orders` javob formati

ERP har bir buyurtma bo'yicha 1C javobini tekshiradi. `processed_orders` massividagi `status` qiymati `accepted` yoki `saved_draft` bo'lgan buyurtmalargina "1C ga uzatildi" deb belgilanadi va `c1_doc_number` ERP da saqlanadi. Ro'yxatda bo'lmagan yoki boshqa statusdagi buyurtmalar keyingi sinxronlashda qayta yuboriladi.

```json
{"status": "success", "processed_orders": [{"id": 12, "status": "accepted", "c1_doc_number": "0000-000123"}]}
```

---

## 🧪 Sinov Rejimi (Ichki Mock 1C Server)

Agar hozir 1C serveringiz ulanmagan bo'lsa yoki test qilib ko'rmoqchi bo'lsangiz:
1. ERP da **"🔄 1C bilan almashinuv"** sahifasini oching.
2. Yuqoridagi **"🧪 Sinov (Mock 1C)"** tugmasini bosing.
3. Tizim avtomatik tarzda ichki `http://localhost:8080/api/mock-1c` serverini ulaydi.
4. Shunda:
   * **📡 Aloqani tekshirish (Ping)** tugmasini bosib darhol aloqa va javob vaqtini ko'rishingiz mumkin.
   * **📦 Qoldiq va narxlarni olish** orqali yangi tovarlar bazaga tushishini tekshirishingiz mumkin.
   * **💰 Ta'minlovchilar qarzlarini olish** orqali qarzdorliklar sinxronlanishini sinashingiz mumkin.
   * **🔄 1C Bilan To'liq Sinxronlash (Sync All)** barcha siklni 1 ta bosishda bajaradi!

---

## 📡 2-USUL: 1C Tomonidan So'rov Yuborish (Passive Webhook)

Agar 1C serveringiz tashqaridan so'rov qabul qila olmasa, 1C rejalashtirilgan topshirig'i (Регламентное задание) orqali ERP ga murojaat qilishi mumkin:

> 🔑 **Muhim:** Webhook so'rovlari API kalit bilan himoyalangan. Kalitni ERP dagi **"1C bilan almashinuv"** sahifasidan (🔑 *1C Webhook API kaliti* maydoni) nusxalab oling va har bir so'rovda `X-API-Key` sarlavhasida yuboring. Kalitsiz so'rovlar `401` javobini oladi.

1. **Yangi buyurtmalarni olish:**
   * **URL:** `GET http://<SERVER_IP>:8080/api/1c/webhook/pending-orders`
   * Qaytarilgan buyurtmalar darhol "1C ga uzatildi" deb belgilanadi (qayta berilmaydi).
2. **Qoldiq va qarzdorliklarni kiritish:**
   * **URL:** `POST http://<SERVER_IP>:8080/api/1c/webhook/push-stock-and-debts`
   * Tana (JSON): `{"stock": [{"product_code_1c": "...", "warehouse_code_1c": "...", "quantity": 10}], "supplier_debts": [{"supplier_code_1c": "...", "debt": 1500000}]}`

```bsl
// 1C dan ERP ga webhook so'rovi namunasi
Соединение = Новый HTTPСоединение("192.168.1.10", 8080);
Запрос = Новый HTTPЗапрос("/api/1c/webhook/pending-orders");
Запрос.Заголовки.Вставить("X-API-Key", "<ERP dagi webhook kaliti>");
Ответ = Соединение.Получить(Запрос);
```

---

## 📁 3-USUL: Standart CommerceML 2.09 XML Fayllar

Internet yoki to'g'ridan-to'g'ri lokal tarmoq bo'lmagan sharoitda:
* **Eksport:** **"1C XML Buyurtmalar"** yoki **"1C XML Ta'minlovchilar & Qarz"** tugmasini bosing. XML fayl kompyuteringizga saqlanadi. 1C da *«Универсальный обмен данными в формате XML»* orqali yuklanadi.
* **Import:** 1C dan chiqarilgan XML faylni dasturdagi **«Faylni tanlang yoki bu yerga tashlang»** maydoniga tashlang.

---

## 🔑 Asosiy Sinxronizatsiya Kalitlari (Matching Keys):
* **Mahsulotlar:** `code_1c` (masalan, `1C-PRD-001`) yoki `barcode` (shtrix-kod) yoki mahsulot nomi.
* **Omborlar:** avval `warehouse_code_1c`, keyin `warehouse_name`, keyin `warehouse_id`. ERP da topilmagan ombor qoldig'i **yozilmaydi** — u 1C loglarida "topilmagan omborlar" sifatida ko'rsatiladi. Shuning uchun ERP dagi omborlarning 1C kodi yoki nomi 1C dagi bilan bir xil bo'lishi kerak.
* **Ta'minlovchilar:** `code_1c` (`SUP-1C-01`) yoki `inn` yoki nomi.
* **Mijozlar:** `inn` yoki `name`.
