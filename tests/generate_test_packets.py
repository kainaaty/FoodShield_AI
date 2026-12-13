"""Generate realistic food packet front & back label images for OCR & E2E testing."""

import os
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _get_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibrib.ttf" if bold else r"C:\Windows\Fonts\calibri.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def create_front_packet(
    out_path: str,
    brand: str,
    product_name: str,
    bg_color: Tuple[int, int, int],
    accent_color: Tuple[int, int, int],
    veg: bool = True,
) -> str:
    """Render a realistic front food packet image with brand, product name, and dietary mark."""
    img = Image.new("RGB", (900, 1100), bg_color)
    draw = ImageDraw.Draw(img)

    # Decorative header band
    draw.rectangle([40, 40, 860, 260], fill=accent_color, outline=(255, 255, 255), width=6)
    f_brand = _get_font(56, bold=True)
    f_title = _get_font(62, bold=True)
    f_sub = _get_font(34, bold=False)

    draw.text((80, 95), brand, fill=(255, 255, 255), font=f_brand)
    draw.rounded_rectangle([70, 340, 830, 620], radius=36, fill=(255, 255, 255))
    draw.text((100, 395), product_name, fill=(22, 34, 26), font=f_title)
    draw.text((100, 495), "Packaged Food Product", fill=(75, 92, 82), font=f_sub)

    # FSSAI Veg / Non-Veg square symbol
    sym_color = (22, 145, 62) if veg else (165, 42, 42)
    draw.rectangle([760, 940, 830, 1010], outline=sym_color, width=6, fill=(255, 255, 255))
    if veg:
        draw.ellipse([778, 958, 812, 992], fill=sym_color)
    else:
        draw.polygon([(795, 956), (776, 996), (814, 996)], fill=sym_color)

    draw.text((70, 960), "Vegetarian" if veg else "Non-Vegetarian", fill=(255, 255, 255), font=f_sub)
    img.save(out_path, format="PNG")
    return out_path


def create_back_label(
    out_path: str,
    product_title: str,
    nutrition_rows: List[Tuple[str, str]],
    ingredients: str,
    allergens: str,
    mfg_date: str,
    exp_date: str,
    batch_no: str,
    manufacturer: str,
    fssai: str,
    basis_label: str = "per 100g",
    rotate_deg: float = 0.0,
) -> str:
    """Render a realistic back food packet nutrition table & regulatory label."""
    img = Image.new("RGB", (1100, 1450), (250, 250, 246))
    draw = ImageDraw.Draw(img)

    f_h1 = _get_font(38, bold=True)
    f_h2 = _get_font(30, bold=True)
    f_body = _get_font(25, bold=False)
    f_small = _get_font(22, bold=False)

    y = 45
    draw.text((55, y), f"Product Name: {product_title}", fill=(20, 28, 22), font=f_h1)
    y += 58

    # Boxed Nutrition Facts Table
    table_top = y
    draw.rectangle([50, table_top, 1050, table_top + 62], fill=(230, 244, 234), outline=(35, 55, 42), width=3)
    draw.text((70, table_top + 14), f"NUTRITION FACTS ({basis_label})", fill=(18, 45, 28), font=f_h2)
    y = table_top + 62

    for idx, (label, val) in enumerate(nutrition_rows):
        row_h = 46
        bg = (255, 255, 255) if idx % 2 == 0 else (246, 250, 247)
        draw.rectangle([50, y, 1050, y + row_h], fill=bg, outline=(60, 75, 65), width=2)
        draw.text((72, y + 9), label, fill=(25, 32, 28), font=f_body)
        draw.text((680, y + 9), val, fill=(20, 28, 22), font=f_h2)
        y += row_h

    y += 28
    # Wrap ingredients cleanly
    draw.text((55, y), "INGREDIENTS:", fill=(18, 45, 28), font=f_h2)
    y += 40
    words = ingredients.split()
    line_buf = ""
    for w in words:
        test = f"{line_buf} {w}".strip()
        if len(test) > 68:
            draw.text((55, y), line_buf, fill=(30, 38, 33), font=f_body)
            y += 34
            line_buf = w
        else:
            line_buf = test
    if line_buf:
        draw.text((55, y), line_buf, fill=(30, 38, 33), font=f_body)
        y += 42

    draw.text((55, y), f"Allergen Information: {allergens}", fill=(140, 35, 30), font=f_h2)
    y += 50

    draw.line([(55, y), (1045, y)], fill=(170, 185, 175), width=2)
    y += 22

    draw.text((55, y), f"Mfg Date: {mfg_date}    Expiry Date: {exp_date}", fill=(25, 35, 28), font=f_body)
    y += 38
    draw.text((55, y), f"Batch No: {batch_no}", fill=(25, 35, 28), font=f_body)
    y += 38
    draw.text((55, y), f"Manufactured by: {manufacturer}", fill=(25, 35, 28), font=f_small)
    y += 36
    draw.text((55, y), f"FSSAI Lic. No.: {fssai}", fill=(18, 95, 42), font=f_h2)

    if rotate_deg:
        img = img.rotate(rotate_deg, expand=True, fillcolor=(245, 245, 240))

    img.save(out_path, format="PNG")
    return out_path


