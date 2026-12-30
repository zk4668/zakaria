# Hakeem - برنامج ويندوز (بدون API)

البرنامج بيتصل بقاعدة PostgreSQL مباشرة، وكل شاشة بملف ومربوطة بجدولها.

## التشغيل
المطلوب: Python 3 و PostgreSQL. اكبس مرتين على `run.bat` أو:

    py -3 main.py

أول مرة بطلب كلمة سر Postgres، وبنشئ الجداول. أدمن: `admin` / `Admin@Hakeem26`

## الشاشات والجداول
كل ملف بمجلد `screens/` اسمه نفس اسم الجدول:
dashboard (الرئيسية), users, patients, appointments, allergies, conditions, vitals, visit_notes, nursing_notes,
lab_requests, lab_results, prescriptions, inventory, inventory_movements, interaction_rules,
referrals, messages, notifications, audit_log

- `db.py` الاتصال والاستعلامات
- `rules.py` الدخول وكلمة السر وسجل التدقيق
- `widgets.py` شكل شاشة الجدول ونافذة الإدخال

## ملاحظة أمنية
الصلاحيات مطبقة داخل البرنامج فقط، وكلمة سر القاعدة محفوظة بملف `.env` على الجهاز.
مناسب للمشروع الجامعي، مش لاستخدام حقيقي ببيانات مرضى.
