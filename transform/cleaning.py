import json

# قراءة البيانات من Bronze (MinIO)
def read_bronze(source: str, date: str, minio_client, bucket_name: str) -> list:
    object_name = f"bronze/{source}/dt={date}/products.json"
    response = minio_client.get_object(bucket_name, object_name)
    data = json.loads(response.read())
    response.close()
    response.release_conn()
    return data


# تنظيف السعر
def clean_price(price) -> float:
    if price is None:
        return None
    
    # لو السعر جاي كنص وفيه عملة أو فواصل (مثلاً "15,999.00 EGP")
    if isinstance(price, str):
        # احتفظ بالأرقام والنقطة العشرية فقط
        cleaned_str = "".join([ch for ch in price if ch.isdigit() or ch == '.'])
        try:
            price = float(cleaned_str)
        except ValueError:
            return None

    if isinstance(price, (int, float)) and price > 0:
        return float(price)
    
    return None


# استخراج brand/model/storage/color من العنوان (مبدئياً ترجع dict فارغ لحين كتابة الـ Logic)
def parse_title(title: str) -> dict:
    if not title or not isinstance(title, str):
        return {"brand": None, "model": None, "storage": None, "color": None}
    
    # تفاصيل الـ regex والـ parsing هتدعمها هنا لاحقاً
    return {
        "brand": "Apple" if "iphone" in title.lower() else None,
        "model": title.strip(),
        "storage": None,
        "color": None
    }


# دالة تجميعية تطبق كل خطوات التنظيف
def clean_products(raw_products: list) -> list:
    cleaned = []
    
    for p in raw_products:
        # 1. تجاهل الأسطر أو العناصر الفارغة
        if not p or not isinstance(p, dict):
            continue
        
        # 2. استخراج البيانات مع حماية ضد KeyError باستخدام .get()
        title = p.get("title")
        raw_price = p.get("price")
        
        parsed_info = parse_title(title) if title else {}
        
        cleaned_product = {
            **p,
            "price": clean_price(raw_price),
            **parsed_info
        }
        cleaned.append(cleaned_product)
        
    return cleaned