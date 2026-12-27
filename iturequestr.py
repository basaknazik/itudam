# -*- coding: utf-8 -*-
import json
import uuid
import sys
import time
from urllib.parse import quote
from bs4 import BeautifulSoup

# Selenium Kütüphaneleri
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select
from webdriver_manager.chrome import ChromeDriverManager

# Türkçe karakter sorununu çöz
sys.stdout.reconfigure(encoding='utf-8')

# --- AYARLAR ---
BASE_URL = "https://obs.itu.edu.tr/public/DersProgram"
OUTPUT_JSON = "dersler.json"
PROGRAM_JSON = "programlar.json"
BINA_JSON = "binalar.json"
OBS = "https://obs.itu.edu.tr"

# --- YARDIMCI FONKSİYONLAR ---
def clean_text(td):
    """ HTML tablosundaki hücreleri temizler ve liste yapar """
    if not td: return []
    text = td.get_text(separator="|").strip()
    return [t.strip() for t in text.split("|") if t.strip()]

def parse_time_float(time_str):
    """ '08:30/11:29' formatını -> 8.5 ve 11.48 olarak sayıya çevirir """
    if not time_str: return None, None
    
    clean = time_str.replace("-", "/").replace(" ", "").strip()
    if "/" not in clean: return None, None
    
    try:
        p = clean.split("/")
        s = p[0].replace(":", "").replace(".", "")
        e = p[1].replace(":", "").replace(".", "")
        start = int(s[:2]) + int(s[2:]) / 60.0
        end = int(e[:2]) + int(e[2:]) / 60.0
        return start, end
    except:
        return None, None

def seviye_etiketi(value, text):
    """ OBS seviye seçeneğini kısa etikete çevirir: OL / LS / LU / LU2 (tanınmazsa None). """
    t = text.lower().replace("i̇", "i")
    v = value.upper()
    if "seç" in t or "select" in t: return None
    ikinci = "2" in t or "ikinci" in t or "second" in t or "evening" in t
    if "lisansüstü" in t or ("graduate" in t and "under" not in t) or v.startswith("LU"):
        return "LU2" if ikinci else "LU"
    if "önlisans" in t or "ön lisans" in t or "associate" in t or v == "OL":
        return "OL"
    if "lisans" in t or "undergraduate" in t or v == "LS":
        return "LS"
    return None

