# -*- coding: utf-8 -*-
import json
import os

# --- AYARLAR ---
INPUT_JSON = "dersler.json"
OUTPUT_HTML = "index.html"
PROGRAM_JSON = "programlar.json"
BINA_JSON = "binalar.json"

# Tanınan eğitim seviyeleri: Önlisans / Lisans / Lisansüstü / Lisansüstü 2. Öğretim
SEVIYE_EKI = {"OL": "ÖL", "LS": "", "LU": "YL", "LU2": "YL2"}

def tr_gun_yap(gun_adi):
    if not gun_adi: return None
    g = str(gun_adi).lower().strip()
    mapping = {
        "monday": "Pazartesi", "mon": "Pazartesi", "pazartesi": "Pazartesi",
        "tuesday": "Salı", "tue": "Salı", "salı": "Salı",
        "wednesday": "Çarşamba", "wed": "Çarşamba", "çarşamba": "Çarşamba",
        "thursday": "Perşembe", "thu": "Perşembe", "perşembe": "Perşembe",
        "friday": "Cuma", "fri": "Cuma", "cuma": "Cuma",
        "saturday": "Cumartesi", "sunday": "Pazar"
    }
    return mapping.get(g, None)

def process_data():
    if not os.path.exists(INPUT_JSON):
        print(f"❌ HATA: {INPUT_JSON} bulunamadı!")
        return None, None, None, None, None

    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        try: raw_data = json.load(f)
        except: return None, None, None, None, None

    courses_map = {}
    subjects = set()
    restr_index = {}   # aynı program listesi tek kez saklanır: tuple -> sıra no
    used_buildings = set()

    for item in raw_data:
        raw_crn = str(item.get("crn") or "").strip()
        if raw_crn.upper() == "CRN" or not raw_crn: continue

        crn = raw_crn
        kod = (item.get("kod") or "").strip()
        isim = (item.get("isim") or "").strip()
        hoca = (item.get("hoca") or "").strip()
        mekan = (item.get("mekan") or "").strip()
        
        # Seviye: OL (Önlisans) / LS (Lisans) / LU (Lisansüstü) / LU2 (Lisansüstü 2. Öğretim)
        seviye = str(item.get("seviye") or "LS").upper()
        if seviye not in SEVIYE_EKI: seviye = "LS"

        raw_sinif = str(item.get("sinif") or "").strip()
        is_senior = "Detay" in raw_sinif or "Detail" in raw_sinif

        # Dersi alabilen programlar (boşsa kısıtlama yok)
        progs = tuple(sorted(set(item.get("programlar") or [])))

        if crn not in courses_map:
            courses_map[crn] = {
                "id": crn, 
                "k": kod, 
                "n": isim, 
                "i": hoca,
                "m": mekan,
                "s": [],        
                "lv4": is_senior,
                "sv": [seviye]
            }
            if progs:
                courses_map[crn]["r"] = restr_index.setdefault(progs, len(restr_index))
            subj = kod.split(" ")[0]
            if len(subj) > 1: subjects.add(subj)
        else:
            if is_senior: courses_map[crn]["lv4"] = True
            if seviye not in courses_map[crn]["sv"]: courses_map[crn]["sv"].append(seviye)

        # Bina (oturum başına). "undeclared"/boş = bölümce açıklanacak
        bina = str(item.get("bina") or "").strip()
        if bina and bina.lower() not in ("undeclared", "--", "-"):
            bl = courses_map[crn].setdefault("bn", [])
            if bina not in bl: bl.append(bina)
            used_buildings.add(bina)

        raw_gun = item.get("gun")
        gun_tr = tr_gun_yap(raw_gun) 
        bas = item.get("bas")
        bit = item.get("bit")

        if gun_tr and bas is not None:
            try:
                b_val = float(bas)
                e_val = float(bit)
                slot = { "d": gun_tr, "b": b_val, "e": e_val }
                if bina: slot["bi"] = bina
                courses_map[crn]["s"].append(slot)
            except: pass 

    restr_list = [list(t) for t, _ in sorted(restr_index.items(), key=lambda x: x[1])]

    # Program adları (scraper'ın yazdığı programlar.json); listede olmayan kodlar adsız eklenir
    programs = {}
    if os.path.exists(PROGRAM_JSON):
        try:
            with open(PROGRAM_JSON, "r", encoding="utf-8") as f: programs = json.load(f)
        except Exception: programs = {}
    for t in restr_list:
        for code in t: programs.setdefault(code, {"tr": "", "en": "", "g": ""})
    programs = {k: {"tr": v.get("tr", ""), "en": v.get("en", ""), "g": v.get("g", "")} for k, v in programs.items()}

    # Bina adları (binalar.json); sadece derslerde geçen binalar seçenek olur
    bina_adlari = {}
    if os.path.exists(BINA_JSON):
        try:
            with open(BINA_JSON, "r", encoding="utf-8") as f: bina_adlari = json.load(f)
        except Exception: bina_adlari = {}
    buildings = {b: bina_adlari.get(b, "") for b in sorted(used_buildings)}

    return (json.dumps(list(courses_map.values()), ensure_ascii=False, separators=(",", ":")),
            json.dumps(buildings, ensure_ascii=False, separators=(",", ":")),
            json.dumps(sorted(list(subjects)), ensure_ascii=False),
            json.dumps(restr_list, ensure_ascii=False, separators=(",", ":")),
            json.dumps(programs, ensure_ascii=False, separators=(",", ":")))

