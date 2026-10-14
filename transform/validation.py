def is_valid_record(product: dict) -> bool:
    if not product or not isinstance(product, dict):
        return False
        
    required = ["title", "price", "url", "source"]
    
    # التأكد من وجود المفاتيح وأن القيم ليست None/فارغة
    for field in required:
        val = product.get(field)
        if val is None or val == "":
            return False
            
    return True


def validate_products(products: list) -> tuple[list, list]:
    valid = []
    quarantine = []
    
    for p in products:
        if is_valid_record(p):
            valid.append(p)
        else:
            quarantine.append(p)
            
    return valid, quarantine