def seviye_tara(driver, seviye_val, seviye_tag):
    """ Tek bir program seviyesindeki (LS / LU) tüm branşları tarar. """
    dersler = []
    print("⏳ Dönem bilgisi alınıyor...")
    donem_id = None
    try:
        js_donem = """
        var callback = arguments[arguments.length - 1];
        $.ajax({
            url: '/public/DersProgram/GetAktifDonemByProgramSeviye',
            data: { programSeviyeTipiAnahtari: arguments[0] },
            success: function(r) { callback(r && r.id); },
            error: function() { callback(null); }
        });
        """
        donem_id = driver.execute_async_script(js_donem, seviye_val)
        if not donem_id:
            donem_id = driver.execute_script("return $('#programSeviyeTipiId').data('donemId') || 0;")
        print(f"✅ Aktif Dönem ID: {donem_id}")
    except Exception:
        print("⚠️ Dönem ID otomatik alınamadı, manuel devam edilecek.")

    print("📋 Bölüm listesi okunuyor...")
    brans_element = driver.find_element(By.ID, "dersBransKoduId")
    hedef_branslar = []
    for opt in Select(brans_element).options:
        val = opt.get_attribute("value")
        if val:
            hedef_branslar.append((val, opt.text.strip()))

    print(f"🚀 {seviye_tag}: {len(hedef_branslar)} bölüm taranacak.")

    for index, (b_id, b_name) in enumerate(hedef_branslar):
        try:
            js_fetch = """
            var callback = arguments[arguments.length - 1];
            $.ajax({
                url: '/public/DersProgram/DersProgramSearch',
                type: 'GET',
                data: {
                    programSeviyeTipiAnahtari: arguments[2],
                    dersBransKoduId: arguments[0],
                    donemId: arguments[1]
                },
                success: function(data) { callback(data); },
                error: function() { callback(null); }
            });
            """
            html_content = driver.execute_async_script(js_fetch, b_id, donem_id, seviye_val)
            if not html_content: continue

            soup = BeautifulSoup(html_content, "html.parser")
            count = 0
            for row in soup.find_all("tr"):
                cols = row.find_all("td")
                if len(cols) < 9: continue
                try:
                    crn = cols[0].text.strip()
                    kod = cols[1].text.strip()
                    isim = cols[2].text.strip()
                    mekan = cols[3].text.strip()
                    hoca = cols[4].text.strip()
                    sinif = cols[14].text.strip() if len(cols) > 14 else ""
                    # Sondan 3. sütun: dersi alabilen programlar ("CHZ_LS, MAD_LS, ..." ya da "-" = kısıtlama yok)
                    prog_raw = cols[12].text.strip() if len(cols) > 12 else ""
                    programlar = [x.strip() for x in prog_raw.split(",") if x.strip() and x.strip() != "-"]

                    gunler = clean_text(cols[6])
                    saatler = clean_text(cols[7])
                    binalar = clean_text(cols[5])   # 6. sütun: her oturumun binası (MED, MKB, undeclared...)
                    base = {"crn": crn, "kod": kod, "isim": isim, "hoca": hoca, "programlar": programlar,
                            "mekan": mekan, "sinif": sinif, "seviye": seviye_tag}

                    if not gunler:
                        dersler.append({**base, "gun": None, "bas": None, "bit": None, "bina": binalar[0] if binalar else ""})
                        count += 1
                    else:
                        for i in range(max(len(gunler), len(saatler))):
                            g = gunler[i] if i < len(gunler) else gunler[-1]
                            s_raw = saatler[i] if i < len(saatler) else (saatler[-1] if saatler else "")
                            bas, bit = parse_time_float(s_raw)
                            b = binalar[i] if i < len(binalar) else (binalar[-1] if binalar else "")
                            dersler.append({**base, "gun": g, "bas": bas, "bit": bit, "bina": b})
                            count += 1
                except Exception: continue

            sys.stdout.write(f"\r[{seviye_tag} {index+1}/{len(hedef_branslar)}] {b_name} ({count} ders)   ")
            sys.stdout.flush()
            time.sleep(0.05)
        except Exception: continue
    return dersler

def program_listesi_cek(driver):
    """ OBS'deki program kodu listelerini (her seviye, TR + EN ad) programlar.json'a yazar. """
    sonuc = {}
    for culture, dil in (("tr-TR", "tr"), ("en-US", "en")):
        for seviye_id in range(1, 9):
            url = f"{OBS}/public/GenelTanimlamalar/ProgramKodlariList?programSeviyeTipiId={seviye_id}"
            try:
                driver.get(f"{OBS}/public/Home/SetLanguageSettings?culture={culture}&returnUrl=" +
                           quote(f"~/GenelTanimlamalar/ProgramKodlariList?programSeviyeTipiId={seviye_id}", safe=""))
                time.sleep(1)
                if "ProgramKodlariList" not in driver.current_url:
                    driver.get(url); time.sleep(1)
                soup = BeautifulSoup(driver.page_source, "html.parser")
                grup = ""
                for tr in soup.select("table tr"):
                    tds = tr.find_all("td")
                    if len(tds) == 1:
                        grup = tds[0].get_text(" ", strip=True)
                    elif len(tds) >= 2:
                        kod = tds[0].get_text(strip=True)
                        ad = tds[1].get_text(" ", strip=True)
                        if not kod: continue
                        p = sonuc.setdefault(kod, {"tr": "", "en": "", "g": "", "s": seviye_id})
                        p[dil] = ad
                        if dil == "tr" and grup: p["g"] = grup
            except Exception as e:
                print(f"⚠️ Program listesi alınamadı ({culture}, {seviye_id}): {e}")
    print(f"📚 {len(sonuc)} program kodu okundu.")
    if sonuc:
        with open(PROGRAM_JSON, "w", encoding="utf-8") as f:
            json.dump(sonuc, f, ensure_ascii=False, indent=1)