def generate_all_sample_packets(base_dir: str) -> Dict[str, Dict[str, str]]:
    """Generate test packet images for biscuits, chips, noodles, chocolates, drinks, snacks, plus blurry & front-only."""
    os.makedirs(base_dir, exist_ok=True)
    packets: Dict[str, Dict[str, str]] = {}

    specs = [
        {
            "key": "biscuits",
            "brand": "GoldenBake",
            "name": "Choco Cream Biscuits",
            "bg": (222, 165, 65),
            "accent": (150, 75, 20),
            "nutrition": [
                ("Energy / Calories", "492 kcal"),
                ("Total Fat", "21.0 g"),
                ("Saturated Fat", "10.5 g"),
                ("Trans Fat", "0.1 g"),
                ("Carbohydrates", "68.5 g"),
                ("Total Sugar", "26.4 g"),
                ("Added Sugar", "22.0 g"),
                ("Protein", "6.2 g"),
                ("Dietary Fibre", "2.1 g"),
                ("Sodium", "310 mg"),
            ],
            "ingredients": "Refined Wheat Flour (Maida), Sugar, Refined Palm Oil, Cocoa Solids, Milk Solids, Invert Sugar Syrup, Raising Agent (INS 500ii), Emulsifier (INS 322 Soy Lecithin), Salt, Artificial Flavouring.",
            "allergens": "Contains Wheat, Milk, Soy",
            "mfg": "10/09/2026",
            "exp": "10/09/2027",
            "batch": "GB2609A",
            "mfg_by": "GoldenBake Foods Pvt Ltd, Bengaluru",
            "fssai": "10012043000452",
            "basis": "per 100g",
            "rot": 1.8,
        },
        {
            "key": "chips",
            "brand": "SunCrisp",
            "name": "Classic Salted Chips",
            "bg": (235, 195, 38),
            "accent": (195, 45, 35),
            "nutrition": [
                ("Calories", "546 kcal"),
                ("Total Fat", "32.0 g"),
                ("Saturated Fat", "13.2 g"),
                ("Trans Fat", "0.0 g"),
                ("Carbohydrates", "54.0 g"),
                ("Total Sugar", "6.2 g"),
                ("Protein", "6.8 g"),
                ("Dietary Fibre", "4.0 g"),
                ("Sodium", "800 mg"),
            ],
            "ingredients": "Potato, Refined Vegetable Oil (Palmolein), Edible Common Salt, Maltodextrin, Milk Solids, Antioxidant (INS 319 TBHQ).",
            "allergens": "May contain Milk",
            "mfg": "01/10/2026",
            "exp": "01/04/2027",
            "batch": "SC8841B",
            "mfg_by": "SunCrisp Snacks India Ltd, Pune",
            "fssai": "10014022002911",
            "basis": "per 100g",
            "rot": 0.0,
        },
        {
            "key": "noodles",
            "brand": "QuickBite",
            "name": "Masala Instant Noodles",
            "bg": (235, 115, 35),
            "accent": (180, 35, 25),
            "nutrition": [
                ("Energy", "425 kcal"),
                ("Total Fat", "15.6 g"),
                ("Saturated Fat", "7.4 g"),
                ("Trans Fat", "0.0 g"),
                ("Carbohydrates", "61.2 g"),
                ("Total Sugar", "3.1 g"),
                ("Protein", "8.9 g"),
                ("Dietary Fibre", "2.8 g"),
                ("Sodium", "1180 mg"),
            ],
            "ingredients": "Refined Wheat Flour (Maida), Palm Oil, Salt, Tastemaker Spices, Monosodium Glutamate (INS 621), Thickener (INS 412 Guar Gum), Acidity Regulator (INS 330 Citric Acid).",
            "allergens": "Contains Wheat",
            "mfg": "15/08/2026",
            "exp": "15/05/2027",
            "batch": "QB5502N",
            "mfg_by": "QuickBite Noodles Co, Gurugram",
            "fssai": "10015011001874",
            "basis": "per 100g",
            "rot": 0.0,
        },
        {
            "key": "chocolates",
            "brand": "CacaoVelvet",
            "name": "Dark Almond Chocolate",
            "bg": (85, 45, 30),
            "accent": (145, 90, 45),
            "nutrition": [
                ("Calories", "535 kcal"),
                ("Total Fat", "31.0 g"),
                ("Saturated Fat", "16.0 g"),
                ("Carbohydrates", "46.0 g"),
                ("Total Sugar", "28.5 g"),
                ("Protein", "8.5 g"),
                ("Dietary Fibre", "7.2 g"),
                ("Sodium", "45 mg"),
            ],
            "ingredients": "Cocoa Solids, Sugar, Cocoa Butter, Almonds, Emulsifier (INS 322 Soy Lecithin), Natural Vanilla Flavour.",
            "allergens": "Contains Tree Nuts (Almonds), Soy, Milk",
            "mfg": "20/07/2026",
            "exp": "20/07/2027",
            "batch": "CV7730D",
            "mfg_by": "CacaoVelvet Chocolatiers, Mumbai",
            "fssai": "10016022003344",
            "basis": "per 100g",
            "rot": 0.0,
        },
        {
            "key": "drinks",
            "brand": "ZestCola",
            "name": "Sparkling Citrus Drink",
            "bg": (38, 138, 92),
            "accent": (18, 92, 58),
            "nutrition": [
                ("Energy", "44 kcal"),
                ("Total Fat", "0.0 g"),
                ("Saturated Fat", "0.0 g"),
                ("Carbohydrates", "11.0 g"),
                ("Total Sugar", "10.8 g"),
                ("Added Sugar", "10.8 g"),
                ("Protein", "0.0 g"),
                ("Dietary Fibre", "0.0 g"),
                ("Sodium", "18 mg"),
            ],
            "ingredients": "Carbonated Water, Sugar, Acidity Regulator (INS 330 Citric Acid), Preservative (Sodium Benzoate INS 211), Tartrazine Colour (INS 102), Artificial Flavouring.",
            "allergens": "None declared",
            "mfg": "05/11/2026",
            "exp": "05/05/2027",
            "batch": "ZC1120L",
            "mfg_by": "ZestBeverages Ltd, Chennai",
            "fssai": "10017042005129",
            "basis": "per 100ml",
            "rot": 0.0,
        },
        {
            "key": "snacks",
            "brand": "NutriCrunch",
            "name": "Roasted Oat & Seed Mix",
            "bg": (62, 145, 78),
            "accent": (32, 102, 50),
            "nutrition": [
                ("Calories", "380 kcal"),
                ("Total Fat", "11.5 g"),
                ("Saturated Fat", "1.4 g"),
                ("Trans Fat", "0.0 g"),
                ("Carbohydrates", "52.0 g"),
                ("Total Sugar", "4.2 g"),
                ("Protein", "14.5 g"),
                ("Dietary Fibre", "9.6 g"),
                ("Sodium", "95 mg"),
            ],
            "ingredients": "Whole Grain Rolled Oats, Roasted Pumpkin Seeds, Almonds, Chickpea Flour, Olive Oil, Sea Salt, Natural Spices.",
            "allergens": "Contains Tree Nuts (Almonds)",
            "mfg": "18/10/2026",
            "exp": "18/06/2027",
            "batch": "NC9921S",
            "mfg_by": "NutriCrunch Health Foods, Hyderabad",
            "fssai": "10018047006210",
            "basis": "per 100g",
            "rot": 0.0,
        },
    ]

    for sp in specs:
        front_p = os.path.join(base_dir, f"{sp['key']}_front.png")
        back_p = os.path.join(base_dir, f"{sp['key']}_back.png")
        create_front_packet(front_p, sp["brand"], sp["name"], sp["bg"], sp["accent"], veg=True)
        create_back_label(
            back_p,
            f"{sp['brand']} {sp['name']}",
            sp["nutrition"],
            sp["ingredients"],
            sp["allergens"],
            sp["mfg"],
            sp["exp"],
            sp["batch"],
            sp["mfg_by"],
            sp["fssai"],
            basis_label=sp["basis"],
            rotate_deg=sp["rot"],
        )
        packets[sp["key"]] = {"front": front_p, "back": back_p}

    # Generate blurry test image from chips back label
    blur_src = Image.open(packets["chips"]["back"]).filter(ImageFilter.GaussianBlur(radius=9.0))
    blur_path = os.path.join(base_dir, "blurry_label.jpg")
    blur_src.save(blur_path, format="JPEG", quality=45)
    packets["blurry"] = {"front": blur_path}

    return packets


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "sample_packets")
    res = generate_all_sample_packets(out)
    print(f"Generated {len(res)} packet test sets in {out}")