# HTML ŞABLONU
html_template = """
<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ITU DAM</title>
    <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
    <script type="text/javascript" src="https://cdn.jsdelivr.net/npm/sortablejs@1.15.7/Sortable.min.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    
    <style>
        :root { --bg: #121212; --panel: #1e1e1e; --border: #333; --blue: #4db8ff; --orange: #ffaa00; --red: #ff4d4d; --green: #4caf50; --purple: #9d46ff; --sidebar-width: 400px; }
        * { box-sizing: border-box; }
        body, html { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; font-family: 'Inter', sans-serif; background: var(--bg); color: #e0e0e0; }
        
        #app { display: flex; width: 100%; height: 100%; }
        #sidebar { width: var(--sidebar-width); flex-shrink: 0; min-width: 0; background: var(--panel); display: flex; flex-direction: column; z-index: 50; }
        #user-profile-bar { padding: 10px 15px; background: #151515; border-bottom: 1px solid #333; display:flex; align-items:center; gap:10px; font-size:12px; }
        #user-avatar { width: 24px; height: 24px; border-radius: 50%; border: 1px solid var(--blue); }
        #user-avatar.guest { display: none; }
        .btn-login-bar { width: auto; margin: 0; padding: 4px 10px; display: inline-flex; align-items: center; gap: 6px; background: white; color: black; border-radius: 4px; font-size: 11px; font-weight: bold; }
        .btn-login-bar:hover { background: #e0e0e0; }
        #user-name { flex-grow: 1; font-weight: bold; color: #ddd; }
        #logout-btn { color: var(--red); cursor: pointer; font-size: 10px; border: 1px solid #333; padding: 2px 6px; border-radius: 4px; }

        .header { padding: 15px; border-bottom: 1px solid var(--border); background: #181818; }
        .title { font-size: 18px; font-weight: 700; color: var(--blue); margin-bottom: 10px; display: flex; justify-content: space-between; }
        .db-stat { font-size: 10px; color: #666; font-weight: normal; font-family: monospace; }
        .tabs { display: flex; gap: 5px; background: #252526; padding: 3px; border-radius: 6px; margin-bottom: 10px; }
        .tab { flex: 1; padding: 8px; text-align: center; cursor: pointer; border-radius: 4px; font-size: 12px; font-weight: 600; color: #888; transition: 0.2s; }
        .tab.active { background: #333; color: white; box-shadow: 0 2px 4px rgba(0,0,0,0.2); }
        .panel { display: none; } .panel.active { display: block; }
        
        input, select, button { width: 100%; padding: 10px; background: #2a2a2a; border: 1px solid #444; color: white; border-radius: 6px; outline: none; margin-bottom: 8px; }
        input:focus, select:focus { border-color: var(--blue); }
        button { cursor: pointer; font-weight: bold; border: none; transition: 0.2s; }
        .btn-find { background: var(--green); color: white; } .btn-find:hover { opacity: 0.9; }
        .checkbox-row { display: flex; align-items: center; font-size: 12px; color: #ccc; margin-bottom: 8px; cursor: pointer; }
        .checkbox-row input { width: auto; margin: 0 8px 0 0; }
        .day-picker { display: none; gap: 4px; margin: -2px 0 10px 24px; flex-wrap: wrap; }
        .day-picker.open { display: flex; }
        .day-chip { position: relative; cursor: pointer; user-select: none; }
        .day-chip input { position: absolute; opacity: 0; width: 0; height: 0; margin: 0; padding: 0; }
        .day-chip span { display: inline-block; padding: 4px 9px; border: 1px solid #444; border-radius: 12px; font-size: 11px; color: #888; transition: 0.15s; }
        .day-chip input:checked + span { border-color: var(--blue); color: var(--blue); background: rgba(77,184,255,0.1); }
        
        #content-area { flex-grow: 1; overflow-y: auto; padding: 10px; background: #1a1a1a; display: flex; flex-direction: column; }
        .section-title { font-size: 11px; font-weight: bold; color: #666; margin: 10px 0 5px 0; padding-left: 5px; border-bottom: 1px solid #333; }
        .empty-state { text-align: center; color: #555; margin-top: 30px; font-size: 12px; }
        
        .card { background: #252526; margin-bottom: 8px; border-radius: 6px; border-left: 3px solid #555; display: flex; flex-direction: column; overflow: hidden; animation: slideIn 0.2s ease; }
        @keyframes slideIn { from { opacity: 0; transform: translateX(-5px); } to { opacity: 1; transform: translateX(0); } }
        .card.RESULT { border-left-color: var(--green); } .card.SABIT { border-left-color: var(--blue); } .card.ADAY { border-left-color: var(--orange); } .card.CONFLICT { border-left-color: var(--red); background: #2d1818; }
        
        .card-header-row { display: flex; justify-content: space-between; align-items: center; padding: 8px 10px; background: rgba(255,255,255,0.03); border-bottom: 1px solid #333; }
        .card-body-row { padding: 8px 10px; }
        .card-footer-row { display: flex; justify-content: space-between; align-items: center; padding: 5px 10px; background: rgba(0,0,0,0.2); }
        .c-code { font-weight: 700; font-size: 13px; color: #fff; }
        .c-crn { font-family: 'JetBrains Mono'; font-size: 10px; color: #888; background: #151515; padding: 2px 4px; border-radius: 3px; margin-left: 5px;}
        .c-name { font-size: 11px; color: #ccc; margin-bottom: 2px; line-height: 1.3; }
        .c-prof { font-size: 10px; color: #888; font-style: italic; }
        
        .btn-toggle { font-size: 10px; padding: 3px 8px; border-radius: 3px; cursor: pointer; text-transform: uppercase; font-weight: bold; border: 1px solid #444; background: transparent; color: #aaa; transition: 0.2s; }
        .card.SABIT .btn-toggle { color: var(--blue); border-color: var(--blue); } .card.ADAY .btn-toggle { color: var(--orange); border-color: var(--orange); }
        .btn-del { background: transparent; border: none; color: #666; cursor: pointer; font-size: 16px; font-weight: bold; } .btn-del:hover { color: var(--red); }
        
        #footer { padding: 15px; border-top: 1px solid var(--border); background: #181818; }
        .bm-btn { display: block; width: 100%; text-align: center; padding: 10px; background: #252526; border: 2px dashed var(--purple); color: var(--purple); border-radius: 6px; text-decoration: none; font-weight: bold; font-size: 12px; transition: 0.2s; }
        .bm-btn:hover { background: rgba(157, 70, 255, 0.1); transform: translateY(-2px); }
        
        #main { flex-grow: 1; display: flex; flex-direction: column; min-width: 0; }
        #network { height: var(--net-height, 35%); flex-shrink: 0; }
        #schedule { flex: 1; min-height: 0; padding: 15px; overflow: auto; background: #141414; }

        /* Boyutlandırma tutamaçları */
        .resizer-v { width: 5px; flex-shrink: 0; cursor: col-resize; background: var(--border); transition: background 0.15s; }
        .resizer-h { height: 5px; flex-shrink: 0; cursor: row-resize; background: var(--border); transition: background 0.15s; }
        .resizer-v:hover, .resizer-h:hover, .resizer-v.dragging, .resizer-h.dragging { background: var(--blue); }
        body.resizing { user-select: none; }
        body.resizing.col { cursor: col-resize; } body.resizing.row { cursor: row-resize; }
        body.resizing #network, body.resizing #schedule { pointer-events: none; }

        /* Baloncuk hover kartı (vis-network tooltip) */
        div.vis-tooltip { background: #252526 !important; border: 1px solid #444 !important; border-left: 3px solid var(--blue) !important; border-radius: 6px !important; padding: 0 !important; color: #e0e0e0 !important; font-family: 'Inter', sans-serif !important; box-shadow: 0 8px 20px rgba(0,0,0,0.6) !important; white-space: normal !important; max-width: 280px; overflow: hidden; }
        div.vis-tooltip.tip-ADAY { border-left-color: var(--orange) !important; }
        div.vis-tooltip.tip-CONFLICT { border-left-color: var(--red) !important; }
        .tip-slots { font-family: 'JetBrains Mono'; font-size: 10px; color: #aaa; margin-top: 5px; line-height: 1.5; }
        .tip-badge { font-size: 9px; font-weight: bold; padding: 1px 6px; border-radius: 3px; border: 1px solid currentColor; }
        .grid { display: grid; grid-template-columns: 40px repeat(5, 1fr); grid-template-rows: 30px repeat(26, 1fr); gap: 1px; min-width: 800px; }
        .g-head { background: #222; text-align: center; padding: 5px; font-weight: bold; font-size: 12px; position: sticky; top:0; z-index: 10; border-bottom: 2px solid #333; }
        .g-time { text-align: right; padding-right: 5px; color: #666; font-size: 10px; border-right: 1px solid #333; }
        .g-line { grid-column: 2 / 7; border-bottom: 1px solid #222; }
        .box { background: #253341; border-left: 3px solid var(--blue); font-size: 10px; padding: 2px 4px; overflow: hidden; position: relative; box-shadow: 0 2px 4px rgba(0,0,0,0.4); transition: 0.1s; border-radius: 3px; }
        .box:hover { z-index: 100 !important; transform: scale(1.05); box-shadow: 0 5px 10px rgba(0,0,0,0.6); }
        
        /* YENİ: Çarpı İşareti Stili */
        .box-close { position: absolute; top: 2px; right: 2px; width: 16px; height: 16px; line-height: 14px; text-align: center; background: rgba(0,0,0,0.3); color: #fff; font-weight: bold; border-radius: 3px; cursor: pointer; font-size: 12px; display: none; }
        .box:hover .box-close { display: block; }
        .box-close:hover { background: var(--red); }
        
        .box.ADAY { background: #3d2e14; border-left-color: var(--orange); } .box.CONFLICT { background: #3d1414; border-left-color: var(--red); border: 1px solid var(--red); }
        #loading { display: none; text-align: center; padding: 10px; font-size: 12px; color: var(--blue); }
        
        #cloud-sync { font-size:10px; color:#666; margin-left:5px; }
        .btn-lang { width: auto; margin: 0; padding: 3px 7px; background: transparent; border: 1px solid #444; color: #aaa; border-radius: 4px; font-size: 10px; font-family: 'JetBrains Mono'; }
        #sidebar { position: relative; }
        #user-name, #user-avatar { cursor: pointer; }
        #user-name:hover { color: var(--blue); }

        /* ---- Tercihler ekranı (ilk giriş + profil) ---- */
        #prefs-overlay { display: none; position: fixed; inset: 0; z-index: 1000; background: rgba(0,0,0,0.72); backdrop-filter: blur(3px); align-items: center; justify-content: center; padding: 20px; }
        #prefs-overlay.open { display: flex; }
        #prefs-modal { width: 100%; max-width: 560px; max-height: 100%; display: flex; flex-direction: column; background: #1b1b1b; border: 1px solid #3a3a3a; border-radius: 12px; box-shadow: 0 30px 70px rgba(0,0,0,0.6); animation: slideIn 0.2s ease; }
        .pm-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; padding: 18px 20px 4px; }
        .pm-title { font-size: 18px; font-weight: 800; color: var(--blue); }
        .pm-x { width: auto; margin: 0; padding: 2px 8px; background: transparent; color: #777; font-size: 20px; line-height: 1; }
        .pm-x:hover { color: #fff; }
        .pm-sub { padding: 0 20px 12px; font-size: 12px; color: #999; line-height: 1.5; }
        #pm-levels { overflow-y: auto; padding: 0 20px; }
        .pm-level { border: 1px solid #333; border-radius: 8px; margin-bottom: 10px; background: #202020; }
        .pm-level.on { border-color: rgba(77,184,255,0.45); }
        .pm-lv-head { display: flex; align-items: center; gap: 10px; padding: 10px 12px; cursor: pointer; font-size: 13px; color: #ddd; margin: 0; }
        .pm-lv-head input { width: auto; margin: 0; }
        .pm-lv-head b { flex: 1; }
        .pm-count { font-size: 10px; color: #777; font-family: 'JetBrains Mono'; }
        .pm-body { display: none; padding: 0 12px 12px; }
        .pm-level.on .pm-body { display: block; }
        .tag-box { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 6px; background: #2a2a2a; border: 1px solid #444; border-radius: 6px; cursor: text; }
        .tag-box:focus-within { border-color: var(--blue); }
        .tag { display: inline-flex; align-items: center; gap: 4px; padding: 3px 4px 3px 9px; background: rgba(77,184,255,0.12); border: 1px solid rgba(77,184,255,0.5); color: var(--blue); border-radius: 14px; font-size: 12px; font-weight: 600; font-family: 'JetBrains Mono'; }
        .tag-prog { font-family: 'Inter'; font-weight: 500; border-color: rgba(157,70,255,0.6); background: rgba(157,70,255,0.14); color: #c9a6ff; }
        .tag-prog button { color: #c9a6ff; }
        .tag button { width: 18px; height: 18px; margin: 0; padding: 0; border-radius: 50%; background: transparent; color: var(--blue); font-size: 13px; line-height: 16px; }
        .tag button:hover { background: var(--red); color: #fff; }
        .tag-box input { flex: 1; min-width: 120px; width: auto; margin: 0; padding: 4px; background: transparent; border: none; font-family: 'JetBrains Mono'; text-transform: uppercase; }
        .tag-box input::placeholder { text-transform: none; font-family: 'Inter'; }
        .sugg { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
        .sugg button { width: auto; margin: 0; padding: 4px 9px; font-size: 11px; font-weight: 600; background: #2a2a2a; border: 1px solid #444; color: #bbb; border-radius: 14px; font-family: 'JetBrains Mono'; }
        .sugg button:hover, .sugg button.hl { border-color: var(--blue); color: var(--blue); }
        .sugg button small { color: #666; font-weight: 400; margin-left: 4px; }
        .pm-hint { font-size: 10px; color: #777; margin-top: 6px; }
        .pm-foot { display: flex; align-items: center; gap: 10px; padding: 14px 20px 18px; border-top: 1px solid #2c2c2c; margin-top: 6px; flex-wrap: wrap; }
        .pm-foot .btn-find { width: auto; margin: 0 0 0 auto; padding: 10px 22px; }
        .pm-link { font-size: 11px; color: #888; text-decoration: none; }
        .pm-link:hover { color: var(--blue); }
        .pm-err { width: 100%; font-size: 11px; color: var(--orange); display: none; }
        .btn-danger { margin: 0; width: auto; padding: 6px 10px; font-size: 11px; background: transparent; border: 1px solid rgba(255,77,77,0.45); color: var(--red); }
        .btn-danger:hover { background: rgba(255,77,77,0.12); }
        #login-pop { display: none; position: absolute; top: 46px; left: 10px; right: 10px; z-index: 1100; background: #202020; border: 1px solid #444; border-radius: 8px; padding: 12px 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.7); animation: slideIn 0.15s ease; }
        #login-pop.open { display: block; }
        .lp-title { font-size: 13px; font-weight: 700; color: #ddd; margin-bottom: 8px; }
        .lp-text { font-size: 11px; color: #aaa; line-height: 1.5; }
        .lp-text p { margin: 0 0 7px 0; }
        .lp-text a { color: var(--blue); }
        .lp-actions { display: flex; gap: 8px; margin-top: 10px; }
        .lp-actions .btn-login-bar { flex: 1; justify-content: center; padding: 8px; }
        .lp-close { width: auto; margin: 0; padding: 8px 12px; font-size: 11px; background: transparent; border: 1px solid #444; color: #aaa; }
        #sel-level.need { border-color: var(--orange); box-shadow: 0 0 0 2px rgba(255,170,0,0.25); }
        .btn-lang:hover { border-color: var(--blue); color: var(--blue); }

        /* ---- Mobil ---- */
        /* ---- Desteler (aynı ders kodunun şubeleri) ---- */
        .deck { background: #252526; margin-bottom: 8px; border-radius: 6px; border-left: 3px solid var(--blue); overflow: hidden; animation: slideIn 0.2s ease; }
        .deck.multi { box-shadow: 3px 3px 0 -1px #2c2c2e, 3px 3px 0 0 #3a3a3a, 6px 6px 0 -1px #262628, 6px 6px 0 0 #333; margin-right: 6px; margin-bottom: 14px; }
        .deck.CONFLICT { border-left-color: var(--red); }
        .deck-head { display: flex; align-items: center; gap: 8px; padding: 8px 10px; background: rgba(255,255,255,0.03); border-bottom: 1px solid #333; }
        .drag { cursor: grab; color: #666; font-size: 14px; line-height: 1; user-select: none; touch-action: none; padding: 2px; }
        .drag:hover { color: var(--blue); }
        .deck-rank { font-family: 'JetBrains Mono'; font-size: 10px; color: #888; background: #151515; border-radius: 3px; padding: 1px 5px; }
        .deck-title { flex: 1; min-width: 0; }
        .deck-title .c-name { margin: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .deck-count { font-size: 10px; font-weight: bold; color: var(--blue); border: 1px solid rgba(77,184,255,0.5); border-radius: 10px; padding: 1px 7px; white-space: nowrap; }
        .crn-list { padding: 4px 0; }
        .crn-row { display: flex; align-items: center; gap: 8px; padding: 5px 10px; font-size: 11px; border-left: 2px solid transparent; }
        .crn-row + .crn-row { border-top: 1px dashed #333; }
        .crn-row.first { background: rgba(77,184,255,0.06); }
        .crn-row.CONFLICT { background: rgba(255,77,77,0.1); border-left-color: var(--red); }
        .crn-pref { font-size: 9px; font-weight: bold; color: #777; min-width: 42px; text-transform: uppercase; }
        .crn-row.first .crn-pref { color: var(--blue); }
        .crn-info { flex: 1; min-width: 0; }
        .crn-info .c-prof { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .crn-time { font-family: 'JetBrains Mono'; font-size: 9px; color: #888; }
        .crn-row .btn-del { font-size: 15px; padding: 0 2px; width: auto; margin: 0; }
        .sortable-ghost { opacity: 0.35; }
        .sortable-chosen { box-shadow: 0 6px 18px rgba(0,0,0,0.6); }
        .c-add.join { color: var(--orange); }
        .box.ALT { background: transparent; border: 1px dashed #5a5a5a; border-left: 3px dashed var(--orange); opacity: 0.75; }
        .box.ALT.CONFLICT { border-color: var(--red); }
        .box.deck-top { box-shadow: 3px 3px 0 0 #1c2a37, 3px 3px 0 1px #3a5068; }
        .box .box-badge { display: inline-block; font-size: 8px; font-weight: bold; padding: 0 4px; border-radius: 6px; background: rgba(77,184,255,0.25); color: #cfe9ff; margin-left: 3px; }
        .box.hl { outline: 2px solid var(--blue); opacity: 1; z-index: 90 !important; }
        .tip-deck { font-family: 'JetBrains Mono'; font-size: 10px; color: #aaa; margin-top: 6px; line-height: 1.6; }
        .tip-deck b { color: var(--blue); }

        #mobile-nav, #node-sheet { display: none; }
        #node-sheet.open { display: block; position: fixed; width: 270px; z-index: 300; background: #252526; border: 1px solid #444; border-left: 3px solid var(--blue); border-radius: 8px; box-shadow: 0 8px 24px rgba(0,0,0,0.7); overflow: hidden; animation: slideIn 0.15s ease; }
        body.sheet-open div.vis-tooltip { display: none !important; }
        .sheet-actions { display: flex; gap: 6px; padding: 6px 10px 8px; background: rgba(0,0,0,0.2); }
        .sheet-actions button { margin: 0; padding: 6px; font-size: 11px; border-radius: 4px; background: transparent; border: 1px solid #444; color: #aaa; }
        .sheet-actions .sa-toggle.SABIT { color: var(--blue); border-color: var(--blue); }
        .sheet-actions .sa-toggle.ADAY { color: var(--orange); border-color: var(--orange); }
        .sheet-actions .sa-remove { color: var(--red); border-color: rgba(255,77,77,0.5); }
        .sheet-actions .sa-remove:hover { background: rgba(255,77,77,0.12); }
        @media (max-width: 768px) {
            #prefs-overlay { padding: 0; }
            #prefs-modal { max-width: none; height: 100%; border-radius: 0; }
            #app { flex-direction: column; height: calc(100% - 58px); }
            .resizer-v, .resizer-h { display: none; }
            #sidebar { width: 100% !important; height: 100%; }
            #main { height: 100%; }
            #network { height: 100% !important; }
            #schedule { padding: 8px; }
            .grid { min-width: 0; grid-template-columns: 34px repeat(5, minmax(0, 1fr)); }
            .g-head { font-size: 10px; padding: 5px 1px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
            .box { font-size: 9px; padding: 2px; word-break: break-word; }
            body.view-list #main { display: none; }
            body.view-map #sidebar, body.view-program #sidebar { display: none; }
            body.view-map #schedule { display: none; }
            body.view-program #network { display: none; }
            input, select { font-size: 16px; }  /* iOS'ta odaklanınca zoom yapmasın */
            #footer { display: none; }          /* CRN yer imi masaüstü tarayıcı içindir */
            #mobile-nav { display: flex; position: fixed; left: 0; right: 0; bottom: 0; height: 58px; background: #181818; border-top: 1px solid var(--border); z-index: 200; padding-bottom: env(safe-area-inset-bottom); }
            .mnav-btn { flex: 1; width: auto; margin: 0; padding: 6px 0; background: transparent; border-radius: 0; color: #777; font-size: 11px; font-weight: 600; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; position: relative; }
            .mnav-btn .ic { font-size: 18px; }
            .mnav-btn.active { color: var(--blue); }
            .mnav-badge { position: absolute; top: 4px; left: calc(50% + 6px); min-width: 16px; height: 16px; line-height: 16px; padding: 0 4px; border-radius: 8px; background: var(--green); color: white; font-size: 10px; }
            .mnav-badge:empty { display: none; }
            #node-sheet.open { left: 10px !important; right: 10px; top: auto !important; bottom: 68px; width: auto; }
            div.vis-tooltip { display: none !important; }
        }
    </style>
</head>
<body>

<div id="app">
    <div id="sidebar">
        <div id="user-profile-bar">
            <img id="user-avatar" class="guest" src="" alt="" onclick="openPrefs(false)">
            <span id="user-name" onclick="openPrefs(false)" data-i18n-title="settings">👤 Misafir</span>
            <button id="btn-google-login" class="btn-login-bar" style="display:none">
                <svg width="12" height="12" viewBox="0 0 24 24"><path fill="currentColor" d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27c3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12.5S6.42 23 12.1 23c5.83 0 8.84-4.15 8.84-11.9z"/></svg>
                <span data-i18n="login">Giriş Yap</span>
            </button>
            <button id="btn-lang" class="btn-lang" onclick="toggleLang()" title="Dil / Language">EN</button>
            <button id="btn-settings" class="btn-lang" onclick="openPrefs(false)" data-i18n-title="settings" title="Ayarlar">⚙️</button>
            <span id="logout-btn" onclick="appLogout()" style="display:none" data-i18n="logout">Çıkış</span>
        </div>

        <div id="login-pop">
            <div class="lp-title" data-i18n="privacyTitle">🔒 Gizlilik / KVKK</div>
            <div class="lp-text" id="lp-text"></div>
            <div class="lp-actions">
                <button id="btn-google-continue" class="btn-login-bar">
                    <svg width="12" height="12" viewBox="0 0 24 24"><path fill="currentColor" d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27c3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12.5S6.42 23 12.1 23c5.83 0 8.84-4.15 8.84-11.9z"/></svg>
                    <span data-i18n="continueGoogle">Google ile devam et</span>
                </button>
                <button class="lp-close" onclick="closePrivacy()" data-i18n="close">Kapat</button>
            </div>
        </div>

        <div class="header">
            <div class="title">
                <span data-i18n="welcome">Hoşgeldin</span> <span id="cloud-sync">☁️</span>
                <span class="db-stat" id="db-stat">...</span>
            </div>
            
            <div class="tabs">
                <div class="tab active" onclick="setMode('search')" data-i18n="tabSearch">🔍 Ara</div>
                <div class="tab" onclick="setMode('filter')" data-i18n="tabFilter">⚡ Akıllı Filtre</div>
            </div>

            <div id="panel-search" class="panel active">
                <input type="text" id="inp-search" placeholder="Ders Kodu, CRN veya Adı..." data-i18n-ph="searchPh" autocomplete="off">
            </div>

            <div id="panel-filter" class="panel">
                <select id="sel-level" style="display:none"></select>
                <select id="sel-subj"><option value="ALL" data-i18n="all">Tümü</option></select>
                <label class="checkbox-row"><input type="checkbox" id="chk-clean" checked> <span data-i18n="noConflict">Sadece Çakışmayanlar</span></label>

                <label class="checkbox-row"><input type="checkbox" id="chk-days"> <span data-i18n="pickDays">📅 Gün Seç</span></label>
                <div id="day-picker" class="day-picker">
                    <label class="day-chip"><input type="checkbox" value="Pazartesi"><span data-i18n="dMon">Pzt</span></label>
                    <label class="day-chip"><input type="checkbox" value="Salı"><span data-i18n="dTue">Sal</span></label>
                    <label class="day-chip"><input type="checkbox" value="Çarşamba"><span data-i18n="dWed">Çar</span></label>
                    <label class="day-chip"><input type="checkbox" value="Perşembe"><span data-i18n="dThu">Per</span></label>
                    <label class="day-chip"><input type="checkbox" value="Cuma"><span data-i18n="dFri">Cum</span></label>
                    <label class="day-chip" data-i18n-title="unspecTitle" title="Gün/saat bilgisi olmayan dersler"><input type="checkbox" value="__BELIRSIZ__"><span data-i18n="unspec">Belirtilmemiş</span></label>
                </div>

                <label class="checkbox-row" id="row-senior" style="color: var(--orange); font-weight:500;">
                    <input type="checkbox" id="chk-senior"> <span data-i18n="senior">🎓 4. Sınıf / Bitirme Derslerini Göster</span>
                </label>
                
                <label class="checkbox-row" style="color: var(--blue);">
                    <input type="checkbox" id="chk-online"> <span data-i18n="online">🌐 Sadece Online Dersler (Virtual/Sanal)</span>
                </label>

                <button class="btn-find" onclick="runFilter()" data-i18n="list">🔍 LİSTELE</button>
                <div id="loading" data-i18n="loading">İşleniyor...</div>
            </div>
        </div>

        <div id="content-area">
            <div id="area-results" style="display:none; margin-bottom: 20px;">
                <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #444; margin-bottom:5px;">
                    <div class="section-title" style="border:none; margin:0; color:var(--green)" data-i18n="results">SONUÇLAR</div>
                    <button style="background:none; border:none; color:#666; font-size:10px; cursor:pointer;" onclick="clearResults()" data-i18n="clear">TEMİZLE X</button>
                </div>
                <div id="list-results"></div>
            </div>

            <div id="area-program">
                <div class="section-title" data-i18n="myProgram">PROGRAMIM</div>
                <div id="list-program"></div>
            </div>
        </div>

        <div id="footer">
            <a href="#" id="bm-link" class="bm-btn">⚡ CRN Doldur (Sürükle)</a>
        </div>
    </div>
    <div class="resizer-v" id="resizer-sidebar" title="Sürükle: genişliği ayarla • Çift tık: sıfırla" data-i18n-title="dragW"></div>

    <div id="main">
        <div id="network"></div>
        <div class="resizer-h" id="resizer-net" title="Sürükle: yüksekliği ayarla • Çift tık: sıfırla" data-i18n-title="dragH"></div>
        <div id="schedule">
            <div class="grid" id="grid"></div>
        </div>
    </div>
</div>

<div id="prefs-overlay">
    <div id="prefs-modal" role="dialog" aria-modal="true">
        <div class="pm-head">
            <div class="pm-title" id="pm-title"></div>
            <button class="pm-x" onclick="closePrefs()" aria-label="Kapat">×</button>
        </div>
        <div class="pm-sub" id="pm-sub"></div>
        <div id="pm-levels"></div>
        <div class="pm-foot">
            <div class="pm-err" id="pm-err" data-i18n="prefsNeedLevel">En az bir eğitim seviyesi seçmelisin.</div>
            <a href="gizlilik.html" target="_blank" rel="noopener" class="pm-link" id="pm-privacy" data-i18n="privacyLink">🔒 Gizlilik</a>
            <button id="btn-delete-account" class="btn-danger" style="display:none" data-i18n="deleteAccount">🗑 Hesabımı ve verilerimi sil</button>
            <button class="btn-find" id="pm-save" onclick="savePrefs()"></button>
        </div>
    </div>
</div>

<nav id="mobile-nav">
    <button class="mnav-btn active" data-view="list" onclick="setView('list')"><span class="ic">📚</span><span data-i18n="navList">Dersler</span></button>
    <button class="mnav-btn" data-view="map" onclick="setView('map')"><span class="ic">🕸️</span><span data-i18n="navMap">Harita</span></button>
    <button class="mnav-btn" data-view="program" onclick="setView('program')"><span class="ic">📅</span><span data-i18n="navProgram">Program</span><span class="mnav-badge" id="mnav-count"></span></button>
</nav>
<div id="node-sheet"></div>

<script type="module">
    import { initializeApp } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-app.js";
    import { getAuth, signInWithPopup, GoogleAuthProvider, signOut, onAuthStateChanged, deleteUser, reauthenticateWithPopup } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-auth.js";
    import { getFirestore, doc, setDoc, getDoc, deleteDoc } from "https://www.gstatic.com/firebasejs/10.7.1/firebase-firestore.js";

    const firebaseConfig = {
        apiKey: "AIzaSyC7tlSzzYkbI3L66esuBTepTawbTKGJHXI",
        authDomain: "dam-itu.firebaseapp.com",
        projectId: "dam-itu",
        storageBucket: "dam-itu.firebasestorage.app",
        messagingSenderId: "468727035557",
        appId: "1:468727035557:web:86da59562d6952c728ff4c",
        measurementId: "G-QPZ0MD160H"
    };

    const app = initializeApp(firebaseConfig);
    const auth = getAuth(app);
    const db = getFirestore(app);
    const provider = new GoogleAuthProvider();

    const syncLabel = document.getElementById('cloud-sync');
    const loginBtn = document.getElementById('btn-google-login');
    const logoutBtn = document.getElementById('logout-btn');
    const avatar = document.getElementById('user-avatar');
    const userName = document.getElementById('user-name');

    // Misafir modu: giriş yapılmadan site kullanılabilir, program sadece bu tarayıcıda (localStorage) tutulur.
    function showGuest() {
        loginBtn.style.display = 'inline-flex';
        logoutBtn.style.display = 'none';
        avatar.classList.add('guest');
        document.getElementById('btn-delete-account').style.display = 'none';
        window.IS_GUEST = true; userName.innerText = window.t('guest');
        window.setSync('local');
        window.triggerSave = window.guestSave;
    }

    loginBtn.addEventListener('click', () => {
        const pop = document.getElementById('login-pop');
        if (pop.classList.contains('open')) window.closePrivacy(); else window.openPrivacy(true);
    });
    document.getElementById('btn-google-continue').addEventListener('click', () => {
        window.closePrivacy();
        window.setSync('connecting');
        signInWithPopup(auth, provider).catch((error) => {
            if (error.code !== 'auth/popup-closed-by-user' && error.code !== 'auth/cancelled-popup-request') {
                alert(window.t('loginError') + error.message);
            }
            showGuest();
        });
    });

    // Hesabı ve tüm verileri kalıcı olarak sil (KVKK m. 7 / m. 11 — kullanıcı kendisi yapabilsin)
    document.getElementById('btn-delete-account').addEventListener('click', async () => {
        const user = auth.currentUser;
        if (!user || !confirm(window.t('deleteConfirm'))) return;
        try {
            await deleteDoc(doc(db, "users", user.uid));
            try {
                await deleteUser(user);
            } catch (e) {
                if (e.code !== 'auth/requires-recent-login') throw e;
                await reauthenticateWithPopup(user, provider);   // eski oturumsa Google bir kez daha onay ister
                await deleteUser(user);
            }
            Object.keys(localStorage).filter(k => k.startsWith('itu_dam_data_')).forEach(k => localStorage.removeItem(k));
            alert(window.t('deleteDone'));
            location.reload();
        } catch (e) {
            alert(window.t('deleteError') + (e.message || e.code));
        }
    });

    window.appLogout = () => {
        signOut(auth).then(() => location.reload());
    };

    onAuthStateChanged(auth, async (user) => {
        if (!user) { showGuest(); return; }

        window.IS_GUEST = false;
        document.getElementById('btn-delete-account').style.display = 'block';
        loginBtn.style.display = 'none';
        logoutBtn.style.display = 'inline';
        avatar.classList.remove('guest');
        if (user.photoURL) avatar.src = user.photoURL; else avatar.classList.add('guest');
        userName.innerText = user.displayName || user.email || window.t('user');

        const localKey = `itu_dam_data_${user.uid}`;
        const guestProg = window.loadLocalProg(window.GUEST_KEY);
        const localProg = window.loadLocalProg(localKey);
        if (localProg) { window.MY_PROG = localProg; window.refreshUI(); }

        window.setSync('syncing');
        let cloudProg = null;
        try {
            const docSnap = await getDoc(doc(db, "users", user.uid));
            if (docSnap.exists()) {
                cloudProg = window.normalizeProgDays(docSnap.data().program || {});
                if (docSnap.data().settings) window.applySettings(docSnap.data().settings, true);
            }
            window.setSync('ready');
        } catch(e) {
            window.setSync('offline');
        }

        const merged = window.mergeGuestProgram(guestProg, cloudProg || localProg);
        const changed = JSON.stringify(merged) !== JSON.stringify(window.MY_PROG);
        window.MY_PROG = merged;
        localStorage.setItem(localKey, JSON.stringify(merged));
        if (changed) window.refreshUI();

        let saveTimeout;
        window.triggerSave = () => {
            window.setSync('pending');
            localStorage.setItem(localKey, JSON.stringify(window.MY_PROG));
            clearTimeout(saveTimeout);
            saveTimeout = setTimeout(async () => {
                window.setSync('writing');
                try {
                    await setDoc(doc(db, "users", user.uid), { program: window.MY_PROG, settings: window.SETTINGS, updated: new Date() });
                    window.setSync('saved');
                    setTimeout(() => window.setSync('ready'), 2000);
                } catch(e) {
                    window.setSync('saveError');
                }
            }, 3000);
        };

        // Misafirken eklenen dersler buluttakinde yoksa buluta da yaz
        if (cloudProg && JSON.stringify(merged) !== JSON.stringify(cloudProg)) window.triggerSave();
        if (!cloudProg && Object.keys(merged).length) window.triggerSave();
        localStorage.removeItem(window.GUEST_KEY); // misafir programı hesaba taşındı
    });
</script>

<script>
    const RAW_DB = {db_placeholder};
    const SUBJ_LIST = {subj_placeholder};
    const RESTR = {restr_placeholder};     // [["CHZ_LS","MAD_LS",...], ...]  ders.r = buradaki sıra
    const PROGRAMS = {prog_placeholder};
    const BUILDINGS = {bld_placeholder};  // { "MED": "Merkezi Derslik Binası", ... } (derslerde geçenler)   // { "CHZ_LS": { tr, en, g }, ... }
    
    window.MY_PROG = {};
    let RESULT_LIST = [];
    let SHOWING_RESULTS = false; 
    window.NETWORK = null;
    const DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"];

    // ---- Dil (TR / EN) ----
    const I18N = {
        tr: {
            guest: "👤 Misafir", login: "Giriş Yap", logout: "Çıkış", user: "Kullanıcı", welcome: "Hoşgeldin",
            tabSearch: "🔍 Ara", tabFilter: "⚡ Akıllı Filtre", searchPh: "Ders Kodu, CRN veya Adı...", all: "Tümü",
            noConflict: "Sadece Çakışmayanlar", pickDays: "📅 Gün Seç",
            dMon: "Pzt", dTue: "Sal", dWed: "Çar", dThu: "Per", dFri: "Cum",
            unspec: "Belirtilmemiş", unspecTitle: "Gün/saat bilgisi olmayan dersler",
            senior: "🎓 4. Sınıf / Bitirme Derslerini Göster",
            online: "🌐 Sadece Online Dersler (Virtual/Sanal)", list: "🔍 LİSTELE", loading: "İşleniyor...",
            results: "SONUÇLAR", clear: "TEMİZLE X", myProgram: "PROGRAMIM", empty: "Henüz ders eklenmedi.",
            noResults: "Sonuç bulunamadı, arama kriterlerinizi değiştirmeyi deneyin.",
            add: "+ EKLE", addToDeck: "+ DESTEYE", pref: n => n === 1 ? "1. tercih" : `${n - 1}. yedek`,
            sections: n => `${n} şube`, removeFirst: "🗑 1. tercihi kaldır", dragDeck: "Sürükle: ders önceliği", dragCrn: "Sürükle: şube tercihi",
            crnOrderTitle: "OBS'ye yazılma sırası: ", conflict: "ÇAKIŞMA", noTime: "Saat bilgisi yok",
            crnReady: n => `⚡ ${n} CRN Hazır`, listEmpty: "⚠️ Liste Boş",
            dragW: "Sürükle: genişliği ayarla • Çift tık: sıfırla", dragH: "Sürükle: yüksekliği ayarla • Çift tık: sıfırla",
            local: "💾 Yerel", localTitle: "Giriş yapmadan program sadece bu tarayıcıda saklanır.",
            connecting: "Google'a bağlanılıyor...", syncing: "☁️ Senkronize ediliyor...", ready: "☁️ Hazır",
            offline: "⚠️ Offline Mod", pending: "⏳ Kaydedilecek...", writing: "🔄 Buluta yazılıyor...",
            saved: "☁️ Kaydedildi", saveError: "⚠️ Kayıt Hatası", loginError: "Giriş Hatası: ",
            settings: "Tercihler", pickLevel: "Eğitiminizi Seçin...",
            prefsWelcome: "👋 Hoş geldin!", prefsTitle: "⚙️ Tercihlerim",
            prefsSub: "Hangi eğitim seviyelerinden, hangi kodlardaki derslere bakmak istiyorsun? Sadece seçtiklerin listelenir; bu ekranı istediğin zaman profiline basarak açıp değiştirebilirsin.",
            prefsStart: "Başla →", prefsSave: "Kaydet", prefsNeedLevel: "En az bir eğitim seviyesi seçmelisin.",
            myBuildings: "🏢 Binalar", bldPh: "Bina yaz: MED, makina, maçka...",
            bldHint: "Seçmezsen tüm binalar görünür. Seçersen sadece bu binalardaki dersler listelenir; binası açıklanmamış (undeclared) dersler her zaman görünür.",
            myPrograms: "🎓 Programım", progPh: "Bölümünü yaz: cevher, makina, CHZ...",
            progHint: "Programını seçersen sadece senin alabildiğin şubeler listelenir. Çift anadal / yan dal için birden fazla seçebilirsin.",
            tagPh: "Kod yaz: MAK, KIM, FIZ...", tagHint: "Kod eklemezsen bu seviyedeki tüm kodlar görünür.",
            codesCount: n => `${n} kod`, coursesCount: n => `${n} ders`,
            lvOL: "Önlisans", lvLS: "Lisans", lvLU: "Lisansüstü", lvLU2: "Lisansüstü 2. Öğretim",
            privacyLink: "🔒 Gizlilik", privacyTitle: "🔒 Gizlilik / KVKK", continueGoogle: "Google ile devam et", close: "Kapat",
            privacyHtml: `<p>Giriş yapmak zorunlu değil. Giriş yapmadan programın sadece bu tarayıcıda kalır, bize gönderilmez.</p>
                <p>Google ile girersen adın, e-postan, profil fotoğrafın ve ders programın, cihazlar arası senkronizasyon için Google Firebase'de (yurt dışındaki sunucularda) saklanır. Reklam, analiz ya da takip yok; veriler satılmaz, paylaşılmaz.</p>
                <p>Hesabını ve verilerini istediğin an ⚙️ Ayarlar'dan kendin silebilirsin.</p>
                <p><a href="gizlilik.html#tr" target="_blank" rel="noopener">KVKK Aydınlatma Metni'nin tamamı →</a></p>`,
            deleteAccount: "🗑 Hesabımı ve verilerimi sil", deleteConfirm: "Hesabın, ders programın ve ayarların kalıcı olarak silinecek. Emin misin?",
            deleteDone: "Hesabın ve verilerin silindi.", deleteError: "Silme başarısız oldu: ",

            remove: "🗑 Kaldır", sheetHint: "Tıkla: işlemler • Del: kaldır",
            navList: "Dersler", navMap: "Harita", navProgram: "Program",
            days: { "Pazartesi":"Pazartesi","Salı":"Salı","Çarşamba":"Çarşamba","Perşembe":"Perşembe","Cuma":"Cuma" },
            daysShort: { "Pazartesi":"Pzt","Salı":"Sal","Çarşamba":"Çar","Perşembe":"Per","Cuma":"Cum","Cumartesi":"Cmt","Pazar":"Paz" }
        },
        en: {
            guest: "👤 Guest", login: "Sign in", logout: "Sign out", user: "User", welcome: "Welcome",
            tabSearch: "🔍 Search", tabFilter: "⚡ Smart Filter", searchPh: "Course code, CRN or title...", all: "All",
            noConflict: "Only non-conflicting", pickDays: "📅 Pick days",
            dMon: "Mon", dTue: "Tue", dWed: "Wed", dThu: "Thu", dFri: "Fri",
            unspec: "Unspecified", unspecTitle: "Courses without day/time info",
            senior: "🎓 Show senior / graduation courses",
            online: "🌐 Online courses only (Virtual)", list: "🔍 LIST", loading: "Working...",
            results: "RESULTS", clear: "CLEAR X", myProgram: "MY SCHEDULE", empty: "No courses added yet.",
            noResults: "No results found, try changing your search criteria.",
            add: "+ ADD", addToDeck: "+ TO DECK", pref: n => n === 1 ? "1st choice" : `backup ${n - 1}`,
            sections: n => `${n} sections`, removeFirst: "🗑 Remove 1st choice", dragDeck: "Drag: course priority", dragCrn: "Drag: section preference",
            crnOrderTitle: "Order filled into OBS: ", conflict: "CONFLICT", noTime: "No time info",
            crnReady: n => `⚡ ${n} CRNs ready`, listEmpty: "⚠️ List empty",
            dragW: "Drag to resize width • Double-click to reset", dragH: "Drag to resize height • Double-click to reset",
            local: "💾 Local", localTitle: "Without signing in, your schedule is saved only in this browser.",
            connecting: "Connecting to Google...", syncing: "☁️ Syncing...", ready: "☁️ Ready",
            offline: "⚠️ Offline", pending: "⏳ Saving soon...", writing: "🔄 Writing to cloud...",
            saved: "☁️ Saved", saveError: "⚠️ Save error", loginError: "Sign-in error: ",
            settings: "Preferences", pickLevel: "Select your education level...",
            prefsWelcome: "👋 Welcome!", prefsTitle: "⚙️ My preferences",
            prefsSub: "Which education levels and which subject codes do you want to see courses from? Only your picks are listed; open this screen any time by clicking your profile.",
            prefsStart: "Start →", prefsSave: "Save", prefsNeedLevel: "Pick at least one education level.",
            myBuildings: "🏢 Buildings", bldPh: "Type a building: MED, makina, maçka...",
            bldHint: "If you pick none, all buildings are shown. If you pick some, only courses in those buildings are listed; courses whose building is undeclared are always shown.",
            myPrograms: "🎓 My program", progPh: "Type your program: mineral, mechanical, CHZ...",
            progHint: "If you pick your program, only the sections you are allowed to take are listed. Pick more than one for a double major / minor.",
            tagPh: "Type a code: MAK, KIM, FIZ...", tagHint: "If you add no codes, all codes of this level are shown.",
            codesCount: n => `${n} codes`, coursesCount: n => `${n} courses`,
            lvOL: "Associate", lvLS: "Undergraduate", lvLU: "Graduate", lvLU2: "Graduate (2nd Education)",
            privacyLink: "🔒 Privacy", privacyTitle: "🔒 Privacy", continueGoogle: "Continue with Google", close: "Close",
            privacyHtml: `<p>Signing in is optional. Without signing in, your schedule stays only in this browser and is never sent to us.</p>
                <p>If you sign in with Google, your name, email, profile photo and schedule are stored in Google Firebase (on servers abroad) to sync across devices. No ads, analytics or tracking; data is never sold or shared.</p>
                <p>You can delete your account and data yourself at any time from ⚙️ Settings.</p>
                <p><a href="gizlilik.html#en" target="_blank" rel="noopener">Read the full privacy notice →</a></p>`,
            deleteAccount: "🗑 Delete my account and data", deleteConfirm: "Your account, schedule and settings will be permanently deleted. Are you sure?",
            deleteDone: "Your account and data have been deleted.", deleteError: "Deletion failed: ",

            remove: "🗑 Remove", sheetHint: "Click: actions • Del: remove",
            navList: "Courses", navMap: "Map", navProgram: "Schedule",
            days: { "Pazartesi":"Monday","Salı":"Tuesday","Çarşamba":"Wednesday","Perşembe":"Thursday","Cuma":"Friday" },
            daysShort: { "Pazartesi":"Mon","Salı":"Tue","Çarşamba":"Wed","Perşembe":"Thu","Cuma":"Fri","Cumartesi":"Sat","Pazar":"Sun" }
        }
    };
    function detectLang() {
        const saved = localStorage.getItem("dam_lang");
        if (saved === "tr" || saved === "en") return saved;
        return (navigator.language || "tr").toLowerCase().startsWith("tr") ? "tr" : "en";
    }
    window.LANG = detectLang();
    window.t = function(key, ...args) {
        const v = (I18N[window.LANG] || I18N.tr)[key] ?? I18N.tr[key] ?? key;
        return typeof v === 'function' ? v(...args) : v;
    };
    let SYNC_KEY = null;
    window.setSync = function(key) {
        SYNC_KEY = key;
        const el = document.getElementById('cloud-sync');
        el.innerText = window.t(key);
        el.title = key === 'local' ? window.t('localTitle') : '';
    };
    window.applyLang = function() {
        document.documentElement.lang = window.LANG;
        document.querySelectorAll('[data-i18n]').forEach(el => el.innerText = window.t(el.dataset.i18n));
        document.querySelectorAll('[data-i18n-ph]').forEach(el => el.placeholder = window.t(el.dataset.i18nPh));
        document.querySelectorAll('[data-i18n-title]').forEach(el => el.title = window.t(el.dataset.i18nTitle));
        document.getElementById('btn-lang').innerText = window.LANG === 'tr' ? 'EN' : 'TR';
        if (window.IS_GUEST !== false) document.getElementById('user-name').innerText = window.t('guest');
        if (SYNC_KEY) window.setSync(SYNC_KEY);
    };
    window.toggleLang = function() {
        window.LANG = window.LANG === 'tr' ? 'en' : 'tr';
        localStorage.setItem("dam_lang", window.LANG);
        window.applyLang();
        renderLevelSelect();
        if (document.getElementById('prefs-overlay').classList.contains('open')) window.openPrefs(PREFS_ONBOARD);
        if (document.getElementById('login-pop').classList.contains('open')) document.getElementById('lp-text').innerHTML = window.t('privacyHtml');
        renderResultList();
        window.refreshUI();
    };

    // ---- Yerel kayıt (misafir modu) ----
    window.GUEST_KEY = "itu_dam_data_guest";
    const DAY_MAP_EN = { "Monday":"Pazartesi","Mon":"Pazartesi","Tuesday":"Salı","Tue":"Salı","Wednesday":"Çarşamba","Wed":"Çarşamba","Thursday":"Perşembe","Thu":"Perşembe","Friday":"Cuma","Fri":"Cuma" };
    window.normalizeProgDays = function(prog) {
        if (!prog) return {};
        Object.values(prog).forEach(c => {
            (c.s || []).forEach(slot => { if (DAY_MAP_EN[slot.d]) slot.d = DAY_MAP_EN[slot.d]; });
            if (c.k) c.k = c.k.replace(/ \\((ÖL|YL|YL2)\\)$/, '');   // eski sürümdeki seviye eki
        });
        return prog;
    };
    window.loadLocalProg = function(key) {
        try { const raw = localStorage.getItem(key); return raw ? window.normalizeProgDays(JSON.parse(raw)) : null; }
        catch(e) { console.error("Yerel veri bozuk:", key); return null; }
    };
    window.guestSave = function() {
        try { localStorage.setItem(window.GUEST_KEY, JSON.stringify(window.MY_PROG)); } catch(e) {}
    };
    window.triggerSave = window.guestSave;

    // Giriş yapınca misafirken eklenen derslerle hesaptaki program birleştirilir.
    // Hesaptaki (bulut) kayıt önceliklidir; misafir programında olup hesapta olmayan dersler eklenir.
    window.mergeGuestProgram = function(guestProg, accountProg) {
        const merged = { ...(accountProg || {}) };
        Object.entries(guestProg || {}).forEach(([id, c]) => { if (!merged[id]) merged[id] = c; });
        return merged;
    };

    // ---- Saat / gün yardımcıları ----
    function fmtTime(x) {
        const totalMin = Math.round(x * 60);
        return String(Math.floor(totalMin / 60)).padStart(2,'0') + ':' + String(totalMin % 60).padStart(2,'0');
    }
    function escapeHtml(t) { return String(t ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch])); }

    // Gün filtresi: dersin TÜM oturumları seçili günlerdeyse ders listelenir.
    // Saati olmayan (zamansız/online) dersler sadece "Belirtilmemiş" seçiliyse gösterilir.
    function matchesDayFilter(course, selectedDays) {
        if (!course.s || course.s.length === 0) return selectedDays.includes('__BELIRSIZ__');
        return course.s.every(slot => selectedDays.includes(slot.d));
    }

    // ---- Tercihler: seviyeler + her seviye için seçilen bölüm kodları ----
    // SETTINGS = { levels: ["LS","LU"], subjects: { OL:[], LS:["MAK","KIM"], LU:["MAK"], LU2:[] } }
    // Bir seviyede hiç kod seçilmemişse o seviyenin tüm kodları görünür.
    const LEVELS = ["OL", "LS", "LU", "LU2"];
    let DRAFT = null, PREFS_ONBOARD = false;
    const subjOf = (c) => c.k.split(" ")[0];
    function normalizeSettings(st) {
        st = st || {};
        const levels = LEVELS.filter(l => (st.levels || []).includes(l));
        const subjects = {};
        LEVELS.forEach(l => subjects[l] = [...new Set(((st.subjects || {})[l] || []).map(x => String(x).toUpperCase()))].sort());
        const programs = [...new Set((st.programs || []).map(x => String(x).toUpperCase()))].sort();
        const buildings = [...new Set((st.buildings || []).map(String))].sort();
        return { levels: levels.length ? levels : [...LEVELS], subjects, programs, buildings };
    }
    function loadSettings() {
        try { return normalizeSettings(JSON.parse(localStorage.getItem("dam_settings") || "{}")); }
        catch(e) { return normalizeSettings({}); }
    }
    window.SETTINGS = loadSettings();
    window.applySettings = function(st, fromCloud) {
        if (!st || !(st.levels || []).length) return;
        window.SETTINGS = normalizeSettings(st);
        localStorage.setItem("dam_settings", JSON.stringify(window.SETTINGS));
        renderLevelSelect();
        if (RESULT_LIST.length) clearResults();
        if (!fromCloud) window.triggerSave();   // girişliyse buluta da yazılır
        // Hesapta kayıtlı tercih geldiyse ilk açılış ekranına gerek yok
        if (fromCloud && PREFS_ONBOARD && document.getElementById('prefs-overlay').classList.contains('open')) window.closePrefs();
    };
    // Ders, tercihlere göre görünür mü? (seviye açık + kod listesi boş ya da kodu içeriyor)
    function allowedIn(c, lvl) {
        if (!(c.sv || ["LS"]).includes(lvl) || !window.SETTINGS.levels.includes(lvl)) return false;
        const codes = window.SETTINGS.subjects[lvl];
        if (codes.length && !codes.includes(subjOf(c))) return false;
        return canTake(c) && inMyBuildings(c);
    }
    // Program kısıtı: program seçilmemişse ya da şubede kısıt yoksa herkes alabilir
    function canTake(c) {
        const mine = window.SETTINGS.programs;
        if (!mine.length || c.r === undefined) return true;
        return RESTR[c.r].some(p => mine.includes(p));
    }
    // Bina: seçim yoksa hepsi; varsa dersin bütün (belli olan) binaları seçili olmalı. "undeclared" hep geçer.
    function inMyBuildings(c) {
        const mine = window.SETTINGS.buildings;
        if (!mine.length || !c.bn) return true;
        return c.bn.every(b => mine.includes(b));
    }
    const inMyLevels = (c) => window.SETTINGS.levels.some(l => allowedIn(c, l));

    // Seviye -> { kod: ders sayısı }
    const SUBJ_BY_LEVEL = {};
    LEVELS.forEach(l => SUBJ_BY_LEVEL[l] = {});
    RAW_DB.forEach(c => (c.sv || ["LS"]).forEach(l => {
        if (SUBJ_BY_LEVEL[l]) SUBJ_BY_LEVEL[l][subjOf(c)] = (SUBJ_BY_LEVEL[l][subjOf(c)] || 0) + 1;
    }));

    // ---- Tercihler ekranı ----
    window.openPrefs = function(onboarding) {
        PREFS_ONBOARD = !!onboarding;
        DRAFT = JSON.parse(JSON.stringify(window.SETTINGS));
        document.getElementById('pm-title').innerText = window.t(PREFS_ONBOARD ? 'prefsWelcome' : 'prefsTitle');
        document.getElementById('pm-sub').innerText = window.t('prefsSub');
        document.getElementById('pm-save').innerText = window.t(PREFS_ONBOARD ? 'prefsStart' : 'prefsSave');
        document.getElementById('pm-err').style.display = 'none';
        document.getElementById('pm-privacy').href = 'gizlilik.html#' + window.LANG;
        renderPrefLevels();
        document.getElementById('prefs-overlay').classList.add('open');
    };
    window.closePrefs = function() {
        document.getElementById('prefs-overlay').classList.remove('open');
        window.closePrivacy();
        localStorage.setItem("dam_onboarded", "1");
    };
    window.savePrefs = function() {
        if (!DRAFT.levels.length) { document.getElementById('pm-err').style.display = 'block'; return; }
        window.applySettings(DRAFT);
        window.closePrefs();
    };
    document.getElementById('prefs-overlay').addEventListener('mousedown', (e) => {
        if (e.target.id === 'prefs-overlay') window.closePrefs();
    });

    // Türkçe karakterleri ve büyük/küçük harfi yok sayan arama anahtarı
    // Büyük/küçük harf, Türkçe karakter (ı/i, ş/s, ğ/g...) ve noktalama farkı gözetmeyen arama anahtarı
    const fold = (t) => String(t || '').toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD')
        .replace(/[\\u0300-\\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
    const progName = (code) => { const p = PROGRAMS[code] || {}; return (window.LANG === 'en' ? (p.en || p.tr) : (p.tr || p.en)) || ''; };
    // Sadece en az bir derste kısıt olarak geçen programlar seçilebilir
    const USED_PROGS = new Set(RESTR.flat());
    const PROG_SEARCH = [...new Set([...Object.keys(PROGRAMS), ...USED_PROGS])].map(code => {
        const p = PROGRAMS[code] || {};
        return { code, key: fold([code, p.tr, p.en].join(' ')) };
    });

    const BLD_SEARCH = Object.keys(BUILDINGS).map(code => ({ code, key: fold(code + ' ' + BUILDINGS[code]) }));
    const bldName = (code) => BUILDINGS[code] || '';

    // Arama kutulu etiket seçici (Programım ve Binalar aynı parçayı kullanır)
    //   key: DRAFT içindeki alan, search: [{code, key}], nameOf: kod -> ad
    function renderPrefPicker(box, { key, title, ph, hint, search, nameOf, cls }) {
        const sec = document.createElement('div');
        sec.className = `pm-level on ${cls}`;
        sec.innerHTML = `
            <div class="pm-lv-head" style="cursor:default"><b>${title}</b></div>
            <div class="pm-body">
                <div class="tag-box"><input type="text" placeholder="${ph}" autocomplete="off" spellcheck="false" style="text-transform:none"></div>
                <div class="sugg"></div>
                <div class="pm-hint">${hint}</div>
            </div>`;
        const tagBox = sec.querySelector('.tag-box'), input = tagBox.querySelector('input'), sugg = sec.querySelector('.sugg');
        const label = (code) => nameOf(code) ? `${nameOf(code)} · ${code}` : code;
        const sel = () => DRAFT[key];
        function drawTags() {
            tagBox.querySelectorAll('.tag').forEach(t => t.remove());
            sel().forEach(code => {
                const tag = document.createElement('span');
                tag.className = 'tag tag-prog';
                tag.title = code;
                tag.innerHTML = `${escapeHtml(label(code))}<button type="button" aria-label="kaldır">×</button>`;
                tag.querySelector('button').onclick = (e) => { e.stopPropagation(); DRAFT[key] = sel().filter(x => x !== code); drawTags(); drawSugg(); };
                tagBox.insertBefore(tag, input);
            });
        }
        function matches() {
            const words = fold(input.value).split(/\\s+/).filter(Boolean);
            if (!words.length) return [];
            return search.filter(p => !sel().includes(p.code) && words.every(w => p.key.includes(w)))
                .sort((a, b) => (fold(b.code).startsWith(words[0])) - (fold(a.code).startsWith(words[0]))
                    || (!!nameOf(b.code)) - (!!nameOf(a.code)) || a.code.localeCompare(b.code)).slice(0, 10).map(p => p.code);
        }
        function add(code) {
            if (!code || sel().includes(code)) return;
            DRAFT[key] = [...sel(), code].sort();
            input.value = ''; drawTags(); drawSugg(); input.focus();
        }
        function drawSugg() {
            const list = matches();
            sugg.innerHTML = list.map((code, i) => `<button type="button" class="${i === 0 ? 'hl' : ''}" data-k="${escapeHtml(code)}" style="font-family:Inter">${escapeHtml(label(code))}</button>`).join('');
            sugg.querySelectorAll('button').forEach(b => b.onclick = () => add(b.dataset.k));
        }
        tagBox.addEventListener('click', () => input.focus());
        input.addEventListener('input', drawSugg);
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') { e.preventDefault(); add(matches()[0]); }
            else if (e.key === 'Backspace' && !input.value && sel().length) { DRAFT[key] = sel().slice(0, -1); drawTags(); drawSugg(); }
            else if (e.key === 'Escape') { e.stopPropagation(); window.closePrefs(); }
        });
        drawTags();
        box.appendChild(sec);
    }

    function renderPrefLevels() {
        const box = document.getElementById('pm-levels');
        box.innerHTML = '';
        if (PROG_SEARCH.length) renderPrefPicker(box, { key: 'programs', title: window.t('myPrograms'), ph: window.t('progPh'),
            hint: window.t('progHint'), search: PROG_SEARCH, nameOf: progName, cls: 'pm-prog' });
        if (BLD_SEARCH.length) renderPrefPicker(box, { key: 'buildings', title: window.t('myBuildings'), ph: window.t('bldPh'),
            hint: window.t('bldHint'), search: BLD_SEARCH, nameOf: bldName, cls: 'pm-bld' });
        LEVELS.forEach(l => {
            const all = SUBJ_BY_LEVEL[l];
            const total = Object.keys(all).length;
            if (!total) return;   // veride hiç dersi olmayan seviye gösterilmez
            const sec = document.createElement('div');
            sec.className = 'pm-level' + (DRAFT.levels.includes(l) ? ' on' : '');
            sec.innerHTML = `
                <label class="pm-lv-head"><input type="checkbox" ${DRAFT.levels.includes(l) ? 'checked' : ''}>
                    <b>${window.t('lv' + l)}</b><span class="pm-count">${window.t('codesCount', total)}</span></label>
                <div class="pm-body">
                    <div class="tag-box"><input type="text" placeholder="${window.t('tagPh')}" autocomplete="off" spellcheck="false"></div>
                    <div class="sugg"></div>
                    <div class="pm-hint">${window.t('tagHint')}</div>
                </div>`;
            const chk = sec.querySelector('.pm-lv-head input');
            chk.addEventListener('change', () => {
                DRAFT.levels = LEVELS.filter(x => x === l ? chk.checked : DRAFT.levels.includes(x));
                sec.classList.toggle('on', chk.checked);
                if (chk.checked) sec.querySelector('.tag-box input').focus();
                document.getElementById('pm-err').style.display = 'none';
            });
            setupTagInput(sec, l);
            box.appendChild(sec);
        });
    }

    // Kariyer sitelerindeki "yetenek" alanı gibi: yaz → öneriden seç → etiket olur, × ile kaldır
    function setupTagInput(sec, lvl) {
        const tagBox = sec.querySelector('.tag-box');
        const input = tagBox.querySelector('input');
        const sugg = sec.querySelector('.sugg');
        const codes = () => DRAFT.subjects[lvl];
        const all = SUBJ_BY_LEVEL[lvl];

        function drawTags() {
            tagBox.querySelectorAll('.tag').forEach(t => t.remove());
            codes().forEach(code => {
                const tag = document.createElement('span');
                tag.className = 'tag';
                tag.innerHTML = `${code}<button type="button" aria-label="kaldır">×</button>`;
                tag.querySelector('button').onclick = (e) => { e.stopPropagation(); removeCode(code); };
                tagBox.insertBefore(tag, input);
            });
        }
        function addCode(code) {
            if (!code || !all[code] || codes().includes(code)) return;
            DRAFT.subjects[lvl] = [...codes(), code].sort();
            input.value = '';
            drawTags(); drawSugg(); input.focus();
        }
        function removeCode(code) {
            DRAFT.subjects[lvl] = codes().filter(x => x !== code);
            drawTags(); drawSugg();
        }
        function matches() {
            const q = input.value.trim().toUpperCase();
            if (!q) return [];
            // Tam eşleşme en başta, sonra ders sayısı çok olandan aza
            return Object.keys(all).filter(k => k.startsWith(q) && !codes().includes(k))
                .sort((a, b) => (b === q) - (a === q) || all[b] - all[a] || a.localeCompare(b)).slice(0, 10);
        }
        function drawSugg() {
            const list = matches();
            sugg.innerHTML = list.map((k, i) =>
                `<button type="button" class="${i === 0 ? 'hl' : ''}" data-k="${k}">${k}<small>${window.t('coursesCount', all[k])}</small></button>`).join('');
            sugg.querySelectorAll('button').forEach(b => b.onclick = () => addCode(b.dataset.k));
        }
        tagBox.addEventListener('click', () => input.focus());
        input.addEventListener('input', drawSugg);
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ',' || e.key === ' ') {
                e.preventDefault();
                const q = input.value.trim().toUpperCase();
                addCode(all[q] ? q : matches()[0]);
            } else if (e.key === 'Backspace' && !input.value && codes().length) {
                removeCode(codes()[codes().length - 1]);
            } else if (e.key === 'Escape') {
                e.stopPropagation(); window.closePrefs();
            }
        });
        drawTags();
    }

    // Filtrede kullanılacak seviye: tek seviye işaretliyse o; birden fazlaysa menüden seçilen (yoksa null)
    function activeLevel() {
        const lv = window.SETTINGS.levels;
        if (lv.length === 1) return lv[0];
        const v = document.getElementById('sel-level').value;
        return lv.includes(v) ? v : null;
    }

    // Gizlilik notu: misafirken "Giriş Yap" önce bu notu açar, giriş "Google ile devam et" ile yapılır
    window.openPrivacy = function(forLogin) {
        document.getElementById('lp-text').innerHTML = window.t('privacyHtml');
        document.getElementById('btn-google-continue').style.display = (forLogin || window.IS_GUEST !== false) ? 'inline-flex' : 'none';
        document.getElementById('login-pop').classList.add('open');
    };
    window.closePrivacy = function() { document.getElementById('login-pop').classList.remove('open'); };
    document.addEventListener('mousedown', (e) => {
        if (!e.target.closest('#login-pop') && !e.target.closest('#btn-google-login') && !e.target.closest('.pm-link')) window.closePrivacy();
    });

    // Akıllı Filtre'deki eğitim menüsü: sadece birden fazla seviye işaretliyse görünür
    function renderLevelSelect() {
        const sel = document.getElementById('sel-level');
        const lv = window.SETTINGS.levels;
        const prev = sel.value || localStorage.getItem("dam_level") || "";
        sel.innerHTML = `<option value="" disabled>${window.t('pickLevel')}</option>` +
            lv.map(l => `<option value="${l}">${window.t('lv' + l)}</option>`).join('');
        sel.value = lv.includes(prev) ? prev : "";
        sel.style.display = lv.length > 1 ? 'block' : 'none';
        sel.classList.remove('need');
        renderSubjects();
    }

    // Bölüm listesi seçili seviyede ders olan branşlardan oluşur
    function renderSubjects() {
        const sel = document.getElementById('sel-subj');
        const prev = sel.value;
        const lvl = activeLevel();
        const subs = new Set();
        RAW_DB.forEach(c => { if (lvl ? allowedIn(c, lvl) : inMyLevels(c)) subs.add(subjOf(c)); });
        sel.innerHTML = `<option value="ALL">${window.t('all')}</option>` +
            [...subs].sort().map(x => `<option value="${x}">${x}</option>`).join('');
        sel.value = subs.has(prev) ? prev : "ALL";
        // 4. sınıf / bitirme seçeneği sadece lisansta anlamlı
        document.getElementById('row-senior').style.display = (!lvl || lvl === 'LS') ? 'flex' : 'none';
    }

    function init() {
        window.applyLang();
        window.setSync('local');
        renderLevelSelect();
        document.getElementById('sel-level').addEventListener('change', (e) => {
            localStorage.setItem("dam_level", e.target.value);
            e.target.classList.remove('need');
            renderSubjects();
            if (RESULT_LIST.length) runFilter();
        });
        document.getElementById('db-stat').innerText = `v14 • ${RAW_DB.length}`;
        
        const isSeniorPref = localStorage.getItem("dam_show_senior") === "true";
        const chk = document.getElementById('chk-senior');
        if(chk) {
            chk.checked = isSeniorPref;
            chk.addEventListener('change', (e) => {
                localStorage.setItem("dam_show_senior", e.target.checked);
                runFilter(); 
            });
        }
        
        // Gün seçimi
        const chkDays = document.getElementById('chk-days');
        const picker = document.getElementById('day-picker');
        const savedDays = JSON.parse(localStorage.getItem("dam_days") || "[]");
        picker.querySelectorAll('input').forEach(inp => {
            inp.checked = savedDays.includes(inp.value);
            inp.addEventListener('change', () => {
                localStorage.setItem("dam_days", JSON.stringify(getSelectedDays()));
                if (chkDays.checked) runFilter();
            });
        });
        chkDays.addEventListener('change', () => {
            picker.classList.toggle('open', chkDays.checked);
            runFilter();
        });

        initResizers();
        document.body.classList.add('view-list');

        // İlk ziyaret: siteyi kullanmadan önce tercihler ekranı
        if (!localStorage.getItem("dam_onboarded")) window.openPrefs(true);

        const guest = window.loadLocalProg(window.GUEST_KEY);
        if (guest) window.MY_PROG = guest;
        refreshUI();
    }

    function getSelectedDays() {
        return [...document.querySelectorAll('#day-picker input:checked')].map(i => i.value);
    }

    // ---- Boyutlandırılabilir paneller ----
    function initResizers() {
        const root = document.documentElement;
        const savedW = parseInt(localStorage.getItem("dam_sidebar_w"));
        const savedH = parseInt(localStorage.getItem("dam_net_h"));
        if (savedW) root.style.setProperty('--sidebar-width', savedW + 'px');
        if (savedH) root.style.setProperty('--net-height', savedH + 'px');

        const refit = () => { if (window.NETWORK) { window.NETWORK.redraw(); window.NETWORK.fit(); } };

        function makeDraggable(handle, axis, onMove, onEnd, onReset) {
            handle.addEventListener('pointerdown', (e) => {
                e.preventDefault();
                handle.setPointerCapture(e.pointerId);
                handle.classList.add('dragging');
                document.body.classList.add('resizing', axis);
                const move = (ev) => onMove(ev);
                const up = () => {
                    handle.removeEventListener('pointermove', move);
                    handle.classList.remove('dragging');
                    document.body.classList.remove('resizing', axis);
                    onEnd();
                };
                handle.addEventListener('pointermove', move);
                handle.addEventListener('pointerup', up, { once: true });
                handle.addEventListener('pointercancel', up, { once: true });
            });
            handle.addEventListener('dblclick', onReset);
        }

        const sidebarHandle = document.getElementById('resizer-sidebar');
        makeDraggable(sidebarHandle, 'col', (e) => {
            const w = Math.min(Math.max(e.clientX, 260), window.innerWidth * 0.7);
            root.style.setProperty('--sidebar-width', Math.round(w) + 'px');
        }, () => {
            localStorage.setItem("dam_sidebar_w", parseInt(getComputedStyle(document.getElementById('sidebar')).width));
            refit();
        }, () => {
            root.style.removeProperty('--sidebar-width'); localStorage.removeItem("dam_sidebar_w"); refit();
        });

        const netHandle = document.getElementById('resizer-net');
        makeDraggable(netHandle, 'row', (e) => {
            const main = document.getElementById('main').getBoundingClientRect();
            const h = Math.min(Math.max(e.clientY - main.top, 60), main.height - 120);
            root.style.setProperty('--net-height', Math.round(h) + 'px');
        }, () => {
            localStorage.setItem("dam_net_h", Math.round(document.getElementById('network').getBoundingClientRect().height));
            refit();
        }, () => {
            root.style.removeProperty('--net-height'); localStorage.removeItem("dam_net_h"); refit();
        });
    }

    // ---- Mobil görünüm (Dersler / Harita / Program) ----
    const isMobile = () => window.matchMedia('(max-width: 768px)').matches;
    window.setView = function(view) {
        document.body.classList.remove('view-list', 'view-map', 'view-program');
        document.body.classList.add('view-' + view);
        document.querySelectorAll('.mnav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === view));
        hideNodeSheet();
        if (view === 'map' && window.NETWORK) setTimeout(() => { window.NETWORK.redraw(); window.NETWORK.fit(); }, 50);
    };
    function hideNodeSheet() { document.getElementById('node-sheet').classList.remove('open'); document.body.classList.remove('sheet-open'); SHEET_ID = null; }
    let SHEET_ID = null;

    function openNodeSheet(id, confs, x, y) {
        const c = window.MY_PROG[id]; if (!c) return;
        const deck = getDecks().find(d => d[0].id === id) || [c];
        const sheet = document.getElementById('node-sheet');
        const isConf = confs.has(c.id);
        sheet.innerHTML = '';
        sheet.appendChild(buildTooltip(deck, confs));
        const actions = document.createElement('div');
        actions.className = 'sheet-actions';
        actions.innerHTML = `<button class="sa-remove">${window.t(deck.length > 1 ? 'removeFirst' : 'remove')}</button>`;
        actions.querySelector('.sa-remove').onclick = () => { hideNodeSheet(); window.remove(id); };
        sheet.appendChild(actions);
        sheet.style.borderLeftColor = isConf ? 'var(--red)' : 'var(--blue)';
        // Masaüstünde tıklanan noktanın yanına yerleştir, ekrandan taşırma
        const W = 270, H = 230;
        sheet.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - W - 8)) + 'px';
        sheet.style.top = Math.max(8, Math.min(y + 14, window.innerHeight - H - 8)) + 'px';
        sheet.classList.add('open');
        document.body.classList.add('sheet-open');
        SHEET_ID = id;
    }

    // Esc: kartı kapat • Delete/Backspace: seçili baloncuğun dersini kaldır
    document.addEventListener('keydown', (e) => {
        if (e.target.matches('input, select, textarea')) return;
        if (e.key === 'Escape') hideNodeSheet();
        if ((e.key === 'Delete' || e.key === 'Backspace') && window.NETWORK) {
            const sel = window.NETWORK.getSelectedNodes();
            const id = SHEET_ID || sel[0];
            if (id && window.MY_PROG[id]) { e.preventDefault(); hideNodeSheet(); window.remove(id); }
        }
    });
    // Kart dışına tıklanınca kapansın (ağ alanı kendi click olayıyla yönetiyor)
    document.addEventListener('mousedown', (e) => {
        if (!e.target.closest('#node-sheet') && !e.target.closest('#network')) hideNodeSheet();
    });

    window.setMode = function(mode) {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        if (mode === 'search') {
            document.querySelectorAll('.tab')[0].classList.add('active');
            document.getElementById('panel-search').classList.add('active');
        } else {
            document.querySelectorAll('.tab')[1].classList.add('active');
            document.getElementById('panel-filter').classList.add('active');
        }
    }

    let debounce;
    document.getElementById('inp-search').addEventListener('input', (e) => {
        clearTimeout(debounce);
        const val = e.target.value.toUpperCase().trim();
        if (val.length < 2) { if(RESULT_LIST.length > 0) clearResults(); return; }
        debounce = setTimeout(() => {
            const hits = [];
            for (let i = 0; i < RAW_DB.length; i++) {
                const c = RAW_DB[i];
                if (!window.MY_PROG[c.id] && inMyLevels(c) && (c.k.includes(val) || c.id.includes(val) || c.n.toUpperCase().includes(val))) {
                    hits.push(c);
                    if (hits.length >= 50) break;
                }
            }
            showResults(hits);
        }, 300);
    });

    window.runFilter = function() {
        const lvl = activeLevel();
        if (!lvl) {   // birden fazla seviye işaretli ama seçim yapılmamış
            const sl = document.getElementById('sel-level');
            sl.classList.add('need'); sl.focus();
            return;
        }
        const subj = document.getElementById('sel-subj').value;
        const clean = document.getElementById('chk-clean').checked;
        const chkSenior = document.getElementById('chk-senior');
        const showSenior = chkSenior ? chkSenior.checked : false;
        
        const chkOnline = document.getElementById('chk-online');
        const onlyOnline = chkOnline ? chkOnline.checked : false;

        const loader = document.getElementById('loading');
        loader.style.display = 'block';

        setTimeout(() => {
            let hits = [];
            if (subj === "ALL") hits = RAW_DB; else hits = RAW_DB.filter(c => subjOf(c) === subj);
            
            hits = hits.filter(c => !window.MY_PROG[c.id] && allowedIn(c, lvl));

            if (!showSenior && lvl === 'LS') hits = hits.filter(c => c.lv4 !== true);

            if (document.getElementById('chk-days').checked) {
                const days = getSelectedDays();
                hits = hits.filter(c => matchesDayFilter(c, days));
            }

            if (onlyOnline) {
                hits = hits.filter(c => {
                    const m = (c.m || "").toUpperCase();
                    return m.includes("VIRTUAL") || m.includes("SANAL");
                });
            }

            if (clean) {
                 // Destelerin 1. tercihleriyle çakışmayanlar (aynı dersin başka şubesi her zaman gösterilir)
                 const tops = getDecks().map(d => d[0]);
                 if (tops.length > 0) hits = hits.filter(cand => !tops.some(t => t.k !== cand.k && overlaps(cand, t)));
            }
            
            showResults(hits.slice(0, 1000));
            loader.style.display = 'none';
        }, 50);
    }

    function showResults(data) {
        RESULT_LIST = data;
        document.getElementById('area-results').style.display = 'block';
        renderResultList();
    }

    window.clearResults = function() {
        RESULT_LIST = [];
        document.getElementById('area-results').style.display = 'none';
        document.getElementById('inp-search').value = "";
    }

    // ================= Program: desteler ve öncelik sırası =================
    // Her dersin "o" alanı global sıra numarasıdır. Aynı ders koduna (c.k) sahip CRN'ler bir DESTE oluşturur.
    // Destelerin sırası = ders önceliği (destenin en küçük o'su), deste içi sıra = şube tercihi.
    const overlaps = (a, b) => a.s.some(s1 => b.s.some(s2 => s1.d === s2.d && Math.max(s1.b, s2.b) < Math.min(s1.e, s2.e)));

    function getDecks() {
        const list = Object.values(window.MY_PROG).sort((a, b) => (a.o ?? 1e9) - (b.o ?? 1e9));
        const map = new Map();
        list.forEach(c => { if (!map.has(c.k)) map.set(c.k, []); map.get(c.k).push(c); });
        return [...map.values()];
    }
    function renumber(decks) {
        let i = 0;
        decks.forEach(d => d.forEach(c => { window.MY_PROG[c.id].o = i++; }));
    }

    // OBS'ye yazılacak CRN sırası: tur tur — önce her destenin 1. tercihi (ders önceliğine göre),
    // sonra 2. tercihler... Böylece kutu sınırı dolsa bile her ders en az bir kez denenir.
    function buildCrnOrder(decks) {
        const out = [];
        const maxLen = Math.max(0, ...decks.map(d => d.length));
        for (let r = 0; r < maxLen; r++) decks.forEach(d => { if (d[r]) out.push(d[r].id); });
        return out;
    }

    window.add = function(id) {
        const c = RAW_DB.find(x => x.id === id);
        if (c) {
            const maxO = Math.max(-1, ...Object.values(window.MY_PROG).map(x => x.o ?? -1));
            window.MY_PROG[id] = { ...JSON.parse(JSON.stringify(c)), o: maxO + 1 };   // aynı kod varsa destesinin sonuna girer
            RESULT_LIST = RESULT_LIST.filter(x => x.id !== id);
            if(RESULT_LIST.length === 0) window.clearResults(); else renderResultList();
            window.refreshUI();
            window.triggerSave();
        }
    }

    window.remove = function(id) {
        delete window.MY_PROG[id];
        renumber(getDecks());
        window.refreshUI();
        window.triggerSave();
    }

    window.refreshUI = function() {
        // Eski kayıtlarda sıra yoksa eklenme sırasına göre ver
        if (Object.values(window.MY_PROG).some(c => c.o === undefined)) {
            Object.values(window.MY_PROG).forEach((c, i) => { if (c.o === undefined) c.o = 1000 + i; });
            renumber(getDecks());
        }
        const decks = getDecks();
        const confs = analyzeConflicts(decks);
        renderProgramList(decks, confs);
        drawNetwork(decks, confs);
        drawSchedule(decks, confs);
        updateBookmarklet(decks);
        document.getElementById('mnav-count').innerText = decks.length ? decks.length : '';
    }

    function createCard(c, context) {
        const el = document.createElement('div');
        el.className = 'card RESULT';
        el.id = `card-${c.id}`;
        const joins = Object.values(window.MY_PROG).some(x => x.k === c.k);
        el.innerHTML = `<div class="card-header-row"><div><span class="c-code">${c.k}</span> <span class="c-crn">${c.id}</span></div>
            <button class="c-action c-add ${joins ? 'join' : ''}" onclick="add('${c.id}')">${window.t(joins ? 'addToDeck' : 'add')}</button></div>
            <div class="card-body-row"><div class="c-name">${c.n}</div><div class="c-prof">👨‍🏫 ${c.i}</div>
            <div class="crn-time">${slotText(c, ' · ')}</div></div>`;
        return el;
    }
    function slotText(c, sep) {
        return (c.s || []).length ? c.s.map(sl => `${window.t('daysShort')[sl.d] || sl.d} ${fmtTime(sl.b)}–${fmtTime(sl.e)}${sl.bi ? ' · ' + sl.bi : ''}`).join(sep) : window.t('noTime');
    }

    function renderResultList() {
        const div = document.getElementById('list-results'); div.innerHTML = "";
        RESULT_LIST.forEach(c => div.appendChild(createCard(c, 'RESULT')));
        // Arama/filtre hiç ders bulamadıysa
        if (!RESULT_LIST.length) div.innerHTML = `<div class="empty-state">${window.t('noResults')}</div>`;
    }

    let DECK_SORTABLES = [];
    function renderProgramList(decks, confs) {
        const div = document.getElementById('list-program'); div.innerHTML = "";
        DECK_SORTABLES.forEach(x => x.destroy()); DECK_SORTABLES = [];
        if (decks.length === 0) { div.innerHTML = `<div class="empty-state">${window.t('empty')}</div>`; return; }
        decks.forEach((deck, di) => {
            const top = deck[0];
            const el = document.createElement('div');
            el.className = 'deck' + (deck.length > 1 ? ' multi' : '') + (confs.has(top.id) ? ' CONFLICT' : '');
            el.dataset.k = top.k;
            el.innerHTML = `
                <div class="deck-head">
                    <span class="drag deck-drag" title="${window.t('dragDeck')}">⠿</span>
                    <span class="deck-rank">#${di + 1}</span>
                    <div class="deck-title"><span class="c-code">${escapeHtml(top.k)}</span><div class="c-name">${escapeHtml(top.n)}</div></div>
                    ${deck.length > 1 ? `<span class="deck-count">${window.t('sections', deck.length)}</span>` : ''}
                </div>
                <div class="crn-list"></div>`;
            const list = el.querySelector('.crn-list');
            deck.forEach((c, i) => {
                const row = document.createElement('div');
                row.className = 'crn-row' + (i === 0 ? ' first' : '') + (confs.has(c.id) ? ' CONFLICT' : '');
                row.id = `card-${c.id}`;
                row.dataset.id = c.id;
                row.innerHTML = `
                    ${deck.length > 1 ? `<span class="drag crn-drag" title="${window.t('dragCrn')}">⠿</span><span class="crn-pref">${window.t('pref', i + 1)}</span>` : ''}
                    <span class="c-crn" style="margin:0">${c.id}</span>
                    <div class="crn-info"><div class="c-prof">👨‍🏫 ${escapeHtml(c.i || '-')}</div><div class="crn-time">${slotText(c, ' · ')}</div></div>
                    <button class="btn-del" onclick="remove('${c.id}')">×</button>`;
                list.appendChild(row);
            });
            if (deck.length > 1) DECK_SORTABLES.push(Sortable.create(list, { handle: '.crn-drag', animation: 150, onEnd: onReorder }));
            div.appendChild(el);
        });
        DECK_SORTABLES.push(Sortable.create(div, { handle: '.deck-drag', animation: 150, onEnd: onReorder }));
    }

    // Sürükleme bitince yeni sırayı DOM'dan oku
    function onReorder() {
        const decks = [...document.querySelectorAll('#list-program .deck')].map(d =>
            [...d.querySelectorAll('.crn-row')].map(r => window.MY_PROG[r.dataset.id]).filter(Boolean));
        renumber(decks);
        setTimeout(() => { window.refreshUI(); window.triggerSave(); }, 0);
    }

    // Gerçek çakışma: destelerin 1. tercihleri arasında. Yedek şube başka bir destenin 1. tercihiyle çakışıyorsa o yedek işaretlenir.
    // Aynı destedeki şubeler birbirinin alternatifi olduğu için çakışma sayılmaz.
    function analyzeConflicts(decks) {
        const confs = new Set(); const tops = decks.map(d => d[0]);
        for (let i = 0; i < tops.length; i++) for (let j = i + 1; j < tops.length; j++)
            if (overlaps(tops[i], tops[j])) { confs.add(tops[i].id); confs.add(tops[j].id); }
        decks.forEach((d, di) => d.slice(1).forEach(alt => {
            if (tops.some((t, ti) => ti !== di && overlaps(alt, t))) confs.add(alt.id);
        }));
        return confs;
    }

    function drawSchedule(decks, confs) {
        const grid = document.getElementById('grid'); grid.innerHTML = '<div class="g-head"></div>';
        DAYS.forEach(d => grid.innerHTML += `<div class="g-head">${window.t('days')[d]}</div>`);
        for(let i=0; i<26; i++) {
            let h = 8 + Math.floor(i/2), m = i%2===0 ? "00" : "30", row = i + 2;
            if(m==="00") grid.innerHTML += `<div class="g-time" style="grid-row:${row}">${h}:${m}</div>`;
            grid.innerHTML += `<div class="g-line" style="grid-row:${row}"></div>`;
        }
        // 1. tercihler dolu kutu, yedek şubeler kesikli "hayalet" kutu; aynı destenin kutuları birlikte vurgulanır
        let allSlots = [];
        decks.forEach(d => d.forEach((c, rank) => c.s.forEach(s => allSlots.push({ ...s, c, rank, size: d.length }))));
        allSlots.sort((a, b) => (a.rank > 0) - (b.rank > 0) || (a.b - b.b) || a.c.id.localeCompare(b.c.id));
        let placed = [];
        allSlots.forEach(slot => {
            const c = slot.c;
            const dayIdx = DAYS.indexOf(slot.d); if(dayIdx === -1) return;
            let overlap = 0;
            placed.forEach(p => { if(p.d === slot.d && Math.max(p.b, slot.b) < Math.min(p.e, slot.e)) overlap++; });
            const start = Math.round((slot.b - 8) * 2) + 2, end = Math.round((slot.e - 8) * 2) + 2, col = dayIdx + 2;
            const div = document.createElement('div');
            div.className = `box ${slot.rank > 0 ? 'ALT' : (slot.size > 1 ? 'deck-top' : '')} ${confs.has(c.id) ? 'CONFLICT' : ''}`;
            div.dataset.k = c.k;
            div.style.gridRow = `${start} / ${end}`; div.style.gridColumn = col;
            div.style.marginLeft = (overlap * 10) + "px"; div.style.marginTop = (overlap * 10) + "px";
            div.style.width = `calc(100% - ${overlap * 10}px)`; div.style.zIndex = (slot.rank > 0 ? 5 : 10) + overlap;
            div.title = `${c.k} · ${c.id} · ${window.t('pref', slot.rank + 1)}`;
            const badge = slot.rank > 0 ? `<span class="box-badge">${window.t('pref', slot.rank + 1)}</span>`
                        : (slot.size > 1 ? `<span class="box-badge">×${slot.size}</span>` : '');
            div.innerHTML = `
                <div class="box-close" onclick="event.stopPropagation(); window.remove('${c.id}')">×</div>
                <div style="font-weight:bold; margin-right:10px">${c.k}${badge} <span style="font-size:9px; color:#ddd; opacity:0.8">(${c.id})</span></div>
                <div style="opacity:0.8">${c.n.substring(0,15)}</div>`;
            div.addEventListener('mouseenter', () => grid.querySelectorAll('.box').forEach(b => b.classList.toggle('hl', b.dataset.k === c.k && slot.size > 1)));
            div.addEventListener('mouseleave', () => grid.querySelectorAll('.box.hl').forEach(b => b.classList.remove('hl')));
            grid.appendChild(div); placed.push(slot);
        });
    }

    function drawNetwork(decks, confs) {
        const nodes = [], edges = [];
        const tops = decks.map(d => d[0]);
        decks.forEach(d => {
            const c = d[0], isConf = confs.has(c.id);
            nodes.push({ id: c.id, label: c.k + (d.length > 1 ? `  ×${d.length}` : ''), title: buildTooltip(d, confs),
                color: { background: isConf ? "#ff4d4d" : "#2e7d32", border: "#fff" }, shape: "ellipse",
                borderWidth: d.length > 1 ? 3 : 1, font: { color: "white", face: "Inter" } });
        });
        for (let i = 0; i < tops.length; i++) for (let j = i + 1; j < tops.length; j++)
            if (overlaps(tops[i], tops[j])) edges.push({ from: tops[i].id, to: tops[j].id, color: { color: "#ff4d4d" }, dashes: true });
        if(window.NETWORK) window.NETWORK.destroy();
        if (SHEET_ID && !window.MY_PROG[SHEET_ID]) hideNodeSheet();
        window.NETWORK = new vis.Network(document.getElementById('network'), {nodes:new vis.DataSet(nodes), edges:new vis.DataSet(edges)}, {physics:{stabilization:false}, interaction:{hover:true, tooltipDelay:120}});
        // Tooltip kenar rengini ders durumuna göre ayarla
        window.NETWORK.on('hoverNode', (p) => {
            const tip = document.querySelector('#network .vis-tooltip');
            const c = window.MY_PROG[p.node];
            if (tip && c) tip.className = 'vis-tooltip tip-' + (confs.has(c.id) ? 'CONFLICT' : 'SABIT');
        });
        window.NETWORK.on('blurNode', hideNetTooltip);
        // Baloncuğa tıklayınca (mobilde dokununca) işlem kartı: deste bilgisi + Kaldır
        window.NETWORK.on('click', (p) => {
            const c = p.nodes.length ? window.MY_PROG[p.nodes[0]] : null;
            if (!c) { hideNodeSheet(); return; }
            hideNetTooltip();
            const r = document.getElementById('network').getBoundingClientRect();
            openNodeSheet(c.id, confs, r.left + p.pointer.DOM.x, r.top + p.pointer.DOM.y);
        });
    }

    // Kart sadece hover süresince görünür; fare ağ alanından çıkınca da kapanır
    function hideNetTooltip() {
        const tip = document.querySelector('#network .vis-tooltip');
        if (tip) tip.style.visibility = 'hidden';
    }
    document.getElementById('network').addEventListener('mouseleave', hideNetTooltip);

    // Baloncuğun üstüne gelince gösterilen ders kartı (sol menüdeki kartla aynı bilgiler)
    function buildTooltip(deck, confs) {
        const c = deck[0], isConf = confs.has(c.id);
        const el = document.createElement('div');
        const color = isConf ? 'var(--red)' : 'var(--blue)';
        const alts = deck.length > 1
            ? `<div class="tip-deck">${deck.map((x, i) => `${i === 0 ? '<b>' : ''}${window.t('pref', i + 1)}: ${x.id} · ${escapeHtml(x.i || '-')}${i === 0 ? '</b>' : ''}`).join('<br>')}</div>` : '';
        el.innerHTML = `
            <div class="card-header-row"><div><span class="c-code">${escapeHtml(c.k)}</span> <span class="c-crn">${escapeHtml(c.id)}</span></div>
                <span class="tip-badge" style="color:${color}">${isConf ? window.t('conflict') : (deck.length > 1 ? window.t('sections', deck.length) : '✓')}</span></div>
            <div class="card-body-row">
                <div class="c-name">${escapeHtml(c.n)}</div>
                <div class="c-prof">👨‍🏫 ${escapeHtml(c.i || '-')}</div>
                <div class="tip-slots">${slotText(c, '<br>')}</div>
                ${alts}
            </div>`;
        return el;
    }

    function updateBookmarklet(decks) {
        const order = buildCrnOrder(decks);
        const list = order.map(id => `"${id}"`).join(",");
        const code = `javascript: !function(){var e=[${list}];let t=document.querySelectorAll("input[type='number']"),n=0;t.forEach(t=>{(function e(t){let n=window.getComputedStyle(t);if("none"===n.display||"hidden"===n.visibility)return!1;let l=t.parentElement;for(;l;){let i=window.getComputedStyle(l);if("none"===i.display||"hidden"===i.visibility)return!1;l=l.parentElement}return!0})(t)&&n<e.length&&(t.value=e[n],t.dispatchEvent(new Event("input",{bubbles:!0})),n++)}),setTimeout(function(){let e=document.querySelector('button[type="submit"]:not([disabled])');e&&e.click(),setTimeout(function(){let e=document.querySelector(".card-footer.d-flex.justify-content-end");if(e){let t=e.getElementsByTagName("button");t.length>1&&t[1].click()}},50)},50)}();`;
        const btn = document.getElementById('bm-link');
        btn.href = code;
        btn.innerText = order.length ? window.t('crnReady', order.length) : window.t('listEmpty');
        btn.title = order.length ? window.t('crnOrderTitle') + order.join(' → ') : '';
    }

    init();
</script>
</body>
</html>
"""

def build():
    data_json, bld_json, subj_json, restr_json, prog_json = process_data()
    if not data_json: return

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_template.replace("{db_placeholder}", data_json).replace("{subj_placeholder}", subj_json)
                .replace("{restr_placeholder}", restr_json).replace("{prog_placeholder}", prog_json)
                .replace("{bld_placeholder}", bld_json))
    
    print(f"✅ {OUTPUT_HTML} oluşturuldu!")

if __name__ == "__main__":
    build()