def bina_listesi_cek(driver):
    """ OBS bina kodu listesini binalar.json'a yazar: { "MED": "Merkezi Derslik Binası", ... } """
    sonuc = {}
    try:
        driver.get(f"{OBS}/public/GenelTanimlamalar/BinaKodlariList")
        time.sleep(1)
        soup = BeautifulSoup(driver.page_source, "html.parser")
        for tr in soup.select("table tr"):
            tds = tr.find_all("td")
            if len(tds) < 2: continue
            kod, ad = tds[0].get_text(strip=True), tds[1].get_text(" ", strip=True)
            if not kod: continue
            # Aynı kod birden fazla satırda olabiliyor (DZB: C, B, DG...): ilk ad yeterli değilse boş bırak
            sonuc[kod] = "" if kod in sonuc else ad
    except Exception as e:
        print(f"⚠️ Bina listesi alınamadı: {e}")
    print(f"🏢 {len(sonuc)} bina kodu okundu.")
    if sonuc:
        with open(BINA_JSON, "w", encoding="utf-8") as f:
            json.dump(sonuc, f, ensure_ascii=False, indent=1)

def main():
    print("🌍 Tarayıcı başlatılıyor...")
    
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled") 
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    
    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
    tum_dersler = []

    try:
        driver.get(BASE_URL)
        wait = WebDriverWait(driver, 30)

        seviye_select = wait.until(EC.presence_of_element_located((By.ID, "programSeviyeTipiId")))

        # Taranacak seviyeler: Önlisans (OL), Lisans (LS), Lisansüstü (LU), Lisansüstü 2. Öğretim (LU2).
        # Değerler sayfadan okunur; seviye, seçeneğin yazısından tanınır.
        seviyeler = []
        print("📋 Seviye seçenekleri:")
        for opt in Select(seviye_select).options:
            v = (opt.get_attribute("value") or "").strip()
            t = opt.text.strip()
            print(f"   value={v!r} text={t!r}")
            if not v or v == t: continue  # başlık / placeholder satırı
            tag = seviye_etiketi(v, t)
            if tag and tag not in [x[1] for x in seviyeler]:
                seviyeler.append((v, tag))
        if not seviyeler:
            print("⚠️ Seviyeler tanınamadı, sadece Lisans taranacak.")
            seviyeler = [("LS", "LS")]
        print("🎯 Taranacak:", seviyeler)

        for seviye_val, seviye_tag in seviyeler:
            print(f"\n⚙️  Seviye seçiliyor: {seviye_val}")
            try:
                seviye_select = driver.find_element(By.ID, "programSeviyeTipiId")
                Select(seviye_select).select_by_value(seviye_val)
            except Exception as e:
                print(f"⚠️ {seviye_val} seviyesi seçilemedi, atlanıyor: {e}")
                continue
            time.sleep(3)
            tum_dersler.extend(seviye_tara(driver, seviye_val, seviye_tag))

        # Program kodu listeleri (dil ayarını değiştirdiği için en sona bırakıldı)
        program_listesi_cek(driver)
        bina_listesi_cek(driver)

    except Exception as e:
        print(f"\n🔥 Genel Hata: {e}")
    
    finally:
        driver.quit()
        print(f"\n\n🏁 BİTTİ. Toplam {len(tum_dersler)} ders verisi toplandı.")
        if not tum_dersler:
            print("⚠️ Hiç ders toplanamadı; mevcut dersler.json korunuyor.")
            return
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(tum_dersler, f, ensure_ascii=False, indent=4)
        print(f"💾 {OUTPUT_JSON} başarıyla oluşturuldu.")

if __name__ == "__main__":
    main()