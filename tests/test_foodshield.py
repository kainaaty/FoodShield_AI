"""Comprehensive end-to-end verification tests for FoodShield AI."""

import io
import os
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config
from tests.generate_test_packets import generate_all_sample_packets


class FoodShieldEndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.TemporaryDirectory()
        config.DATA_DIR = os.path.join(cls.tmp_dir.name, "data")
        config.DB_PATH = os.path.join(config.DATA_DIR, "test_foodshield.db")
        config.SCAN_UPLOAD_DIR = os.path.join(cls.tmp_dir.name, "uploads", "scans")

        import database.db as db_mod
        import routes.scanner as scanner_mod

        db_mod.DB_PATH = config.DB_PATH
        scanner_mod.SCAN_UPLOAD_DIR = config.SCAN_UPLOAD_DIR

        from app import create_app

        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.packets_dir = os.path.join(cls.tmp_dir.name, "sample_packets")
        cls.packets = generate_all_sample_packets(cls.packets_dir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp_dir.cleanup()

    def _upload_packet(self, client, key: str, barcode: str = ""):
        pkt = self.packets[key]
        data = {}
        if barcode:
            data["barcode"] = barcode
        with open(pkt["front"], "rb") as ff, open(pkt["back"], "rb") as bf:
            data["front_images"] = (io.BytesIO(ff.read()), f"{key}_front.png")
            data["back_images"] = (io.BytesIO(bf.read()), f"{key}_back.png")
            resp = client.post("/api/scan/analyze", data=data, content_type="multipart/form-data")
        return resp

    def test_01_ui_shell_and_health(self):
        client = self.app.test_client()
        r_health = client.get("/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.get_json()["status"], "ok")

        r_home = client.get("/")
        self.assertEqual(r_home.status_code, 200)
        html = r_home.get_data(as_text=True)
        for screen_id in (
            "screen-home",
            "screen-scan",
            "screen-analysis",
            "screen-compare",
            "screen-ingredients",
            "screen-health-risks",
            "screen-dashboard",
            "screen-auth",
        ):
            self.assertIn(screen_id, html)

        # Ensure Report Issue, Map, removed Scanner options, and Dashboard graph/avg-rating are absent
        for removed_token in (
            "screen-report",
            "screen-map",
            "leaflet",
            "reports.js",
            "map.js",
            "Add More Packet Photos",
            "Mobile Camera",
            "desktop-auth-btn",
            "dashboard-insights-chart",
            "stat-avg-rating",
        ):
            self.assertNotIn(removed_token, html)

        # Ensure new Dashboard wellness sections, Home sections, Alexva, & Top Nav links exist
        for expected_token in (
            "Daily Hydration Tracker",
            "Daily Healthy Habits",
            "Daily Reminders",
            "dash-motivational-quote",
            "home-stat-scans",
            "home-stat-avg",
            "home-stat-comparisons",
            "home-insights-container",
            "home-history-tabs",
            "home-notif-badge",
            "alexva-fab",
            "alexva-speech-bubble",
            "alexva-drawer",
            "alexva-fab-avatar",
            "alexva-header-avatar",
            "Your food safety buddy",
            'data-top-nav="ingredients"',
            'data-top-nav="health-risks"',
        ):
            self.assertIn(expected_token, html)

        # Ensure Alexva lives inside #screen-dashboard, not outside after </section>
        dash_start = html.index('id="screen-dashboard"')
        dash_end = html.index('<!-- Loading Overlay -->')
        fab_idx = html.index('id="alexva-fab"')
        bubble_idx = html.index('id="alexva-speech-bubble"')
        self.assertGreater(fab_idx, dash_start)
        self.assertLess(fab_idx, dash_end)
        self.assertGreater(bubble_idx, dash_start)
        self.assertLess(bubble_idx, dash_end)

        self.assertEqual(client.get("/api/reports").status_code, 404)
        self.assertEqual(client.get("/api/map/reports").status_code, 404)

    def test_02_ocr_multi_image_extraction_across_food_categories(self):
        client = self.app.test_client()
        expected_checks = {
            "biscuits": {"min_cal": 400, "min_sugar": 18, "allergen": "Wheat / Gluten"},
            "chips": {"min_cal": 450, "min_sodium": 500, "allergen": "Milk"},
            "noodles": {"min_cal": 350, "min_sodium": 800, "additive": True},
            "chocolates": {"min_cal": 450, "min_sugar": 20, "allergen": "Tree Nuts"},
            "drinks": {"max_cal": 100, "min_sugar": 6, "additive": True},
            "snacks": {"min_protein": 10, "min_fibre": 6, "max_sugar": 8},
        }

        scan_ids = {}
        for key, chk in expected_checks.items():
            barcode = "8901491101837" if key == "chips" else ""
            resp = self._upload_packet(client, key, barcode=barcode)
            self.assertEqual(resp.status_code, 201, f"Failed for {key}: {resp.get_data(as_text=True)}")
            payload = resp.get_json()
            scan = payload["scan"]
            scan_ids[key] = scan["id"]

            ext = scan["extracted"]
            nut = ext["nutrition"]
            rat = scan["rating"]

            self.assertFalse(scan["needs_back_label"], f"{key} falsely flagged needs_back_label: {scan['raw_ocr']}")
            self.assertIsNotNone(rat["stars"], f"{key} rating missing")
            self.assertGreaterEqual(len(scan["image_paths"]), 2)

            if "min_cal" in chk:
                self.assertIsNotNone(nut["calories"], f"{key} calories missing")
                self.assertGreaterEqual(nut["calories"], chk["min_cal"], f"{key} calories mismatch: {nut}")
            if "max_cal" in chk:
                self.assertIsNotNone(nut["calories"], f"{key} calories missing")
                self.assertLessEqual(nut["calories"], chk["max_cal"])
            if "min_sugar" in chk:
                self.assertIsNotNone(nut["total_sugar_g"], f"{key} sugar missing")
                self.assertGreaterEqual(nut["total_sugar_g"], chk["min_sugar"])
            if "max_sugar" in chk:
                self.assertIsNotNone(nut["total_sugar_g"], f"{key} sugar missing")
                self.assertLessEqual(nut["total_sugar_g"], chk["max_sugar"])
            if "min_sodium" in chk:
                self.assertIsNotNone(nut["sodium_mg"], f"{key} sodium missing")
                self.assertGreaterEqual(nut["sodium_mg"], chk["min_sodium"])
            if "min_protein" in chk:
                self.assertIsNotNone(nut["protein_g"], f"{key} protein missing")
                self.assertGreaterEqual(nut["protein_g"], chk["min_protein"])
            if "min_fibre" in chk:
                self.assertIsNotNone(nut["dietary_fibre_g"], f"{key} fibre missing")
                self.assertGreaterEqual(nut["dietary_fibre_g"], chk["min_fibre"])
            if "allergen" in chk:
                self.assertIn(chk["allergen"], ext["allergens"], f"{key} allergen missing: {ext['allergens']}")
            if chk.get("additive"):
                self.assertTrue(len(ext["additives"]) >= 1, f"{key} additives missing: {ext['additives']}")

        # Verify healthier oat/seed mix scores higher than sugary biscuits or high-sodium noodles
        s_snacks = client.get(f"/api/scan/{scan_ids['snacks']}").get_json()["scan"]
        s_biscuits = client.get(f"/api/scan/{scan_ids['biscuits']}").get_json()["scan"]
        self.assertGreater(s_snacks["rating"]["stars"], s_biscuits["rating"]["stars"])

        # Verify barcode registry lookup works for chips
        r_bar = client.get("/api/barcode/8901491101837")
        self.assertEqual(r_bar.status_code, 200)
        self.assertTrue(r_bar.get_json()["found"])

        # Verify Product Comparison using actual scanned IDs
        r_cmp = client.post("/api/compare", json={"scan_ids": [scan_ids["snacks"], scan_ids["chips"]]})
        self.assertEqual(r_cmp.status_code, 200)
        cmp_data = r_cmp.get_json()
        self.assertEqual(len(cmp_data["products"]), 2)
        self.assertIsNotNone(cmp_data["better_overall_profile"])
        self.assertEqual(cmp_data["better_overall_profile"]["scan_id"], scan_ids["snacks"])

    def test_03_blurry_and_front_only_back_label_and_manual_edit(self):
        client = self.app.test_client()

        # Blurry image check
        with open(self.packets["blurry"]["front"], "rb") as bf:
            r_blur = client.post(
                "/api/scan/analyze",
                data={"front_images": (io.BytesIO(bf.read()), "blurry_label.jpg")},
                content_type="multipart/form-data",
            )
        self.assertEqual(r_blur.status_code, 201)
        blur_warnings = [w["type"] for w in r_blur.get_json()["warnings"]]
        self.assertTrue("blurry_image" in blur_warnings or "needs_back_label" in blur_warnings)

        # Front-only image -> should request back label & mark insufficient rating data
        with open(self.packets["chips"]["front"], "rb") as ff:
            r_front = client.post(
                "/api/scan/analyze",
                data={"front_images": (io.BytesIO(ff.read()), "chips_front.png")},
                content_type="multipart/form-data",
            )
        self.assertEqual(r_front.status_code, 201)
        front_scan = r_front.get_json()["scan"]
        self.assertTrue(front_scan["needs_back_label"])
        self.assertIsNone(front_scan["rating"]["stars"])

        # Add back label image to the existing front-only scan
        with open(self.packets["chips"]["back"], "rb") as bf:
            r_add = client.post(
                f"/api/scan/{front_scan['id']}/add-images",
                data={"back_images": (io.BytesIO(bf.read()), "chips_back.png")},
                content_type="multipart/form-data",
            )
        self.assertEqual(r_add.status_code, 200)
        merged = r_add.get_json()["scan"]
        self.assertFalse(merged["needs_back_label"])
        self.assertIsNotNone(merged["rating"]["stars"])

        # Manual correction re-analyses and marks label_verified
        r_edit = client.put(
            f"/api/scan/{front_scan['id']}",
            json={"product_name": "SunCrisp Salted Verified", "nutrition": {"sodium_mg": 420}},
        )
        self.assertEqual(r_edit.status_code, 200)
        edited = r_edit.get_json()["scan"]
        self.assertTrue(edited["label_verified"])
        self.assertEqual(edited["product_name"], "SunCrisp Salted Verified")
        self.assertEqual(edited["extracted"]["nutrition"]["sodium_mg"], 420)

    def test_04_ingredient_insights_health_risks_auth_and_admin(self):
        client = self.app.test_client()

        # Signup consumer
        r_sig = client.post(
            "/api/auth/signup",
            json={"full_name": "Anushree Rao", "email": "anushree@example.com", "password": "SafePassword123"},
        )
        self.assertEqual(r_sig.status_code, 201)

        # Scan biscuits packet (has INS 500, INS 322, Invert Sugar, Artificial Flavouring, Wheat/Milk/Soy, High Sugar)
        r_bisc = self._upload_packet(client, "biscuits")
        self.assertEqual(r_bisc.status_code, 201)
        bisc_scan = r_bisc.get_json()["scan"]

        r_ins = client.get(f"/api/scan/{bisc_scan['id']}/insights")
        self.assertEqual(r_ins.status_code, 200)
        ins_payload = r_ins.get_json()

        ing_insights = ins_payload["ingredient_insights"]
        self.assertTrue(ing_insights["available"])
        ing_names = " | ".join(i["name"] for i in ing_insights["items"])
        ins_codes = " | ".join(i["ins_code"] for i in ing_insights["items"])
        self.assertIn("INS 500", ins_codes)
        self.assertIn("INS 322", ins_codes)
        self.assertIn("Invert Sugar", ing_names)
        self.assertIn("Artificial", ing_names)

        health_risks = ins_payload["health_risks"]
        self.assertTrue(health_risks["available"])
        risk_titles = " | ".join(r["title"] for r in health_risks["risks"])
        self.assertIn("Weight Gain", risk_titles)
        self.assertIn("Allergic Reactions", risk_titles)
        self.assertIn("not confirmed medical diagnoses", health_risks["disclaimer"].lower())

        # Scan chips packet (high sodium -> Blood Pressure risk)
        r_chips = self._upload_packet(client, "chips")
        self.assertEqual(r_chips.status_code, 201)
        chips_ins = client.get(f"/api/scan/{r_chips.get_json()['scan']['id']}/insights").get_json()
        chips_risk_titles = " | ".join(r["title"] for r in chips_ins["health_risks"]["risks"])
        self.assertIn("High Blood Pressure", chips_risk_titles)

        # Compare biscuits vs chips
        r_cmp = client.post(
            "/api/compare",
            json={"scan_ids": [bisc_scan["id"], r_chips.get_json()["scan"]["id"]]},
        )
        self.assertEqual(r_cmp.status_code, 200)

        # Dashboard returns user's real stats (including public/guest scans & comparisons)
        r_dash = client.get("/api/dashboard")
        self.assertEqual(r_dash.status_code, 200)
        dash_stats = r_dash.get_json()["stats"]
        self.assertGreaterEqual(dash_stats["scans_count"], 2)
        self.assertGreaterEqual(dash_stats["comparisons_count"], 1)
        self.assertNotIn("avg_rating", dash_stats)

        # Dashboard Wellness API: hydration goal 2000ml default, +Add Water, habits, reminders
        r_well_get = client.get("/api/dashboard/wellness")
        self.assertEqual(r_well_get.status_code, 200)
        w0 = r_well_get.get_json()
        self.assertEqual(w0["hydration"]["target_ml"], 2000)
        self.assertEqual(w0["hydration"]["consumed_ml"], 0)

        r_well_post = client.post(
            "/api/dashboard/wellness",
            json={
                "hydration": {"target_ml": 2500, "add_ml": 350},
                "completed_habits": ["water", "fruits", "vegetables"],
                "reminders": {"water_enabled": True, "water_interval_min": 45, "browser_notifications": True},
            },
        )
        self.assertEqual(r_well_post.status_code, 200)
        w1 = r_well_post.get_json()
        self.assertEqual(w1["hydration"]["target_ml"], 2500)
        self.assertEqual(w1["hydration"]["consumed_ml"], 350)
        self.assertEqual(w1["completed_habits"], ["water", "fruits", "vegetables"])
        self.assertEqual(w1["reminders"]["water_interval_min"], 45)
        self.assertTrue(w1["reminders"]["browser_notifications"])

        # Barcode analyze endpoint for saved barcode (chips barcode 8901491101837)
        r_bar_ana = client.post("/api/barcode/analyze", json={"barcode": "8901491101837"})
        self.assertIn(r_bar_ana.status_code, (200, 201))
        bar_scan = r_bar_ana.get_json()["scan"]
        self.assertIn("ingredient_insights", bar_scan["analysis"])
        self.assertIn("health_risks", bar_scan["analysis"])

        # Alexva AI Health Chatbot endpoint
        r_chat_bad = client.post("/api/chat/alexva", json={"message": ""})
        self.assertEqual(r_chat_bad.status_code, 400)

        r_chat_water = client.post("/api/chat/alexva", json={"message": "How much water should I drink daily?"})
        self.assertEqual(r_chat_water.status_code, 200)
        chat_data = r_chat_water.get_json()
        self.assertIn("litres", chat_data["reply"].lower())
        self.assertEqual(chat_data["disclaimer"], "Alexva gives general info, not medical advice.")

        r_chat_scan = client.post(
            "/api/chat/alexva",
            json={"message": "What additives are in my last scan?", "scan_id": bisc_scan["id"]},
        )
        self.assertEqual(r_chat_scan.status_code, 200)
        self.assertIn("Choco Cream Biscuits", r_chat_scan.get_json()["reply"])

        r_chat_fs = client.post("/api/chat/alexva", json={"message": "What is FoodShield AI?"})
        self.assertEqual(r_chat_fs.status_code, 200)
        self.assertIn("Eat Safe. Live Healthy.", r_chat_fs.get_json()["reply"])

        r_chat_msg = client.post("/api/chat/alexva", json={"message": "Is MSG safe?"})
        self.assertEqual(r_chat_msg.status_code, 200)
        self.assertIn("621", r_chat_msg.get_json()["reply"])

        r_chat_hist = client.post(
            "/api/chat/alexva",
            json={"message": "Which product was healthiest in what I scanned recently?"},
        )
        self.assertEqual(r_chat_hist.status_code, 200)
        hist_reply = r_chat_hist.get_json()["reply"]
        self.assertIn("SunCrisp Classic Salted Chips", hist_reply)
        self.assertIn("GoldenBake Choco Cream Biscuits", hist_reply)

        r_chat_med = client.post(
            "/api/chat/alexva",
            json={"message": "Can this biscuit treat my diabetes symptoms?"},
        )
        self.assertEqual(r_chat_med.status_code, 200)
        self.assertIn("consult a doctor", r_chat_med.get_json()["reply"].lower())

        r_chat_off = client.post(
            "/api/chat/alexva",
            json={"message": "Write python code for quicksort algorithm"},
        )
        self.assertEqual(r_chat_off.status_code, 200)
        off_rep = r_chat_off.get_json()["reply"].lower()
        self.assertIn("alexva", off_rep)
        self.assertIn("foodshield", off_rep)

        # Project-aware Q&A powered by alexaKnowledge.json
        for q_text, expected_sub in (
            ("How does Product Comparison work?", "side-by-side"),
            ("What is Ingredient Insights?", "ins codes"),
            ("How is the star rating calculated?", "transparently"),
            ("What are the pages in this app?", "scanner"),
        ):
            rp = client.post("/api/chat/alexva", json={"message": q_text})
            self.assertEqual(rp.status_code, 200)
            self.assertIn(expected_sub, rp.get_json()["reply"].lower())

        # Personalized diet suggestions (juices + salads + benefits + doctor/dietitian note)
        for diet_q, expected_drink, expected_salad in (
            ("Suggest juices and salads for glowing skin", "carrot-beetroot juice", "beetroot-carrot salad"),
            ("Best diet choices for boosting immunity", "amla juice", "fruit salad"),
            ("Suggest juices and salads for weight loss and digestion", "lemon-mint water", "sprouts salad"),
        ):
            rd = client.post("/api/chat/alexva", json={"message": diet_q})
            self.assertEqual(rd.status_code, 200)
            rep = rd.get_json()["reply"]
            self.assertIn(expected_drink, rep.lower())
            self.assertIn(expected_salad, rep.lower())
            self.assertIn("for medical conditions, please consult a doctor or dietitian.", rep.lower())

        # Recipe Mode: verify recipes.json database (8 juices + 8 salads), >=30 motivational lines, and intent routing
        from analysis.alexva_knowledge import JUICE_RECIPES, MOTIVATIONAL_LINES, SALAD_RECIPES
        self.assertEqual(len(SALAD_RECIPES), 8)
        self.assertEqual(len(JUICE_RECIPES), 8)
        self.assertGreaterEqual(len(MOTIVATIONAL_LINES), 30)
        for rec in SALAD_RECIPES + JUICE_RECIPES:
            self.assertIn("servings", rec)
            self.assertIn("prepTime", rec)
            self.assertTrue(rec["ingredients"])
            self.assertTrue(rec["steps"])

        r_salad_picks = client.post("/api/chat/alexva", json={"message": "Healthy salad ideas"})
        self.assertEqual(r_salad_picks.status_code, 200)
        salad_chips = r_salad_picks.get_json().get("suggested_chips") or []
        self.assertGreaterEqual(len(salad_chips), 4)
        self.assertLessEqual(len(salad_chips), 5)

        r_juice_picks = client.post("/api/chat/alexva", json={"message": "Fresh juice recipes"})
        self.assertEqual(r_juice_picks.status_code, 200)
        juice_chips = r_juice_picks.get_json().get("suggested_chips") or []
        self.assertGreaterEqual(len(juice_chips), 4)
        self.assertLessEqual(len(juice_chips), 5)

        # Full recipes for juices & salads + follow-up action chips
        for name in (
            "how to make ABC juice",
            "Greek Salad",
            "Paneer Tikka Salad",
            "Watermelon Mint Cooler",
            "Banana Oats Smoothie",
            "Another juice",
            "Another salad",
        ):
            rr = client.post("/api/chat/alexva", json={"message": name})
            self.assertEqual(rr.status_code, 200)
            data = rr.get_json()
            rep = data["reply"]
            self.assertEqual(data["mode"], "recipe_mode")
            self.assertIn("Ingredients:", rep)
            self.assertIn("Steps:", rep)
            self.assertIn("Health benefit:", rep)
            self.assertIn("Pro tip:", rep)
            self.assertEqual(data["suggested_chips"], ["Another juice", "Another salad", "Motivate me"])
            self.assertNotIn("not a doctor", rep.lower())

        # Verify "Another juice" advances to a different juice recipe instead of repeating
        r_another_j = client.post(
            "/api/chat/alexva",
            json={
                "message": "Another juice",
                "history": [{"role": "assistant", "text": "**Classic Orange Juice** 🥤\n*2 glasses • 5 min*"}],
            },
        )
        self.assertEqual(r_another_j.status_code, 200)
        self.assertIn("Watermelon Mint Cooler", r_another_j.get_json()["reply"])

        # Pantry / ingredient matching: "I have carrot and apple"
        r_pantry = client.post("/api/chat/alexva", json={"message": "I have carrot and apple"})
        self.assertEqual(r_pantry.status_code, 200)
        pantry_data = r_pantry.get_json()
        self.assertEqual(pantry_data["mode"], "recipe_mode")
        self.assertIn("Still needed:", pantry_data["reply"])
        self.assertIn("Ingredients:", pantry_data["reply"])
        self.assertIn("Steps:", pantry_data["reply"])

        # Motivation & gentle junk-food response
        r_mot = client.post("/api/chat/alexva", json={"message": "Motivate me"})
        self.assertEqual(r_mot.status_code, 200)
        self.assertIn("2", r_mot.get_json()["reply"])

        r_lazy = client.post("/api/chat/alexva", json={"message": "I feel stressed and have low motivation for my diet"})
        self.assertEqual(r_lazy.status_code, 200)
        self.assertIn("small steps", r_lazy.get_json()["reply"].lower())
        self.assertIn("water", r_lazy.get_json()["reply"].lower())
        self.assertNotIn("not a doctor", r_lazy.get_json()["reply"].lower())

        # Consumer cannot access admin routes
        r_adm_forbid = client.get("/api/admin/analytics")
        self.assertEqual(r_adm_forbid.status_code, 403)

        # Login as admin & verify scan analytics
        client.post("/api/auth/logout")
        r_adm_login = client.post(
            "/api/auth/login",
            json={"email": "admin@foodshield.ai", "password": "Admin@FoodShield2026"},
        )
        self.assertEqual(r_adm_login.status_code, 200)

        r_adm_ana = client.get("/api/admin/analytics")
        self.assertEqual(r_adm_ana.status_code, 200)
        ana = r_adm_ana.get_json()
        self.assertGreaterEqual(ana["totals"]["total_scans"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
