import streamlit as st
import streamlit.components.v1 as components
import math
import io
import urllib.parse
import requests
import pydicom
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches

st.markdown("""<div style="background: #FFF3CD; border: 1px solid #D4AF37; border-left: 5px solid #D4AF37; padding: 10px 14px; border-radius: 10px; color: #000000; font-size: 13.5px;"><b>⚠️ Disclaimer:</b> This app is For educational purposes only. Not for clinical use, diagnosis, or treatment decisions.</div>""", unsafe_allow_html=True) 


if "messages" not in st.session_state:
    st.session_state.messages = []
st.set_page_config(
    page_title="Virtual RT Mirror | Radiotherapy Simulation",
    page_icon="🩻",
    layout="wide",
    initial_sidebar_state="collapsed"
)

page = st.segmented_control("🩻", [" RT Mirror - Main App", "👩🏻‍⚕️ AI Tutor"], default=" RT Mirror - Main App", key="top_app_tabs")

if page == "👩🏻‍⚕️ AI Tutor":
    st.title("👩🏻‍⚕️ AI Tutor")
    st.caption("Ask anything about RT /کے بارے میں کچھ بھی پوچھیں RT")

    # ================= FULL OFFLINE BRAIN - CT SIM + TPS + LINAC + COBALT-60 + RT BASIC =================
    OFFLINE_BRAIN = {
        # --- CT SIM ---
        "ct sim": "CT Sim wo CT hai jo treatment planning ke liye hota hai. Is me patient ko treatment wali position me letaya jata hai. Isi CT se TPS me plan banta hai. Is me laser, flat couch aur immobilization use hota hai.",
        "simulation": "Simulation me patient ki treatment position fix ki jati hai, CT liya jata hai, aur skin par marks lagaye jate hain. Is ke bina plan nahi banta.",
        "immobilization": "Immobilization me patient ko hilne se roka jata hai. Example: Thermoplastic mask, Vac bag, Breast board, Knee rest.",
        "mask": "Mask thermoplastic ka hota hai, garam pani me narm kar ke chehre par lagaya jata hai, thanda hone par hard ho jata hai. Head and Neck ke patient ke liye use hota hai.",
        "vac bag": "Vac Bag me hawa nikal kar patient ke shape jaisa hard cushion bana diya jata hai. Pelvis aur abdomen ke liye use hota hai.",
        "breast board": "Breast Board par breast ke patient ko letaya jata hai, haath upar karke. Is se position har roz same rehti hai.",
        "flat couch": "Flat Couch CT Sim me hota hai, diagnostic CT ke curved couch jaisa nahi hota. Treatment couch bhi flat hota hai, is liye Sim me bhi flat chahiye.",
        "laser system": "Laser System CT Sim me 3 laser hote hain - 2 side aur 1 upar. In se isocenter mark kiya jata hai.",
        "tattoo": "Tattoo skin par chota sa permanent dot hai jo har roz ki position ke liye lagaya jata hai. 3 tattoos lagte hain.",
        "slice thickness": "Slice Thickness CT ki ek tasveer ki motai hai. RT me 3 mm ya 5 mm hoti hai. Choti slice ka matlab zyada detail.",
        "contrast": "Contrast CT me injection hai jo tumour ko zyada saaf dikhata hai. Example: IV contrast se tumour highlight hota hai.",
        "4d ct": "4D CT me breathing ke saath tumour ki movement dekhi jati hai. Lung ke patient ke liye hota hai.",
        "dibh": "DIBH Deep Inspiration Breath Hold hai. Breast ke patient saans bhar kar rokte hain, is se heart door ho jata hai aur heart ko dose kam milti hai.",
        "fiducial": "Fiducial gold ke chote marker hain jo prostate me lagaye jate hain taake IGRT me tumour ki position pata chale.",
        "fusion": "Fusion me CT ko MRI ya PET ke saath milaya jata hai taake tumour zyada saaf nazar aaye. Example: Brain me CT + MRI fusion.",
        "setup error": "Setup Error har roz ki position me thoda farq hai. Isi ke liye PTV margin diya jata hai.",
        # --- TPS ---
        "tps": "TPS Treatment Planning System hai, computer software hai jo dose calculate karta hai. Is me CT import hota hai, contouring hoti hai, beam lagaye jate hain, aur dose calculate hoti hai. Example: Eclipse, Monaco, RayStation.",
        "eclipse": "Eclipse Varian ka TPS hai, sab se zyada use hota hai. Is me AAA aur Acuros algorithm hota hai.",
        "monaco": "Monaco Elekta ka TPS hai, is me Monte Carlo algorithm hota hai, bahut accurate hai.",
        "contouring": "Contouring me CT par tumour aur normal organs ko draw kiya jata hai. GTV, CTV, PTV aur OAR isi me bante hain.",
        "gtv": "GTV Gross Tumour Volume hai, jo CT par nazar aane wala tumour hai.",
        "ctv": "CTV Clinical Target Volume hai, GTV plus wo area jahan microscopic cancer ho sakta hai.",
        "ptv": "PTV Planning Target Volume hai, CTV plus setup error aur movement ke liye margin. Is par dose prescribe hoti hai. Example: CTV + 5 mm = PTV.",
        "itv": "ITV Internal Target Volume hai, CTV plus breathing movement ke liye margin. Lung me use hota hai.",
        "oar": "OAR Organ At Risk hai, wo normal organ jo bachana hai. Example: Spinal cord, Heart, Lungs, Parotid.",
        "prv": "PRV Planning Risk Volume hai, OAR plus margin. Jaise PTV tumour ke liye, waise PRV organ ke liye.",
        "gantry angle": "Gantry Angle batata hai gantry kis angle par hai. 0 degree upar, 90 degree side, 180 degree neeche.",
        "beam energy": "Beam Energy batati hai beam kitni powerful hai. Example: 6 MV, 10 MV, 15 MV. Deep tumour ke liye zyada energy.",
        "algorithm": "Algorithm wo formula hai jo TPS dose calculate karne ke liye use karta hai. Example: Pencil Beam, AAA, Monte Carlo.",
        "monte carlo": "Monte Carlo sab se accurate algorithm hai, ye million particles ko simulate karta hai, lekin time zyada leta hai.",
        "aaa": "AAA Anisotropic Analytical Algorithm hai, Varian ka algorithm, Pencil Beam se zyada accurate hai.",
        "dvh": "DVH Dose Volume Histogram hai. Ye graph batata hai kitne volume ko kitni dose mili. TPS me isi se plan check hota hai.",
        "mu": "MU Monitor Unit hai, machine ki apni unit. TPS batata hai kitne MU dene hain. 1 MU = 1 cGy.",
        "optimization": "Optimization IMRT aur VMAT me hota hai. Computer khud beam ki intensity ko behtar banata hai taake PTV ko poori dose mile aur OAR bache.",
        "isodose": "Isodose curve wo line hai jahan dose barabar hoti hai. Example: 95% isodose line PTV ko cover karti hai.",
        "quantec": "QUANTEC normal organs ki dose ki had batata hai. Example: Spinal cord 45 Gy, Brain stem 54 Gy, Heart 26 Gy, Parotid 26 Gy, Lungs V20 30% se kam.",
        "hot spot": "Hot Spot wo jagah hai jahan dose zyada chali gayi. Example: 107% se zyada dose hot spot hai.",
        "cold spot": "Cold Spot wo jagah hai jahan dose kam gayi. Tumour me cold spot nahi hona chahiye.",
        # --- LINAC ---
        "linac": "LINAC Linear Accelerator hai. Ye electron ko microwave se tez kar ke high energy X-ray banata hai. Ye deep tumour ko theek nishane par marta hai. Example: Prostate cancer ka ilaj 6 MV LINAC se hota hai.",
        "waveguide": "Waveguide ek lambi tube hai jis me microwave se electron ko tez kiya jata hai. Is me electron 99% light ki speed tak jata hai.",
        "magnetron": "Magnetron microwave banata hai jo electron ko tez karta hai. Low energy LINAC me use hota hai.",
        "klystron": "Klystron bhi microwave banata hai, high energy LINAC me use hota hai, 10 MV se upar.",
        "bending magnet": "Bending Magnet electron ko 90 ya 270 degree par morhta hai taake wo target par lage.",
        "target": "Target Tungsten ka hota hai, is par electron takra kar X-ray banata hai.",
        "flattening filter": "Flattening Filter beam ko flat karta hai taake beech aur kinare par dose barabar ho.",
        "fff": "FFF Flattening Filter Free hai. Is me filter nahi hota, dose rate bahut zyada hoti hai, treatment fast hota hai, SRS me use hota hai.",
        "ion chamber": "Ion Chamber LINAC me dose ko measure karta hai. Ye MU ko control karta hai. 2 ion chamber hote hain safety ke liye.",
        "mlc": "MLC Multi-Leaf Collimator hai, is me 80-120 leaves hote hain jo beam ki shape tumour jaisi banate hain. Is se IMRT aur VMAT hota hai.",
        "collimator": "Collimator beam ki size ko control karta hai. Is me jaws aur MLC hote hain.",
        "gantry": "Gantry LINAC ka wo hissa hai jo ghoomta hai. Is par head laga hota hai, 0 se 360 degree tak ghoomta hai.",
        "couch": "Couch wo table hai jis par patient leta hai. Ye upar neechay, aagay peechay, aur ghoom sakta hai.",
        "isocenter": "Isocenter wo point hai jahan saari beams milti hain, gantry aur collimator ka centre. Is par tumour ko rakha jata hai. SAD 100 cm hota hai.",
        "dose rate": "Dose Rate batata hai 1 minute me kitni dose milegi. LINAC me 600 MU/min hoti hai, FFF me 2400 MU/min tak.",
        "interlock": "Interlock safety hai. Agar door khula ho ya kuch galat ho to machine band ho jati hai.",
        # --- COBALT-60 ---
        "cobalt": "Cobalt-60 ek radioactive source hai jo gamma ray deta hai. Half life 5.27 saal hai. Average energy 1.25 MeV hai. Simple, sasta aur reliable hai. Example: Palliative treatment.",
        "cobalt 60": "Cobalt-60 ek radioactive source hai jo gamma ray deta hai. Half life 5.27 saal hai. Is se 1.17 aur 1.33 MeV ki 2 gamma ray nikalti hain, average 1.25 MeV.",
        "half life": "Half Life wo time hai jis me source ki activity aadhi reh jati hai. Cobalt-60 ka half life 5.27 saal hai. Is liye har 5 saal baad source badalna parta hai.",
        "decay": "Decay me Cobalt-60 Nickel-60 me badal jata hai aur gamma ray nikalta hai. Ye process apne aap hota hai.",
        "activity": "Activity batati hai source kitna active hai. Unit Curie ya Becquerel hai. Naya source 10000 Curie ka hota hai.",
        "gamma ray": "Gamma Ray Cobalt-60 se nikalti hai. Ye photon hai, energy 1.25 MeV hoti hai.",
        "shutter": "Shutter Cobalt me ek lead ka darwaza hai jo source ko band karta hai. Treatment khatam hone par shutter band ho jata hai.",
        "cobalt vs linac": "Cobalt me gamma ray hoti hai, LINAC me X-ray. Cobalt ka penumbra zyada, Dmax kam 0.5 cm, SSD 80 cm. LINAC ka penumbra kam, Dmax zyada 1.5 cm, SSD 100 cm, dose rate zyada. Aaj kal LINAC zyada use hota hai.",
        "source change": "Source Change har 5-7 saal baad hota hai kyunki Cobalt ka half life 5.27 saal hai, activity kam ho jati hai.",
        # --- RT BASIC ---
        "radiotherapy": "Radiotherapy me high energy radiation se cancer ka ilaj kiya jata hai. Radiation cancer cell ke DNA ko kharab kar deti hai.",
        "photon": "Photon X-ray aur Gamma ray ko kehte hain. Ye deep tumour ke liye use hota hai.",
        "electron": "Electron therapy surface ke tumour ke liye hoti hai. Electron zyada door tak nahi jata. Example: Skin aur lip ka tumour.",
        "proton": "Proton therapy me proton use hota hai. Iska Bragg Peak hota hai, dose ek jagah par ruk jati hai. Bachon ke liye best hai.",
        "brachytherapy": "Brachytherapy me source ko tumour ke andar ya bilkul paas rakha jata hai. Dose sirf tumour ko milti hai. Example: Cervix cancer me HDR Brachytherapy.",
        "teletherapy": "Teletherapy me source body se door hota hai, jaise LINAC aur Cobalt. Dose bahar se di jati hai.",
        "gy": "Gray dose ki unit hai. 1 Gray = 1 Joule per kg. 1 Gy = 100 rad.",
        "fraction": "Fraction ek din ki dose hai. Aksar 2 Gy per fraction, haftay me 5 din.",
        "fractionation": "Fractionation me total dose ko chote parts me diya jata hai taake normal tissue recover kar sake. Example: 60 Gy in 30 fractions.",
        "ssd": "SSD Source to Surface Distance hai, source se skin tak ka distance. Standard SSD 100 cm hai, Cobalt me 80 cm.",
        "sad": "SAD Source to Axis Distance hai, source se isocenter tak ka distance. LINAC me SAD 100 cm hota hai.",
        "sdd": "SDD Source to Detector Distance hai, source se detector tak ka distance.",
        "penumbra": "Penumbra beam ke kinare ka dhundla hissa hai. Zyada penumbra ka matlab dose normal tissue me bhi jayegi. Cobalt ka penumbra LINAC se zyada hota hai.",
        "pdd": "PDD Percent Depth Dose hai. Ye batata hai gehraai ke saath dose kitni kam hoti hai. Dmax par 100% hoti hai.",
        "dmax": "Dmax wo depth hai jahan dose maximum hoti hai. 6 MV ke liye 1.5 cm, Cobalt ke liye 0.5 cm.",
        "inverse": "Inverse Square Law ke mutabiq dose distance ke square se kam hoti hai. Distance double to dose 4 guna kam.",
        "beer": "Beer-Lambert Law ke mutabiq I = I0 e^-mu x hota hai. Is se pata chalta hai kitni radiation absorb hui. CT me isi se image banti hai.",
        "csi": "CSI Craniospinal Irradiation hai, poore dimagh aur spine ka ilaj hai. Ye medulloblastoma me use hota hai. Junction par Hot ya Cold spot banta hai.",
        "imrt": "IMRT Intensity Modulated RT hai. Is me MLC se beam ki intensity badalti hai, dose tumour ki shape jaisi ho jati hai.",
        "vmat": "VMAT me gantry ghoomte hue dose deta hai, 360 degree par. Ye IMRT se fast hai, 2 minute me treatment ho jata hai.",
        "palliative": "Palliative treatment me cancer khatam nahi karna, sirf dard kam karna hai. Example: Bone metastasis me 8 Gy.",
        "reflection": "Reflection me light wapis mur jati hai, angle i = angle r. LINAC me 45 degree mirror light ko patient par dalta hai taake field nazar aaye.",
        "refraction": "Refraction me light ek medium se doosre me ja kar mur jati hai. Lens me refraction se focus banta hai.",
        "laser": "Laser ek seedhi roshni hai jo alignment ke liye use hoti hai. Is se patient ko theek position me rakha jata hai. Red laser 635 nm.",
        "ct": "CT Computed Tomography hai. Is me X-ray se body ki tasveer banti hai. Is se tumour ki location aur size pata chalti hai.",
        "hu": "HU Hounsfield Unit hai. Ye batata hai tissue kitna dense hai. Pani 0, Air -1000, Bone +1000.",
        "alara": "ALARA ka matlab hai dose As Low As Reasonably Achievable rakho.",
        "qa": "QA Quality Assurance hai, roz machine ko check karna taake dose theek jaye.",
        "wedge": "Wedge ek filter hai jo beam ki dose ko ek taraf se kam kar deta hai taake dose uniform ho. Angle 15, 30, 45, 60 degree hota hai.",
        "bolus": "Bolus ek tissue jaisa material hai jo skin par rakha jata hai taake skin ko bhi poori dose mile.",
    }

    def get_offline(q, lang_key):
        ql = q.lower().replace("linux","linac").replace("linex","linac").replace("quantic","quantec")
        for k, v in OFFLINE_BRAIN.items():
            if k in ql:
                if lang_key == "ur":
                    return f"تعریف یہ ہے، {v}"
                return v
        if lang_key == "ur":
            return "اچھا سوال ہے، اس میں آر ٹی کا اصول لگتا ہے، جیسے لائٹ کا ریفلیکشن یا ڈوز کا اصول۔ اور آر ٹی میں یہ اس لیے ضروری ہے تاکہ ڈوز ٹھیک ٹیومر پر جائے۔"
        return f"Good question, {q} is related to RT. It is important so dose goes to tumour and normal tissue is saved."

    # ---- 1. LANGUAGE ----
    lang_choice = st.radio("Choose Language / زبان چنیں:", ["🇺🇸 English", "🇵🇰 اردو (Urdu)", "🇵🇰 Roman Urdu"], horizontal=True)
    if "English" in lang_choice:
        speak_lang = "en-US"; rec_lang = "en-US"; lang_key = "en"
        ai_instruction = "Answer in simple English. Definition, Clinical Significance and Example. Max 120 words. Do NOT use ** or * or # or / symbols. If user says hi / how are you, reply like a friend, do NOT give Definition."
        placeholder = "Ask anything about RT - e.g. What is QUANTEC?"; voice_label = "Voice Tutor"; mic_text = "🎤 - Speak"
    elif "اردو" in lang_choice:
        speak_lang = "ur-PK"; rec_lang = "ur-PK"; lang_key = "ur"
        ai_instruction = "Jawab Urdu script me do. Pehle Tareef, phir Clinical Ahmiyat, phir Misal. Max 120 words. ** ya * ya # bilkul mat use karo. Agar user haal chaal pooche to dost ki tarah jawab do, Definition mat do."
        placeholder = "Kuch bhi poochain - Misal: QUANTEC kya hai?"; voice_label = "وائس ٹیوٹر"; mic_text = "🎤 - بولیں"
    else:
        speak_lang = "ur-PK"; rec_lang = "ur-PK"; lang_key = "roman"
        ai_instruction = "Jawab Roman Urdu me do. Pehle Definition, phir Clinical Significance, phir Example. Max 120 words. ** ya * ya # bilkul mat use karo. Agar user haal chaal pooche to dost ki tarah jawab do."
        placeholder = "Kuch bhi poochain - Misal: QUANTEC kya hai?"; voice_label = "Voice Tutor - Roman Urdu"; mic_text = "🎤 - Bolain"

    st.markdown(f"### {voice_label}")

    # ---- 2. VOICE TUTOR ----
    import json
    offline_js = json.dumps(OFFLINE_BRAIN)
    components.html(f"""
    <div style="text-align:center; background:#1a1a1a; padding:15px; border-radius:12px; border:2px solid #D4AF37;">
      <button id="micBtn" style="background:#D4AF37; padding:12px 25px; border-radius:50px; font-weight:bold; cursor:pointer;">{mic_text}</button>
      <button id="stopBtn" style="background:#ff4444; color:white; padding:10px 20px; border-radius:50px; margin-left:8px; cursor:pointer;">⏹️ Stop</button>
      <p id="youSaid" style="color:white;">You said: ---</p>
      <p id="aiSaid" style="color:#D4AF37; background:#2a2a2a; padding:10px; border-radius:8px; text-align:left;">AI Answer here...</p>
    </div>
    <script>
    const OFFLINE = {offline_js};
    const SPEAK_LANG = '{speak_lang}'; const LANG_KEY = '{lang_key}'; const AI_INST = `{ai_instruction}`;
    const micBtn=document.getElementById('micBtn'), stopBtn=document.getElementById('stopBtn');
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition; let rec=new SR(); rec.lang='{rec_lang}'; rec.interimResults=false;
    let ALL_VOICES = [];
    function loadVoices(){{ ALL_VOICES = window.speechSynthesis.getVoices(); }}
    window.speechSynthesis.onvoiceschanged = loadVoices; loadVoices();
    function cleanForSpeech(t){{ return t.replace(/\\*\\*/g,'').replace(/\\*/g,'').replace(/#/g,'').replace(/\\//g,' ya ').replace(/\\n/g,'. '); }}
    function pickVoice(){{
      if(SPEAK_LANG === 'en-US'){{ return ALL_VOICES.find(v => v.lang === 'en-US' && v.name.includes('Natural')) || ALL_VOICES.find(v => v.lang === 'en-US' && v.name.includes('Google US')) || ALL_VOICES.find(v => v.lang === 'en-US') || ALL_VOICES.find(v => v.lang.startsWith('en')); }}
      else {{ return ALL_VOICES.find(v => v.lang === 'ur-PK' && v.name.includes('Uzma')) || ALL_VOICES.find(v => v.lang === 'ur-PK' && v.name.includes('Asad')) || ALL_VOICES.find(v => v.lang === 'ur-PK') || ALL_VOICES.find(v => v.lang === 'ur'); }}
    }}
    function speak(t){{ window.speechSynthesis.cancel(); let u = new SpeechSynthesisUtterance(cleanForSpeech(t)); u.lang = SPEAK_LANG; u.rate = 0.9; u.pitch = 1.0; let v = pickVoice(); if(v) u.voice = v; window.speechSynthesis.speak(u); }}
    function getOffline(q){{ let low = q.toLowerCase().replace(/linux/gi,'linac'); for(let k in OFFLINE){{ if(low.includes(k)) return OFFLINE[k]; }} return null; }}
    micBtn.onclick=()=>{{ document.getElementById('youSaid').innerText="Listening... / Sun rahi hoon..."; micBtn.innerText="🔴 Recording..."; rec.start(); }};
    stopBtn.onclick=()=>{{ window.speechSynthesis.cancel(); try{{rec.stop();}}catch(e){{}} micBtn.innerText="{mic_text}"; }};
    rec.onresult=async(e)=>{{
      const q=e.results[0][0].transcript; document.getElementById('youSaid').innerText="You said: "+q; micBtn.innerText="{mic_text}"; document.getElementById('aiSaid').innerText="Thinking... / Soch rahi hoon...";
      let lowQ = q.toLowerCase();
      if(lowQ.includes('yaar')||lowQ.includes('kya haal')||lowQ.includes('kese ho')||lowQ.includes('kaise ho')||lowQ.includes('hi')||lowQ.includes('hello')||lowQ.includes('salam')||lowQ.includes('how are you')){{
        let g = LANG_KEY==='ur' ? 'یار میں بالکل ٹھیک ہوں، تم سناؤ؟ آج آر ٹی میں کیا پڑھنا ہے؟' : (LANG_KEY==='roman' ? 'Yaar main bilkul theek hun, tum sunao? Aaj RT me kya parhna hai?' : 'I am doing great, how are you? What do you want to learn today?');
        document.getElementById('aiSaid').innerText="AI: "+g; speak(g); return;
      }}
      const prompt=`You are Radiotherapy Physics professor. Only answer about Radiotherapy, CT Sim, TPS, LINAC, Cobalt-60, CSI, Optics. ${{AI_INST}} Question: ${{q}}`;
      try{{ const r=await fetch("https://text.pollinations.ai/"+encodeURIComponent(prompt)); let a=await r.text();
        if(!a || a.toLowerCase().includes('limit') || a.toLowerCase().includes('45') || a.length < 10){{ let off = getOffline(q); a = off ? off : 'Please ask about LINAC, QUANTEC, Penumbra, Cobalt or CSI.'; }}
        a = cleanForSpeech(a); document.getElementById('aiSaid').innerText="AI: "+a; speak(a);
      }}catch(err){{ let off = getOffline(q) || 'Network slow hai, dobara try karo.'; document.getElementById('aiSaid').innerText="AI: "+off; speak(off); }}
    }};
    rec.onerror=(e)=>{{ document.getElementById('youSaid').innerText="Mic Error: "+e.error+" - Dobara try karain"; micBtn.innerText="{mic_text}"; }};
    </script>
    """, height=300)

    # ---- 3. TEXT CHAT ----
    if "messages" not in st.session_state:
        st.session_state.messages = []
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    if prompt := st.chat_input(placeholder):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking... / Soch rahi hoon..."):
                pl = prompt.lower()
                if any(w in pl for w in ["yaar","kya haal","kese ho","kaise ho","hi","hello","salam","how are you"]):
                    if lang_key == "ur": ans = "یار میں بالکل ٹھیک ہوں، تم سناؤ؟ آج آر ٹی میں کیا پڑھنا ہے؟"
                    elif lang_key == "roman": ans = "Yaar main bilkul theek hun, tum sunao? Aaj RT me kya parhna hai?"
                    else: ans = "I am doing great, how are you? What do you want to learn today?"
                else:
                    try:
                        full_prompt = f"You are an Advanced Radiotherapy Physics professor. {ai_instruction} Question: {prompt}"
                        encoded = urllib.parse.quote(full_prompt)
                        r = requests.get(f"https://text.pollinations.ai/{encoded}", timeout=30)
                        ans = r.text.strip()
                        if not ans or "limit" in ans.lower() or "45" in ans.lower() or len(ans) < 10:
                            ans = get_offline(prompt, lang_key)
                        ans = ans.replace("**","").replace("*","").replace("#","").replace("/"," ya ")
                    except Exception:
                        ans = get_offline(prompt, lang_key)
                st.markdown(ans)
                st.session_state.messages.append({"role": "assistant", "content": ans})

    st.markdown("""<div style="background: #FFF3CD; border: 1px solid #D4AF37; border-left: 5px solid #D4AF37; padding: 10px 14px; border-radius: 10px; color: #000000; font-size: 13.5px;"><b>⚠️ Disclaimer:</b> This app is For educational purposes only. Not for clinical use, diagnosis, or treatment decisions.</div>""", unsafe_allow_html=True)
stop()
# Tutor khula ho to neeche wala Main App na chale, isse p wala NameError bhi khatam
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; background: #0A0A0A; color: #F1F1F1; }
.main { background: #0A0A0A; }
h1, h2, h3, h4 { font-family: 'Playfair Display', serif; color: #FFFFFF; }
p, label, span, div { color: #E5E5E5; }
.stRadio > div { background: #141414; padding: 8px 12px; border-radius: 10px; border: 1px solid #2A2A2A; }
.stSelectbox > div > div { border-radius: 8px !important; border: 1px solid #333333 !important; background: #141414 !important; color: white !important; }
.stSelectbox div[data-baseweb="select"] span { color: white !important; }
.stSlider > div > div > div > div { background: #D4AF37 !important; }
.stButton>button {
    border-radius: 8px !important; font-weight: 600 !important; height: 46px !important; font-size: 14px !important;
    background: #D4AF37 !important; color: #000000 !important; border: none !important;
}
.stButton>button:hover { background: #FFFFFF !important; color: #000000 !important; }
div[data-testid="stExpander"] { background: #141414; border-radius: 10px; border: 1px solid #2A2A2A; }
div[data-testid="stExpander"] p { color: #E5E5E5; }
hr { border-color: #2A2A2A; }
[data-testid="stTable"] { background: #141414; }
table { color: white !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="background: linear-gradient(135deg, #000000 0%, #111111 55%, #1E1E1E 100%); border: 1px solid #2A2A2A; border-left: 4px solid #D4AF37; padding: 28px 24px; border-radius: 14px; color: white;">
  <div style="font-family: 'Playfair Display', serif; font-size: 32px; font-weight: 700; margin: 6px 0 2px; line-height: 1.1; color: white;">Virtual RT Mirror</div>
  <div style="font-size: 14px; color: #BBBBBB;">CT Simulation &nbsp;→&nbsp; Treatment Planning &nbsp;→&nbsp; LINAC / Cobalt-60 Delivery</div>
  <div style="margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap;">
    <span style="background: #1E1E1E; border: 1px solid #333333; padding: 6px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; color: white;">PART 1 &nbsp;|&nbsp; Simulation</span>
    <span style="background: #D4AF37; color: #000000; padding: 6px 12px; border-radius: 20px; font-size: 12px; font-weight: 700;">PART 2 &nbsp;|&nbsp; Optics Behind It</span>
  </div>
</div>
""", unsafe_allow_html=True)
st.write("")
PATIENTS = {
    "BRAIN": {"site": "Brain", "oar": "Brainstem / Optic", "limit": 54, "mask": True, "dose": 60, "fx": 30, "w": 8, "h": 8.5, "gtv": (0.5, 0.5), "oar_pos": (0, -1.5), "oar2": (1.5, 1.5), "color": "#FFFFFF", "note": "Mask is required.", "devices": ["Thermoplastic Mask", "Head Rest E"]},
    "HEAD & NECK": {"site": "Head & Neck", "oar": "Cord / Parotid", "limit": 45, "mask": True, "dose": 70, "fx": 35, "w": 7, "h": 9, "gtv": (0.5, 1.0), "oar_pos": (0, -2.0), "oar2": (2.0, 1.0), "color": "#7C3AED", "note": "Head + Neck combined. Mask is required. Shoulder Puller is used.", "devices": ["Thermoplastic Mask", "Head Rest E", "Head Rest B", "Shoulder Puller"]},
    "CSI": {"site": "Cranio-Spinal (CSI)", "oar": "Heart / Lung / Kidney", "limit": 20, "mask": True, "dose": 36, "fx": 20, "w": 7, "h": 14, "gtv": (0, 4.0), "oar_pos": (2.0, -1.0), "oar2": (-2.0, -1.0), "color": "#BE123C", "note": "Brain + Full Spine. 3 Fields Join. Junction - Overlap / Gap risk. Mostly in children - Medulloblastoma.", "devices": ["Thermoplastic Mask", "Knee and Foot Lock", "Head Rest B"]},
    "BREAST-LEFT": {"site": "Breast - Left", "oar": "Heart / Lung", "limit": 20, "mask": False, "dose": 50, "fx": 25, "w": 11, "h": 8, "gtv": (2.5, 0.5), "oar_pos": (-1.0, -1.0), "oar2": (0.5, -1.8), "color": "#D4AF37", "note": "Left Breast = Image Right. Heart is close, therefore OAR is Heart.", "devices": ["Breast Board", "Knee and Foot Lock"]},
    "BREAST-RIGHT": {"site": "Breast - Right", "oar": "Lung / Liver", "limit": 20, "mask": False, "dose": 50, "fx": 25, "w": 11, "h": 8, "gtv": (-2.5, 0.5), "oar_pos": (1.0, -1.0), "oar2": (0.5, -1.8), "color": "#888888", "note": "Right Breast = Image Left. Heart is away, therefore OAR is Lung.", "devices": ["Breast Board", "Knee and Foot Lock"]},
    "ESOPHAGUS": {"site": "Esophagus", "oar": "Lung / Heart / Cord", "limit": 45, "mask": False, "dose": 50, "fx": 25, "w": 9, "h": 9, "gtv": (0, 0.5), "oar_pos": (2.2, 0.5), "oar2": (-2.2, 0.5), "color": "#B45309", "note": "Esophagus in center. Lung on both sides, Cord posterior, Heart anterior.", "devices": ["Knee and Foot Lock", "Head Rest B"]},
    "PELVIS": {"site": "Pelvis", "oar": "Bladder / Rectum", "limit": 65, "mask": False, "dose": 50, "fx": 25, "w": 11, "h": 9.5, "gtv": (0, 0.5), "oar_pos": (0, -2.2), "oar2": (0, 2.2), "color": "#D4AF37", "note": "Bladder full, Rectum empty.", "devices": ["Knee and Foot Lock", "Head Rest B"]},
    "ABDOMEN": {"site": "Abdomen", "oar": "Liver / Kidney / Bowel", "limit": 30, "mask": False, "dose": 45, "fx": 25, "w": 11, "h": 9, "gtv": (0, 0.5), "oar_pos": (2.5, 0.5), "oar2": (-2.5, -1.0), "color": "#92400E", "note": "Abdomen in center. Liver right, Kidney both sides, Bowel anterior.", "devices": ["Knee and Foot Lock", "Head Rest B"]},
}
p = PATIENTS["BRAIN"]
patient = "BRAIN"
def prof_card(label, value, accent="#D4AF37"):
    st.markdown(f'<div style="background:#141414; padding:16px 12px; border-radius:12px; border:1px solid #2A2A2A; border-top:3px solid {accent}; text-align:center;"><div style="font-size:11px; letter-spacing:1.2px; color:#999999; font-weight:700;">{label}</div><div style="font-size:15px; color:#FFFFFF; font-weight:700; margin-top:6px; line-height:1.3;">{value}</div></div>', unsafe_allow_html=True)
part = st.segmented_control("Select Section", ["PART 1 — Virtual RT Mirror", "PART 2 — Optics Behind It"], default="PART 1 — Virtual RT Mirror", key="part_tabs")
ct_mode = "Simulated CT"
tps_mode = "Simulated TPS"

if "PART 1" in part:
    patient = st.selectbox("Select Patient / Site", list(PATIENTS.keys()))
    p = PATIENTS[patient]
    c1, c2, c3 = st.columns(3)
    with c1: prof_card("SITE", p["site"], "#D4AF37")
    with c2: prof_card("ORGAN AT RISK", p["oar"], "#FFFFFF")
    with c3: prof_card("PRESCRIBED DOSE", f"{p['dose']} Gy / {p['fx']} Fractions", "#B45309")
    st.write("")
    st.markdown(f'<div style="background:#141414; border:1px solid #2A2A2A; border-left:4px solid #D4AF37; padding:12px 14px; border-radius:8px; font-size:13px; color:#DDDDDD;"><b style="color:white;">Clinical Note:</b> {p["note"]}</div>', unsafe_allow_html=True) 
    st.markdown("### Immobilization Devices")
    st.caption("Immobilization — Keeping the patient in the exact same position every day, so radiation is delivered to the same target daily.")
    ALL_DEVICES = {
        "Thermoplastic Mask": "Warm plastic that is soft on the face and becomes hard on cooling. Prevents head movement. Used in Brain, Head & Neck and CSI.",
        "Knee and Foot Lock": "Locks knees and feet together. Legs remain at the same angle every day. Used in Breast, Pelvis, Abdomen, Esophagus and CSI.",
        "Breast Board": "Board for breast patients. Keeps both arms elevated and lifts the chest. Used in Breast.",
        "Head Rest E": "Head Rest Type E — For head and neck patients with extended neck position. Keeps the head tilted back.",
        "Head Rest B": "Head Rest Type B — For Brain patients with neutral neck position. Keeps the head straight.",
        "Shoulder Puller": "Pulls shoulders down, so the neck area becomes clear and visible. Used in Head & Neck.",
    }
    device = st.selectbox("Select Immobilization Device", list(ALL_DEVICES.keys()))
    st.markdown(f'<div style="background:#141414; padding:14px 16px; border-radius:10px; border:1px solid #2A2A2A; border-left:4px solid #D4AF37; font-size:13.5px; line-height:1.6; color:#EEEEEE;"><b style="color:white;">{device}:</b> {ALL_DEVICES[device]}</div>', unsafe_allow_html=True)
    st.write(f"**Commonly used for this patient:** {', '.join(p['devices'])}")

    position = st.selectbox("Position", ["Supine", "Prone"], index=0)
    if "Supine" in position: st.caption("Supine — Patient lying straight, face up. Most commonly used.")
    else: st.caption("Prone — Patient lying face down. Used in Breast to spare Heart, in CSI to keep Spine straight.")
    st.divider()
    st.subheader("Select Module")
    mirror = st.segmented_control("Select Module", ["A — CT Sim", "B — TPS", "C — LINAC", "D — Cobalt-60"], default="A — CT Sim", key="mirror_tabs")
    # Default values taake NameError na aaye
    ct_mode = "Simulated CT"
    tps_mode = "Simulated TPS"

    if mirror == "A — CT Sim":
        st.subheader("A — CT Simulation")
        # --- REAL DICOM OPTION ---
        ct_mode = st.radio("CT Type", ["Simulated CT (Drawing)", "Real DICOM CT (Upload)"], horizontal=True)

    if ct_mode == "Real DICOM CT (Upload)":
        st.info("Apni poori CT ke saare .dcm files ek saath select karo")
        uploaded_files = st.file_uploader("CT DICOM Upload Karo", type=["dcm"], accept_multiple_files=True)
        
        if uploaded_files:
            datasets = []
            for f in uploaded_files:
                try:
                    ds = pydicom.dcmread(f)
                    datasets.append(ds)
                except:
                    pass
            
            datasets = sorted(datasets, key=lambda x: float(x.get('SliceLocation', 0)))
            
            slice_num = st.slider("Real Slice Badlo", 0, len(datasets)-1, len(datasets)//2)
            ds = datasets[slice_num]
            
            window = st.selectbox("Window", ["Brain", "Lung", "Bone", "Soft Tissue"])
            
            img = ds.pixel_array.astype(float)
            if 'RescaleSlope' in ds:
                img = img * float(ds.RescaleSlope) + float(ds.get('RescaleIntercept', 0))
            
            windows = {"Brain": (40, 80), "Lung": (-600, 1500), "Bone": (400, 1800), "Soft Tissue": (50, 350)}
            center, width = windows[window]
            low = center - width/2
            high = center + width/2
            img = np.clip(img, low, high)
            img = ((img - low) / (high - low) * 255).astype(np.uint8)
            
            st.image(img, caption=f"Real CT - Slice {slice_num+1} / {len(datasets)}", use_column_width=True)
            st.write(f"Patient: {ds.get('PatientName', 'Anonymous')} | Thickness: {ds.get('SliceThickness', '')} mm")
        # Agar file nahi hai to neeche wala simulated wala chalega
    if ct_mode == "Simulated CT (Drawing)":
        # --- YAHAN SE TUMHARA PURANA CT SIM CODE SHURU HOGA ---
        scan_type = st.radio("Scan Protocol", ["1 — Plain Scan", "2 — Contrast Scan", "3 — Post-Contrast Scan"], horizontal=True)
        slice_no = st.slider("CT Slice Number", 1, 20, 10)
        if "Plain" in scan_type:
            bg = "white"; gtv_col = "#94A3B8"; gtv_alpha = 0.7; desc = "Plain Scan: Without contrast. Only anatomy is visible. Tumor appears faint."
            enh = "No Enhancement"
        elif "Post" not in scan_type:
            bg = "white"; gtv_col = "#DC2626"; gtv_alpha = 0.9; desc = "Contrast Scan: After contrast injection. Tumor becomes bright, vessels visible. GTV is contoured on this scan."
            enh = "Bright Enhancement"
        else:
            bg = "white"; gtv_col = "#B45309"; gtv_alpha = 0.85; desc = "Post-Contrast Scan: 60–90 sec after contrast. Washout of tumor is seen. Difference between OAR and tumor becomes clear."
            enh = "Washout Phase"
        st.write(desc)
        if st.button("ACQUIRE SCAN", use_container_width=True):
            st.success(f"{scan_type} acquired — Slice {slice_no}/20 — {p['site']} — {enh}")
            fig, ax = plt.subplots(figsize=(5, 5))
            fig.patch.set_facecolor('white'); ax.set_facecolor(bg)
            ax.tick_params(colors='black'); ax.xaxis.label.set_color('black'); ax.yaxis.label.set_color('black'); ax.title.set_color('black')
            for s in ax.spines.values(): s.set_color('black')
            if patient == "CSI":
                ax.add_patch(patches.Ellipse((0, 0), 6, 12, facecolor="#E5E7EB", edgecolor="black", linewidth=1.8))
            else:
                ax.add_patch(patches.Ellipse((0, 0), p["w"], p["h"], facecolor="#E5E7EB", edgecolor="black", linewidth=1.8))
            gtv_r = 1.2 if 8 <= slice_no <= 12 else 0.7
            ax.add_patch(patches.Circle(p["gtv"], gtv_r+0.6, facecolor="none", edgecolor="#B45309", linewidth=2, linestyle="--"))
            ax.text(p["gtv"][0], p["gtv"][1]+gtv_r+0.9, "PTV", ha="center", fontsize=9, color="#B45309", fontweight="bold")
            ax.add_patch(patches.Circle(p["gtv"], gtv_r, facecolor=gtv_col, alpha=gtv_alpha, edgecolor="black"))
            ax.text(p["gtv"][0], p["gtv"][1], "GTV", ha="center", va="center", fontsize=10, fontweight="bold", color="white")
            ax.add_patch(patches.Circle(p["oar_pos"], 0.7, facecolor="#D4AF37", edgecolor="black"))
            ax.text(p["oar_pos"][0], p["oar_pos"][1], p["oar"].split("/")[0], ha="center", va="center", fontsize=7, fontweight="bold", color="black")
            ax.add_patch(patches.Circle(p["oar2"], 0.7, facecolor="#9CA3AF", edgecolor="black"))
            ax.text(p["oar2"][0], p["oar2"][1], "OAR-2", ha="center", va="center", fontsize=6, fontweight="bold", color="black")
            ax.text(0, 6.5, "Patient Left → Image Right", ha="center", fontsize=8, color="black", fontweight="bold")
            ax.text(0, -6.5, f"{scan_type} | {enh}", ha="center", fontsize=8, fontweight="bold", color="white", bbox=dict(facecolor="black", edgecolor="#D4AF37", boxstyle="round,pad=0.4"))
            ax.set_xlim(-7, 7); ax.set_ylim(-7, 7); ax.set_aspect("equal")
            ax.set_title(f"CT — {patient} — {scan_type} — Slice {slice_no}", fontweight="bold", color="black", fontsize=11); ax.grid(True, alpha=0.3, color="#CCCCCC")
            st.pyplot(fig)
            st.markdown(f"**GTV** — Gross Tumor Volume &nbsp;|&nbsp; **PTV Ring** — Planning Target Volume &nbsp;|&nbsp; **OAR** — {p['oar']}")
            st.table({"Scan": ["Plain", "Contrast", "Post-Contrast"], "Visibility": ["Anatomy Only", "Tumor Bright + Vessels", "Washout + OAR Clear"], "GTV Contour": ["Difficult", "Best — Contoured Here", "For Confirmation"]})
       # ======================================================
# B — TPS
# ======================================================

# ---------- Helper 1: DICOM Loader ----------
def load_ct_series(uploaded_files):
    """Loads CT series and sorts by SliceLocation."""
    datasets = []
    for f in uploaded_files:
        try:
            f.seek(0)
            ds = pydicom.dcmread(io.BytesIO(f.read()))
            datasets.append(ds)
        except Exception as e:
            st.warning(f"One CT file skipped: {e}")

    def _slice_loc(ds):
        try:
            if hasattr(ds, 'SliceLocation'):
                return float(ds.SliceLocation)
            if hasattr(ds, 'ImagePositionPatient'):
                return float(ds.ImagePositionPatient[2])
            return float(ds.get('InstanceNumber', 0))
        except:
            return 0.0
    return sorted(datasets, key=_slice_loc)

def apply_window(ds, center=-10, width=400):
    """Converts HU values to 0-255 image using windowing."""
    img = ds.pixel_array.astype(float)
    if 'RescaleSlope' in ds:
        img = img * float(ds.RescaleSlope) + float(ds.get('RescaleIntercept', 0))
    low, high = center - width/2, center + width/2
    img = np.clip(img, low, high)
    return ((img - low) / (high - low) * 255).astype(np.uint8)

def get_roi_color(roi_name, color_map):
    """Finds color by ROI name, defaults to red."""
    for key, color in color_map.items():
        if key.lower() in roi_name.lower():
            return color
    return "red"

# ---------- Helper 2: DVH Curve ----------
def plot_dvh(patient, p, dose, oar_dose, beam_type):
    """Creates DVH - Dose Volume Histogram."""
    fig, ax = plt.subplots(figsize=(5, 3.5))
    fig.patch.set_facecolor('white'); ax.set_facecolor('white')
    ax.tick_params(colors='black')
    for s in ax.spines.values():
        s.set_color('black')
    x = np.linspace(0, 80, 200)
    ax.plot(x, 100/(1+np.exp((x-dose)/3)), color="#DC2626", linewidth=2.5, label=f"PTV — {dose} Gy")
    ax.plot(x, 100/(1+np.exp((x-oar_dose)/4)), color="#B45309", linewidth=2.5, label=f"{p['oar']} — {oar_dose} Gy")
    ax.set_xlim(0, 80); ax.set_ylim(0, 105)
    ax.set_xlabel("Dose (Gy)"); ax.set_ylabel("Volume (%)")
    ax.set_title(f"DVH — {patient} — {beam_type}", fontweight="bold", color="black")
    ax.grid(True, linestyle="--", alpha=0.3, color="#CCCCCC")
    ax.legend(frameon=True, facecolor="white", edgecolor="black", labelcolor="black")
    return fig

# ======================================================
# MAIN B-TPS BLOCK
# ======================================================
if "PART 1" in part and mirror == "B — TPS":
    st.subheader("B — Treatment Planning System (TPS)")
    st.caption("In TPS: Doctor's contour + Physicist's plan + Dose check — all in one place.")
    tps_mode = st.radio("TPS Type", ["Simulated TPS", "Real TPS - Marking (RTSTRUCT)"], horizontal=True)

    # ----- 1. REAL TPS -----
    if tps_mode == "Real TPS - Marking (RTSTRUCT)":
        st.info("First upload CT, then upload the RTSTRUCT file (RS...dcm)")
        ct_files = st.file_uploader("1. Upload CT DICOM", type=["dcm"], accept_multiple_files=True, key="tps_ct")
        rs_file = st.file_uploader("2. Upload RTSTRUCT File (Only 1 file)", type=["dcm"], key="tps_rs")

        if ct_files and rs_file:
            ct_datasets = load_ct_series(ct_files)
            if not ct_datasets:
                st.error("No valid CT file found.")
                st.stop()

            try:
                rs_file.seek(0)
                rs = pydicom.dcmread(io.BytesIO(rs_file.read()))
            except Exception as e:
                st.error(f"RTSTRUCT could not be read: {e}")
                st.stop()

            roi_names = {roi.ROINumber: roi.ROIName for roi in rs.StructureSetROISequence}
            st.write("--- **Structures Found:** ---")
            for name in roi_names.values():
                st.write(f"✅ {name}")

            selected_roi = st.multiselect("Which Marking to Show?", list(roi_names.values()), default=list(roi_names.values()))
            slice_no = st.slider("Change Slice", 0, len(ct_datasets)-1, len(ct_datasets)//2)
            ds = ct_datasets[slice_no]
            img = apply_window(ds, center=40, width=400)

            fig, ax = plt.subplots(figsize=(6, 6))
            ax.imshow(img, cmap='gray')
            color_map = {"GTV": "red", "CTV": "orange", "PTV": "yellow", "Heart": "pink", "Lung": "green", "Spinal Cord": "cyan", "Cord": "cyan", "Bladder": "blue", "Rectum": "purple"}

            seen = set()
            for roi_contour in rs.ROIContourSequence:
                roi_name = roi_names.get(roi_contour.ReferencedROINumber, "")
                if roi_name not in selected_roi or not hasattr(roi_contour, 'ContourSequence'):
                    continue
                for contour in roi_contour.ContourSequence:
                    if hasattr(contour, 'ContourImageSequence'):
                        if contour.ContourImageSequence[0].ReferencedSOPInstanceUID != ds.SOPInstanceUID:
                            continue
                    data = np.array(contour.ContourData).reshape(-1, 3)
                    ipp = np.array(ds.ImagePositionPatient)
                    spacing = np.array(ds.PixelSpacing)
                    px = (data[:, 0] - ipp[0]) / spacing[0]
                    py = (data[:, 1] - ipp[1]) / spacing[1]
                    c = get_roi_color(roi_name, color_map)
                    label = roi_name if roi_name not in seen else None
                    seen.add(roi_name)
                    ax.plot(px, py, color=c, linewidth=2, label=label)

            ax.set_title(f"Real TPS — Slice {slice_no+1} / {len(ct_datasets)} | {p['site']}")
            ax.axis('off')
            if seen:
                ax.legend()
            st.pyplot(fig)
            st.success("This is the real TPS marking — the contour made by the doctor.Got it na!")
            st.caption("**Point:** In RTSTRUCT, contours are in DICOM coordinates (mm), so they are converted to pixels using ImagePositionPatient and PixelSpacing.")
        st.stop()

    # ----- 2. SIMULATED TPS - For All Patients -----
    dose = st.slider("Prescription Dose (Gy)", 30, 70, p["dose"], 5)
    beam_type = st.selectbox("Beam Technique", ["VMAT — 2 Arcs", "3D-CRT — 3 Fields", "IMRT — 5 Fields"])
    tech_factor = {"VMAT — 2 Arcs": 0.38, "IMRT — 5 Fields": 0.45, "3D-CRT — 3 Fields": 0.58}[beam_type]
    oar_dose = round(p["limit"] * tech_factor, 1)

    if patient == "CSI":
        st.warning("CSI — 3 Fields: Brain + Upper Spine + Lower Spine. Check Junction carefully.")
        st.caption("**Clinical Significance:** Gap at junction = Cold Spot (tumor underdosed), Overlap = Hot Spot (cord damage).")
        junction_gap = st.slider("Junction Gap / Overlap (cm)", -1.0, 1.0, 0.0, 0.1)
        if junction_gap == 0:
            st.success("✧ Perfect Junction — No Gap, No Overlap")
        elif junction_gap > 0:
            st.error(f"Gap {junction_gap} cm — Cold Spot — Tumor will not receive dose.")
        else:
            st.error(f"Overlap {abs(junction_gap)} cm — Hot Spot — Double Dose.")

        fig_j, ax_j = plt.subplots(figsize=(5, 3))
        fig_j.patch.set_facecolor('white'); ax_j.set_facecolor('white')
        for y, label, col in [(0.5, "BRAIN FIELD", "#E5E7EB"), (-0.5, "SPINE FIELD 1", "#D4AF37"), (-1.5, "SPINE FIELD 2", "#9CA3AF")]:
            ax_j.add_patch(patches.Rectangle((-3, y), 6, 1, facecolor=col, alpha=0.95, edgecolor="black"))
            ax_j.text(0, y+0.5, label, ha="center", fontsize=8, fontweight="bold", color="black")
        ax_j.plot([junction_gap, junction_gap], [-1.5, 1.5], color="#DC2626", linewidth=2.5, linestyle="--")
        ax_j.text(junction_gap+0.3, 1.7, f"Junction {junction_gap} cm", fontsize=8, color="#DC2626", fontweight="bold")
        ax_j.set_xlim(-4, 4); ax_j.set_ylim(-2, 2); ax_j.set_title("CSI — Field Junction", fontweight="bold", color="black"); ax_j.axis("off")
        st.pyplot(fig_j)

    fig0, ax0 = plt.subplots(figsize=(5, 3))
    fig0.patch.set_facecolor('white'); ax0.set_facecolor('white')
    ax0.add_patch(patches.Ellipse((0, 0), p["w"], p["h"], facecolor="#E5E7EB", edgecolor="black", linewidth=1.5))
    col = "#F59E0B" if dose <= 40 else "#EA580C" if dose <= 55 else "#DC2626"
    ax0.add_patch(patches.Circle(p["gtv"], 2.5, facecolor=col, alpha=0.3))
    ax0.add_patch(patches.Circle(p["gtv"], 0.8, facecolor="#DC2626", alpha=0.95))
    ax0.text(p["gtv"][0], p["gtv"][1], f"{dose} Gy", ha="center", va="center", fontsize=10, fontweight="bold", color="white")
    ax0.set_xlim(-7, 7); ax0.set_ylim(-7, 7); ax0.set_aspect("equal")
    ax0.set_title(f"Dose Wash — {dose} Gy — {beam_type}", fontsize=11, fontweight="bold", color="black"); ax0.axis("off")
    st.pyplot(fig0)

    if oar_dose < p["limit"]:
        st.success(f"✧ PTV 95% PASS | {p['oar']} = {oar_dose} Gy < {p['limit']} Gy PASS")
    else:
        st.error(f"OAR FAIL — {oar_dose} Gy > {p['limit']} Gy — Revise plan, try VMAT.")

    st.pyplot(plot_dvh(patient, p, dose, oar_dose, beam_type))
    st.caption("**How to read DVH:** PTV curve should NOT fall early (means full tumor got dose), OAR curve SHOULD fall early (means OAR is spared).")

    if st.button("✦ APPROVE PLAN", use_container_width=True, key="approve_tps"):
        st.balloons(); st.success("✧ Plan Approved — Signed by Physicist")
    
    # Beam - Only when ON + CBCT matched
def get_field_info(x1, x2, y1, y2):
    field_x = x1 + x2
    field_y = y1 + y2
    sym = "Symmetric" if x1 == x2 and y1 == y2 else "Asymmetric"
    return field_x, field_y, sym
def check_linac_qa(q1, q2, q3, q4, q5, q6, q7, q8):
    """Returns True if all QA tolerances pass."""
    return (98 <= q1 <= 102) and (q2 <= 3) and (q3 <= 2) and (q4 <= 1) and (q5 <= 2) and q6 and q7 and q8

# ======================================================
# MAIN C-LINAC BLOCK
# ======================================================
# Beam ki direction centre ki taraf
    # ----- Beam Control -----
    cbct = st.checkbox("CBCT Matched", value=True)
    if not cbct:
        st.warning("CBCT Not Matched — Beam will NOT turn ON")

    if "beam_on_state" not in st.session_state:
        st.session_state.beam_on_state = False

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶️ BEAM ON", use_container_width=True):
            if not cbct:
                st.error("Cannot turn BEAM ON — CBCT Not Matched")
        # ======================================================
# C — LINAC | Advanced, Working Diagram
# ======================================================
# HELPERS - LINAC + COBALT
# ======================================================
def get_field_info(x1, x2, y1, y2):
    field_x = x1 + x2
    field_y = y1 + y2
    shift_x = (x2 - x1) / 2
    shift_y = (y2 - y1) / 2
    if x1 == x2 and y1 == y2:
        sym = "Symmetric Field - Centered"
    else:
        sym = f"Asymmetric Field - Shift {shift_x:.1f} cm X, {shift_y:.1f} cm Y"
    return field_x, field_y, sym, shift_x, shift_y

def cobalt_decayed_rate(years, init_rate=2.0, half_life=5.27):
    return init_rate * (0.5 ** (years / half_life))

def check_linac_qa(q1, q2, q3, q4, q5, q6, q7, q8):
    return (98 <= q1 <= 102) and (q2 <= 3) and (q3 <= 2) and (q4 <= 1) and (q5 <= 2) and q6 and q7 and q8

def plot_varian_linac(gantry, field_x, field_y, beam_on, cbct, energy="6 MV", couch_x=0, couch_y=0):
    fig, ax = plt.subplots(figsize=(7, 6.5))
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.add_patch(patches.Rectangle((-15, -15), 30, 30, facecolor="#F3F4F6", edgecolor="#CCCCCC"))
    ax.text(-14, 14, "TREATMENT ROOM - VARIAN TRUEBEAM", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(14, 14, f"{energy}", ha="right", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(-14, -14, "SSD 100 cm | Isocenter (0,0)", fontsize=7, color="#6B7280")
    px, py = couch_x * 0.4, couch_y * 0.4
    ax.add_patch(patches.Rectangle((-1.5+px, -7+py), 3, 14, facecolor="white", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Ellipse((px, py), 4.8, 8.5, facecolor="#E5E7EB", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Circle((px, py+0.5), 0.95, facecolor="#DC2626", edgecolor="black"))
    ax.text(px, py+0.5, "GTV", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
    ax.text(px, py-5.8, "COUCH + PATIENT", ha="center", fontsize=7, fontweight="bold", color="black")
    ax.plot([-1.2, 1.2], [0, 0], color="#DC2626", linewidth=1, linestyle="--")
    ax.plot([0, 0], [-1.2, 1.2], color="#DC2626", linewidth=1, linestyle="--")
    ax.text(1.5, 0.3, "ISOCENTER", fontsize=6, color="#DC2626", fontweight="bold")
    ax.add_patch(patches.Circle((0, -11.5), 3.4, facecolor="white", edgecolor="black", linewidth=1.6))
    ax.text(0, -11.5, f"GANTRY\n{gantry} deg", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ang = math.radians(gantry)
    dx = math.sin(ang) * 9.8
    dy = math.cos(ang) * 9.8
    ax.plot([0, dx], [-8.5, dy], color="#374151", linewidth=13, solid_capstyle='round', alpha=0.95)
    ax.add_patch(patches.FancyBboxPatch((dx-2.8, dy-1.9), 5.6, 3.8, boxstyle="round,pad=0.2", facecolor="white", edgecolor="black", linewidth=1.5))
    ax.text(dx, dy+1.05, "VARIAN", ha="center", va="center", fontsize=7, color="#1E40AF", fontweight="bold")
    ax.text(dx, dy+0.25, "TRUEBEAM HEAD", ha="center", va="center", fontsize=6, color="black", fontweight="bold")
    ax.text(dx, dy-0.6, f"{field_x} x {field_y} cm", ha="center", va="center", fontsize=6, color="black")
    leaf_w = field_x / 10.0
    for i in range(5):
        ax.add_patch(patches.Rectangle((dx-2.2, dy-1.5+i*0.35), leaf_w*0.4, 0.25, facecolor="#D4AF37", edgecolor="black", linewidth=0.5))
        ax.add_patch(patches.Rectangle((dx+2.2-leaf_w*0.4, dy-1.5+i*0.35), leaf_w*0.4, 0.25, facecolor="#D4AF37", edgecolor="black", linewidth=0.5))
    if beam_on and cbct:
        half_w = 0.8 + field_x * 0.12
        ax.plot([dx, px-half_w], [dy, py+0.5], color="#D4AF37", linewidth=2, alpha=0.7)
        ax.plot([dx, px+half_w], [dy, py+0.5], color="#D4AF37", linewidth=2, alpha=0.7)
        ax.add_patch(patches.Polygon([[dx, dy], [px-half_w, py+0.5], [px+half_w, py+0.5]], facecolor="#D4AF37", alpha=0.22, edgecolor="#D4AF37"))
        ax.text(7.5, 7.5, f"BEAM ON\n{energy}\n{field_x} x {field_y} cm\nGantry {gantry} deg", ha="center", fontsize=8, fontweight="bold", color="#92400E", bbox=dict(facecolor="white", edgecolor="#D4AF37", boxstyle="round,pad=0.4"))
    elif beam_on and not cbct:
        ax.text(0, 7, "BEAM BLOCKED\nCBCT Not Matched", ha="center", fontsize=9, fontweight="bold", color="white", bbox=dict(facecolor="#DC2626", edgecolor="black", boxstyle="round,pad=0.5"))
    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)
    ax.set_aspect("equal")
    ax.set_title(f"Varian TrueBeam - Gantry {gantry} deg - Field {field_x} x {field_y} cm - {energy}", fontweight="bold", color="black")
    ax.axis("off")
    return fig

def plot_theratron_cobalt(gantry, field_x, field_y, beam_on, drawer_out, decayed_rate, ssd=80):
    fig, ax = plt.subplots(figsize=(7, 6.5))
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.add_patch(patches.Rectangle((-15, -15), 30, 30, facecolor="#F3F4F6", edgecolor="#CCCCCC"))
    ax.text(-14, 14, "TREATMENT ROOM - THERATRON 780", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(14, 14, "Co-60  1.25 MeV", ha="right", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(-14, -14, f"SSD {ssd} cm | Isocenter (0,0) | Half-Life 5.27 y", fontsize=7, color="#6B7280")
    ax.add_patch(patches.Rectangle((-1.5, -7), 3, 14, facecolor="white", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Ellipse((0, 0), 4.8, 8.5, facecolor="#E5E7EB", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Circle((0, 0.5), 0.95, facecolor="#DC2626", edgecolor="black"))
    ax.text(0, 0.5, "GTV", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
    ax.text(0, -5.8, "COUCH + PATIENT", ha="center", fontsize=7, fontweight="bold", color="black")
    ax.plot([-1.2, 1.2], [0, 0], color="#DC2626", linewidth=1, linestyle="--")
    ax.plot([0, 0], [-1.2, 1.2], color="#DC2626", linewidth=1, linestyle="--")
    ax.text(1.5, 0.3, "ISOCENTER", fontsize=6, color="#DC2626", fontweight="bold")
    ax.add_patch(patches.Circle((0, -11.5), 3.4, facecolor="white", edgecolor="black", linewidth=1.6))
    ax.text(0, -11.5, f"GANTRY\n{gantry} deg", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ang = math.radians(gantry)
    dx = math.sin(ang) * 9.8
    dy = math.cos(ang) * 9.8
    ax.plot([0, dx], [-8.5, dy], color="#374151", linewidth=13, solid_capstyle='round', alpha=0.95)
    ax.add_patch(patches.FancyBboxPatch((dx-2.8, dy-1.9), 5.6, 3.8, boxstyle="round,pad=0.2", facecolor="#FACC15", edgecolor="black", linewidth=1.5))
    ax.text(dx, dy+1.05, "THERATRON", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ax.text(dx, dy+0.25, "COBALT-60 HEAD", ha="center", va="center", fontsize=6, color="black", fontweight="bold")
    ax.text(dx, dy-0.6, f"{field_x} x {field_y} cm", ha="center", va="center", fontsize=6, color="black")
    drawer_txt = "DRAWER OUT" if drawer_out else "DRAWER IN"
    drawer_col = "#16A34A" if drawer_out else "#DC2626"
    ax.add_patch(patches.Rectangle((dx-1.5, dy-2.6), 3.0, 0.7, facecolor=drawer_col, edgecolor="black", linewidth=1))
    ax.text(dx, dy-2.25, drawer_txt, ha="center", va="center", fontsize=6, color="white", fontweight="bold")
    ax.text(dx, dy-3.2, "JAWS ONLY - NO MLC", ha="center", fontsize=6, color="black", fontweight="bold", bbox=dict(facecolor="white", edgecolor="black", boxstyle="round,pad=0.3"))
    if beam_on and drawer_out:
        half_w = 0.8 + field_x * 0.12
        ax.plot([dx, -half_w-0.6], [dy, 0.5], color="#FACC15", linewidth=1, alpha=0.4, linestyle="--")
        ax.plot([dx, half_w+0.6], [dy, 0.5], color="#FACC15", linewidth=1, alpha=0.4, linestyle="--")
        ax.plot([dx, -half_w], [dy, 0.5], color="#EAB308", linewidth=2, alpha=0.8)
        ax.plot([dx, half_w], [dy, 0.5], color="#EAB308", linewidth=2, alpha=0.8)
        ax.add_patch(patches.Polygon([[dx, dy], [-half_w, 0.5], [half_w, 0.5]], facecolor="#FACC15", alpha=0.30, edgecolor="#EAB308"))
        ax.add_patch(patches.Polygon([[dx, dy], [-half_w-0.6, 0.5], [half_w+0.6, 0.5]], facecolor="#FACC15", alpha=0.10, edgecolor="none"))
        ax.text(7.5, 7.5, f"BEAM ON\nCo-60  1.25 MeV\n{field_x} x {field_y} cm\n{decayed_rate:.2f} Gy/min", ha="center", fontsize=8, fontweight="bold", color="#92400E", bbox=dict(facecolor="white", edgecolor="#EAB308", boxstyle="round,pad=0.4"))
        ax.text(0, 9.5, "PENUMBRA = Blurry Edges (Source 2 cm)", ha="center", fontsize=7, color="#92400E", fontweight="bold")
    elif beam_on and not drawer_out:
        ax.text(0, 7, "BEAM BLOCKED\nDRAWER IN - Source in Shield", ha="center", fontsize=9, fontweight="bold", color="white", bbox=dict(facecolor="#DC2626", edgecolor="black", boxstyle="round,pad=0.5"))
    else:
        ax.text(7.5, 7.5, "BEAM OFF\nSource in Shield", ha="center", fontsize=8, fontweight="bold", color="#475569", bbox=dict(facecolor="white", edgecolor="#94A3B8", boxstyle="round,pad=0.4"))
    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)
    ax.set_aspect("equal")
    ax.set_title(f"Theratron 780 - Gantry {gantry} deg - Field {field_x} x {field_y} cm - SSD {ssd} cm", fontweight="bold", color="black")
    ax.axis("off")
    return fig

# ======================================================
# C - LINAC
# ======================================================
if "PART 1" in part and mirror == "C — LINAC":
    st.subheader("C — Linear Accelerator (LINAC)")
    st.caption("LINAC makes high-energy X-rays with electricity. No radioactive source inside.")
    linac_mode = st.radio("LINAC Type", ["Simulated LINAC", "Real LINAC - Varian TrueBeam"], horizontal=True, key="linac_c_mode")
    st.markdown("### Angle Settings")
    c_g1, c_g2 = st.columns(2)
    with c_g1:
        energy = st.selectbox("Energy", ["6 MV", "10 MV", "6 MV FFF", "10 MV FFF", "6 MeV Electron", "9 MeV Electron"], index=0, key="linac_c_energy")
        gantry = st.slider("Gantry Angle", 0, 360, 90, 5, key="linac_c_gantry")
        st.caption("Gantry 0 deg = Top (AP), 90 deg = Side, 180 deg = Bottom (PA), 270 deg = Other Side")
    with c_g2:
        collimator = st.slider("Collimator Angle", 0, 360, 0, 5, key="linac_c_coll")
        couch_angle = st.slider("Couch Angle", 0, 360, 0, 5, key="linac_c_couch_ang")
        st.caption("Collimator = MLC rotation inside head. Couch Angle = For non-coplanar beams.")
    st.markdown("### Field Settings - Collimator Jaws")
    st.caption("X1 = Left Jaw | X2 = Right Jaw | Y1 = Upper Jaw | Y2 = Lower Jaw | Field X = X1 + X2 | Field Y = Y1 + Y2")
    j1, j2 = st.columns(2)
    with j1:
        x1 = st.slider("X1 - Left Jaw (cm)", 0, 10, 5, 1, key="linac_c_x1")
        y1 = st.slider("Y1 - Upper Jaw (cm)", 0, 10, 5, 1, key="linac_c_y1")
    with j2:
        x2 = st.slider("X2 - Right Jaw (cm)", 0, 10, 5, 1, key="linac_c_x2")
        y2 = st.slider("Y2 - Lower Jaw (cm)", 0, 10, 5, 1, key="linac_c_y2")
    field_x, field_y, sym, shift_x, shift_y = get_field_info(x1, x2, y1, y2)
    st.info(f"Field Size: {field_x} x {field_y} cm | X1 {x1} + X2 {x2} = {field_x} | Y1 {y1} + Y2 {y2} = {field_y} | {sym} | Collimator {collimator} deg | Couch {couch_angle} deg")
    st.markdown("### Couch Position")
    cx = st.slider("Couch X", -5, 5, 0, key="linac_c_cx")
    cy = st.slider("Couch Y", -5, 5, 0, key="linac_c_cy")
    cz = st.slider("Couch Z", -5, 5, 0, key="linac_c_cz")
    st.write(f"Gantry: {gantry} deg | Collimator: {collimator} deg | Couch Angle: {couch_angle} deg | Field: {field_x} x {field_y} cm | Couch Shift: {cx}, {cy}, {cz} | SSD 100 cm | Energy {energy}")
    if linac_mode == "Real LINAC - Varian TrueBeam":
        st.markdown("### Varian TrueBeam - Real Machine Workflow")
        st.info("Plan comes from TPS first, then CBCT match, then beam ON.")
        col_v1, col_v2, col_v3 = st.columns(3)
        with col_v1:
            st.markdown("**1. Plan Load**")
            plan_id = st.text_input("Plan ID / Patient ID", "PT-2026-001", key="linac_c_plan")
            technique = st.selectbox("Technique", ["VMAT", "IMRT", "3D-CRT", "SRS / SBRT"], key="linac_c_tech")
            desc = {
                "VMAT": "Machine rotates 360 deg around patient. Fast treatment.",
                "IMRT": "Beam split into small parts. More dose to tumor, less to normal organs.",
                "3D-CRT": "Simple straight beam. Dose directly to tumor.",
                "SRS / SBRT": "Very sharp high dose for small tumors in 1-2 fractions."
            }
            st.caption(desc[technique])
        with col_v2:
            st.markdown("**2. Imaging**")
            imaging = st.selectbox("Imaging", ["CBCT", "kV-kV Pair", "MV Portal"], key="linac_c_imaging")
            match_mm = st.slider("CBCT Match Shift (mm)", 0.0, 5.0, 0.8, 0.1, key="linac_c_match")
            if match_mm <= 2.0:
                st.success(f"Shift {match_mm} mm - Within Tolerance")
            else:
                st.error(f"Shift {match_mm} mm - Re-setup Required")
        with col_v3:
            st.markdown("**3. Delivery**")
            mu = st.number_input("Total MU", 0, 2000, 250, key="linac_c_mu")
            dose_rate = st.slider("Dose Rate (MU/min)", 100, 2400, 600, 100, key="linac_c_rate")
            st.write(f"Est. Time: {mu/dose_rate:.1f} min")
        st.caption("Varian Parts: Electron Gun -> Waveguide -> Bending Magnet (270 deg) -> Target (X-ray) / Scattering Foil (Electron) -> Primary Collimator -> Monitor Chamber -> MLC (120 leaves) -> Jaws -> Patient")
        st.caption("FFF = Flattening Filter Free. Higher dose rate, shorter time, used in SRS / SBRT.")
    cbct = st.checkbox("CBCT Matched", value=True, key="linac_c_cbct")
    if not cbct:
        st.warning("CBCT Not Matched - Beam will NOT turn ON")
    if "beam_on_state" not in st.session_state:
        st.session_state.beam_on_state = False
    b1, b2 = st.columns(2)
    with b1:
        if st.button("BEAM ON", use_container_width=True, key="linac_c_beam_on"):
            if not cbct:
                st.error("Cannot turn BEAM ON - CBCT Not Matched")
            else:
                st.session_state.beam_on_state = True
    with b2:
        if st.button("BEAM OFF", use_container_width=True, key="linac_c_beam_off"):
            st.session_state.beam_on_state = False
    beam_on = st.session_state.beam_on_state
    if beam_on:
        st.success(f"Beam is ON - {field_x} x {field_y} cm at Gantry {gantry} deg - {energy}")
    else:
        st.info("Beam is OFF")
    st.pyplot(plot_varian_linac(gantry, field_x, field_y, beam_on, cbct, energy, cx, cy))
    st.caption("How it works: Electron Gun -> Waveguide -> Bending Magnet -> Target -> X-ray -> MLC shapes beam -> Tumor. Isocenter = where gantry axis and beam axis meet.")
    st.caption("LINAC has no radioactive source. Power OFF = Radiation OFF. Safer than Cobalt-60.")
    st.markdown("---")
    st.markdown("### LINAC QA - Quality Assurance")
    qa_freq = st.selectbox("QA Type", ["Daily QA", "Weekly QA", "Monthly QA"], key="linac_c_qa_type")
    q1 = st.slider("Output - Measured Dose (cGy) for 100 MU", 90, 110, 100, 1, key="linac_c_q1")
    q2 = st.slider("Flatness (%)", 0.0, 5.0, 1.5, 0.1, key="linac_c_q2")
    q3 = st.slider("Symmetry (%)", 0.0, 5.0, 1.0, 0.1, key="linac_c_q3")
    q4 = st.slider("Laser vs Isocenter Shift (mm)", 0.0, 3.0, 0.5, 0.1, key="linac_c_q4")
    q5 = st.slider("Light Field vs Radiation Field Mismatch (mm)", 0.0, 3.0, 0.5, 0.1, key="linac_c_q5")
    q6 = st.checkbox("Door Interlock Working?", value=True, key="linac_c_q6")
    q7 = st.checkbox("Emergency Stop Working?", value=True, key="linac_c_q7")
    q8 = st.checkbox("Gantry / Couch Movement OK?", value=True, key="linac_c_q8")
    linac_pass = check_linac_qa(q1, q2, q3, q4, q5, q6, q7, q8)
    st.table({
        "QA Test": ["Output", "Flatness", "Symmetry", "Laser Alignment", "Light Field Match", "Door Interlock", "Emergency Stop", "Gantry / Couch"],
        "Result": [f"{q1} cGy", f"{q2}%", f"{q3}%", f"{q4} mm", f"{q5} mm", "OK" if q6 else "FAIL", "OK" if q7 else "FAIL", "OK" if q8 else "FAIL"],
        "Tolerance": ["98-102 cGy", "< 3%", "< 2%", "< 1 mm", "< 2 mm", "Must be OK", "Must be OK", "Must be OK"],
        "Status": ["PASS" if 98 <= q1 <= 102 else "FAIL", "PASS" if q2 <= 3 else "FAIL", "PASS" if q3 <= 2 else "FAIL", "PASS" if q4 <= 1 else "FAIL", "PASS" if q5 <= 2 else "FAIL", "PASS" if q6 else "FAIL", "PASS" if q7 else "FAIL", "PASS" if q8 else "FAIL"]
    })
    if linac_pass:
        st.success(f"LINAC {qa_freq} PASSED - Safe for treatment.")
    else:
        st.error(f"LINAC {qa_freq} FAILED - Do NOT treat. Contact Physicist.")

# ======================================================
# D - COBALT-60
# ======================================================
if "PART 1" in part and mirror == "D — Cobalt-60":
    st.subheader("D — Cobalt-60 Unit — Theratronics Theratron")
    st.caption("Machine: Theratron - Made by Theratronics International Ltd., Canada. Observed at CENAR, Quetta.")
    cobalt_mode = st.radio("Cobalt Type", ["Simulated Cobalt-60", "Real Cobalt-60"], horizontal=True, key="cobalt_d_mode")
    if cobalt_mode == "Simulated Cobalt-60":
        st.markdown("### Simulated Cobalt - For Learning")
        st.caption("No real source here. Learn concept: Where beam comes from, how field is made, how dose is given by time.")
        st.info("Model: Theratron 780 (Simulated) | Source: Co-60 | Energy 1.25 MeV | SSD 80 cm | Half-Life 5.27 years")
        sim_beam = st.radio("Beam Arrangement", ["Single Field", "Parallel Opposed", "4-Field Box"], horizontal=True, key="cobalt_d_sim_beam")
        if sim_beam == "Single Field":
            st.caption("Single Field: 1 field. Palliative / simple case. Dose from one side only.")
        elif sim_beam == "Parallel Opposed":
            st.caption("Parallel Opposed: 2 fields opposite. Pelvis / Chest. Dose in middle, less skin dose.")
        else:
            st.caption("4-Field Box: 4 fields - Front, Back, Left, Right. Best dose in middle, organs spared.")
        c1, c2 = st.columns(2)
        with c1:
            s_gantry = st.slider("Gantry Angle", 0, 360, 0, 15, key="cobalt_d_sim_gantry")
            s_field = st.slider("Field Size (cm)", 5, 20, 10, key="cobalt_d_sim_field")
        with c2:
            s_ssd = st.slider("SSD (cm)", 60, 100, 80, 5, key="cobalt_d_sim_ssd")
            s_beam_on = st.toggle("BEAM ON - Drawer Out", value=True, key="cobalt_d_sim_beam_on")
        years = st.slider("Source Age (Years) - Simulated", 0.0, 10.0, 2.0, key="cobalt_d_sim_years")
        init_rate = 2.0
        decayed = cobalt_decayed_rate(years, init_rate)
        st.info(f"Decay: {init_rate} Gy/min -> Now {decayed:.2f} Gy/min after {years} years | Formula: A = A0 x (0.5)^(t / 5.27)")
        dose_c = st.slider("Total Dose (Gy)", 10, 70, 60, key="cobalt_d_sim_dose")
        fx = st.slider("Fractions", 10, 35, 30, key="cobalt_d_sim_fx")
        dose_per_fx = dose_c / fx
        time_per_fx = dose_per_fx / decayed if decayed > 0 else 0
        st.write(f"Dose per fraction: {dose_per_fx:.2f} Gy | Timer: {time_per_fx:.1f} min | Arrangement: {sim_beam} | SSD {s_ssd} cm")
        st.caption("Concept: In Cobalt, dose is given by time. Older source = longer time.")
        st.pyplot(plot_theratron_cobalt(s_gantry, s_field, s_field, s_beam_on, s_beam_on, decayed, s_ssd))
        st.caption("Concepts: 1. Penumbra = Blurry edges, source size 2 cm. 2. Decay = Half in 5.27 years. 3. Timer = Dose = Rate x Time. 4. Safety = Power OFF does not stop radiation. Drawer IN stops it.")
    else:
        st.markdown("### Real Cobalt - Hospital")
        st.caption("Enter real machine data. Upload treatment sheet / decay chart like DICOM in CTsim.")
        thera_model = st.selectbox("Theratron Model", ["Theratron 780", "Theratron Equinox 100", "Theratron Phoenix", "Theratron 780-C"], index=0, key="cobalt_d_model")
        model_info = {
            "Theratron 780": "Classic - SSD 80 cm - Most common",
            "Theratron Equinox 100": "Newer - Digital timer - SSD 80 / 100 cm",
            "Theratron Phoenix": "Latest - Digital console - MLC option",
            "Theratron 780-C": "780 upgraded - Better couch"
        }
        st.info(f"{thera_model}: {model_info[thera_model]}")
        st.markdown("#### Real Source Data")
        r1, r2 = st.columns(2)
        with r1:
            cal_date = st.date_input("Calibration Date", key="cobalt_d_cal")
            init_rate_r = st.number_input("Dose Rate at Calibration (Gy/min)", value=2.0, step=0.1, key="cobalt_d_init")
        with r2:
            today_date = st.date_input("Today Date", key="cobalt_d_today")
        try:
            elapsed_days = (today_date - cal_date).days
            elapsed_years = elapsed_days / 365.25 if elapsed_days >= 0 else 0
        except:
            elapsed_years = 0
        decayed_r = cobalt_decayed_rate(elapsed_years, init_rate_r)
        st.success(f"Source Age: {elapsed_years:.2f} years | Current Dose Rate: {decayed_r:.2f} Gy/min (Was {init_rate_r} Gy/min)")
        if decayed_r < 1.0:
            st.warning("Source is weak - Treatment time will be long. Source replacement needed.")
        st.markdown("#### Treatment Sheet / Decay Chart Upload")
        up = st.file_uploader("Upload Treatment Sheet / QA Sheet photo or PDF", type=["png", "jpg", "jpeg", "pdf"], key="cobalt_d_sheet")
        if up is not None:
            st.success(f"Uploaded: {up.name} - Verify Timer and Dose from this sheet.")
            if up.type and "image" in up.type:
                st.image(up, caption="Uploaded Treatment Sheet", use_column_width=True)
        st.markdown("#### Treatment Setup")
        beams = st.selectbox("Beam Arrangement", ["Single Field", "Parallel Opposed", "4-Field Box"], key="cobalt_d_beam")
        rc1, rc2 = st.columns(2)
        with rc1:
            r_gantry = st.slider("Gantry Angle", 0, 360, 0, 5, key="cobalt_d_r_gantry")
            r_fx = st.slider("Field X (cm)", 5, 35, 10, key="cobalt_d_r_fx")
        with rc2:
            r_couch = st.slider("Couch Angle", 0, 360, 0, 5, key="cobalt_d_r_couch")
            r_fy = st.slider("Field Y (cm)", 5, 35, 10, key="cobalt_d_r_fy")
        st.write(f"Field: {r_fx} x {r_fy} cm | Gantry {r_gantry} deg | Couch {r_couch} deg | SSD 80 cm | Arrangement: {beams}")
        st.caption("No MLC in Cobalt. Field made by Jaws + Cerrobend blocks only. IMRT / VMAT not possible.")
        dose_r = st.slider("Total Dose (Gy)", 10, 70, 60, key="cobalt_d_r_dose")
        fx_r = st.slider("Fractions", 10, 35, 30, key="cobalt_d_r_fx")
        time_r = (dose_r / fx_r) / decayed_r if decayed_r > 0 else 0
        st.write(f"Dose per fraction: {dose_r/fx_r:.2f} Gy | Real Timer: {time_r:.1f} min at {decayed_r:.2f} Gy/min")
        st.pyplot(plot_theratron_cobalt(r_gantry, r_fx, r_fy, True, True, decayed_r, 80))
        st.markdown("---")
        st.markdown("### Real QA - Quality Assurance")
        c_qa_freq = st.selectbox("QA Type", ["Daily QA", "Weekly QA", "Monthly QA"], key="cobalt_d_qa_type")
        cq1 = st.slider("Output - Measured Dose Rate (Gy/min)", 0.5, 2.5, round(decayed_r, 2), 0.05, key="cobalt_d_q1")
        cq2 = st.slider("Timer Error (sec)", 0.0, 5.0, 0.5, 0.1, key="cobalt_d_q2")
        cq3 = st.slider("Light Field vs Radiation Field Mismatch (mm)", 0.0, 3.0, 0.5, 0.1, key="cobalt_d_q3")
        cq4 = st.slider("Laser vs Isocenter Shift (mm)", 0.0, 3.0, 0.5, 0.1, key="cobalt_d_q4")
        cq5 = st.checkbox("Source Drawer Moves Smoothly ON/OFF?", value=True, key="cobalt_d_q5")
        cq6 = st.checkbox("Door Interlock Working?", value=True, key="cobalt_d_q6")
        cq7 = st.checkbox("Emergency Stop + Source Retract Working?", value=True, key="cobalt_d_q7")
        cq8 = st.checkbox("Radiation Monitor in Room Working?", value=True, key="cobalt_d_q8")
        real_pass = (abs(cq1 - decayed_r) <= 0.05) and (cq2 <= 1.0) and (cq3 <= 2.0) and (cq4 <= 1.0) and cq5 and cq6 and cq7 and cq8
        st.table({
            "QA Test": ["Output", "Timer", "Light Field", "Laser", "Drawer", "Door", "Emergency", "Monitor"],
            "Result": [f"{cq1} Gy/min", f"{cq2} sec", f"{cq3} mm", f"{cq4} mm", "OK" if cq5 else "FAIL", "OK" if cq6 else "FAIL", "OK" if cq7 else "FAIL", "OK" if cq8 else "FAIL"],
            "Tolerance": ["+/- 0.05", "< 1 sec", "< 2 mm", "< 1 mm", "Must be OK", "Must be OK", "Must be OK", "Must be OK"],
            "Status": ["PASS" if abs(cq1 - decayed_r) <= 0.05 else "FAIL", "PASS" if cq2 <= 1.0 else "FAIL", "PASS" if cq3 <= 2.0 else "FAIL", "PASS" if cq4 <= 1.0 else "FAIL", "PASS" if cq5 else "FAIL", "PASS" if cq6 else "FAIL", "PASS" if cq7 else "FAIL", "PASS" if cq8 else "FAIL"]
        })
        if real_pass:
            st.success(f"{c_qa_freq} PASSED - Safe for treatment.")
        else:
            st.error(f"{c_qa_freq} FAILED - Do NOT treat. Contact Physicist.")
if "PART 2" in part:
    st.subheader("Part 2 — Optics Behind It")
    st.caption("This Part is Pure Optics. Each module starts with an Optics Lab experiment, then shows its medical use.")
    optics_mirror = st.radio("Select Optics Module", ["CT Sim", "TPS", "LINAC", "Cobalt-60", "CSI Junction"], horizontal=True)

    def white_fig(w=6, h=3.2):
        fig, ax = plt.subplots(figsize=(w, h))
        fig.patch.set_facecolor('white'); ax.set_facecolor('white')
        ax.tick_params(colors='black'); ax.xaxis.label.set_color('black'); ax.yaxis.label.set_color('black'); ax.title.set_color('black')
        for s in ax.spines.values():
            s.set_color('#CCCCCC')
        return fig, ax

    # ======================================================
    # 1. CT SIM — ABSORPTION / BEER-LAMBERT
    # ======================================================
    if optics_mirror == "CT Sim":
        st.markdown("### 1. CT Sim — Absorption of Light (Beer-Lambert Law)")
        st.info("**In Optics:** When light passes through a coloured glass or solution, some light is absorbed. The darker the colour, the more absorption. This is the Beer-Lambert Law we study in Optics Lab.")
        st.success("**In Medical:** Here, instead of light we have X-Rays, and instead of coloured glass we have human tissue. Bone = Dark Colour (high absorption), Lung = Light Colour (low absorption).")
        st.latex(r"I = I_0 e^{-\mu x}")
        st.caption("In Optics: I0 = Incident Intensity, μ = Absorption Coefficient, x = Thickness. In Medical: μ = Tissue Density.")

        mu = st.slider("Absorption Coefficient μ — Make the glass colour darker", 0.1, 1.0, 0.3, 0.05)
        st.caption("0.1 = Light glass (like Lung) | 0.3 = Medium glass (like Soft Tissue) | 1.0 = Dark glass (like Bone)")

        x_arr = np.linspace(0, 20, 100)
        I_arr = np.exp(-mu * x_arr)
        fig, ax = white_fig()
        ax.plot(x_arr, I_arr, color="#1E40AF", linewidth=3, label=f"μ = {mu} (Your sample)")
        ax.fill_between(x_arr, I_arr, alpha=0.15, color="#1E40AF")
        ax.plot(x_arr, np.exp(-0.8*x_arr), color="#9CA3AF", linewidth=1.5, linestyle="--", label="Dark glass μ=0.8 (Bone)")
        ax.set_xlabel("Thickness x (cm) — Thickness of glass"); ax.set_ylabel("Outgoing Light I / I0")
        ax.set_title("Beer-Lambert Law — Darker Colour = Faster Fall in Light", fontweight="bold")
        ax.grid(True, alpha=0.3); ax.legend()
        st.pyplot(fig)

        fig2, ax2 = plt.subplots(figsize=(6, 2.5))
        fig2.patch.set_facecolor('white'); ax2.set_facecolor('white')
        ax2.add_patch(patches.Rectangle((-4.5, 0.5), 1.2, 1, facecolor="#1E40AF", edgecolor="black")); ax2.text(-3.9, 1, "Torch\nI0", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
        ax2.add_patch(patches.Rectangle((-1.5, 0.2), 3, 1.6, facecolor="#DBEAFE", edgecolor="black")); ax2.text(0, 1.3, "COLOURED GLASS", ha="center", fontsize=8, fontweight="bold", color="black")
        ax2.text(0, 0.6, "In Optics: Glass | In Medical: Patient", ha="center", fontsize=6, color="#6B7280")
        ax2.add_patch(patches.Rectangle((3.3, 0.5), 1.2, 1, facecolor="#111827", edgecolor="black")); ax2.text(3.9, 1, "SCREEN\nI", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
        ax2.annotate("", xy=(-1.5, 1), xytext=(-3.3, 1), arrowprops=dict(arrowstyle="->", color="#DC2626", lw=2))
        ax2.annotate("", xy=(3.3, 1), xytext=(1.5, 1), arrowprops=dict(arrowstyle="->", color="#1E40AF", lw=2))
        ax2.set_xlim(-5, 5); ax2.set_ylim(-0.2, 2.2); ax2.axis("off"); ax2.set_title("Optics Lab Diagram — Torch → Glass → Screen", fontweight="bold", color="black")
        st.pyplot(fig2)
        st.caption("CT scan is the same as the Absorption experiment in Optics. The only difference is that here we use X-Rays instead of visible light, because we need to see inside the tissue.")

    # ======================================================
    # 2. TPS — INTERFERENCE
    # ======================================================
    elif optics_mirror == "TPS":
        st.markdown("### 2. TPS — Young's Double Slit Interference")
        st.info("**In Optics:** In Young's experiment, light comes from 2 slits and forms Bright and Dark fringes on the screen. Where 2 waves add up = Bright Fringe. Where they cancel = Dark Fringe.")
        st.success("**In Medical:** Here, instead of slits we have Beams. Where many beams meet = Bright Fringe = Tumour (high dose). Where beams do not meet = Dark Fringe = Normal Organ (low dose). The job of TPS is to create these fringes.")
        st.latex(r"I = I_1 + I_2 + 2\sqrt{I_1 I_2}\cos\delta")
        st.caption("In Optics: δ = Path Difference. δ = 0 → Bright, δ = λ/2 → Dark. In Medical: δ = Overlap of beams.")

        n_beams = st.slider("Number of Slits / Beams", 1, 9, 6, 1)
        st.caption(f"In Optics: {n_beams} slits. In Medical: {n_beams} beams meeting at the tumour.")

        y = np.linspace(-5, 5, 500)
        I_y = (np.cos(y*2)**2) * np.exp(-y**2/8) * 100
        fig, ax = white_fig()
        ax.plot(y, I_y, color="#DC2626", linewidth=3)
        ax.fill_between(y, I_y, alpha=0.15, color="#DC2626")
        ax.set_xlabel("Position on Screen (Young's Screen)"); ax.set_ylabel("Intensity / Dose")
        ax.set_title("Young's Fringes = Dose Wash in TPS", fontweight="bold")
        ax.grid(True, alpha=0.3)
        ax.text(0, 95, "BRIGHT FRINGE\nTumour = High Dose", ha="center", fontsize=7, fontweight="bold", color="#DC2626", bbox=dict(facecolor="white", edgecolor="#DC2626", boxstyle="round,pad=0.3"))
        ax.text(2.4, 10, "DARK FRINGE\nNormal Organ = Low Dose", ha="center", fontsize=7, color="black")
        st.pyplot(fig)

        fig2, ax2 = plt.subplots(figsize=(5.5, 4))
        fig2.patch.set_facecolor('white'); ax2.set_facecolor('white')
        ax2.add_patch(patches.Circle((0, 0), 1.0, facecolor="#DC2626", edgecolor="black")); ax2.text(0, 0, "SCREEN\nTUMOUR", ha="center", va="center", fontsize=7, color="white", fontweight="bold")
        for i in range(n_beams):
            ang = math.radians(i * (360 / max(n_beams, 1)))
            ax2.plot([0, math.cos(ang)*3.2], [0, math.sin(ang)*3.2], color="#D4AF37", linewidth=2.5, alpha=0.9)
            ax2.text(math.cos(ang)*3.6, math.sin(ang)*3.6, f"S{i+1}", ha="center", fontsize=7, fontweight="bold", color="black")
        ax2.text(0, 4.2, f"Young's Experiment — {n_beams} Slits, Waves Meeting at Tumour", ha="center", fontsize=8, fontweight="bold", color="black")
        ax2.set_xlim(-4.5, 4.5); ax2.set_ylim(-4.5, 4.5); ax2.set_aspect("equal"); ax2.axis("off"); ax2.set_title("Optics → Medical Mapping", fontweight="bold", color="black")
        st.pyplot(fig2)
        st.caption("TPS is nothing new, it is just the use of Young's Interference. We want a Bright Fringe on the tumour and a Dark Fringe on the normal organ.")

    # ======================================================
    # 3. LINAC — REFLECTION + REFRACTION (LENS)
    # ======================================================
    elif optics_mirror == "LINAC":
        st.markdown("### 3. LINAC — Reflection (Mirror) + Refraction (Lens) + Laser")
        st.info("**In Optics:** 1) Mirror: i = r, light is reflected back. 2) Lens: Light is converged / diverged. 3) Laser: Coherent light, single wavelength, travels in a straight line.")
        st.success("**In Medical:** 1) Mirror = 45° mirror inside LINAC head, which throws the light field onto the patient. 2) Lens = Collimator / MLC, which shapes the beam like a lens shapes light. 3) Laser = Only for alignment, not for treatment.")
        st.latex(r"i = r \quad \text{(Law of Reflection)}")
        st.latex(r"c = f \lambda \quad , \quad E = \frac{hc}{\lambda}")
        st.caption("In Optics: Large λ → Low E (Laser). Small λ → High E (X-Ray / Gamma). That is why Laser is only visible on skin, while X-Ray reaches the tumour.")

        lam = st.slider("Wavelength λ (nm) — Optics Lab slider", 0.001, 700.0, 635.0)
        c_light = 3e8; f = c_light / (lam * 1e-9); E = 6.626e-34 * f
        col1, col2, col3 = st.columns(3)
        with col1: st.metric("Wavelength λ", f"{lam} nm")
        with col2: st.metric("Frequency f", f"{f:.2e} Hz")
        with col3: st.metric("Energy E", f"{E:.2e} J")
        if lam < 1:
            st.error("In Optics: Gamma / X-Ray — Very small λ → Very high Energy → Deep penetration")
        elif lam < 400:
            st.warning("In Optics: UV — Medium Energy")
        else:
            st.success("In Optics: Visible Laser 635 nm — Low Energy → Only on surface, will not go inside")

        lam_arr = np.array([0.001, 0.01, 1, 100, 635, 700])
        E_arr = 6.626e-34 * 3e8 / (lam_arr*1e-9)
        fig, ax = white_fig()
        ax.plot(lam_arr, E_arr, marker="o", color="#1E40AF", linewidth=3, markersize=7)
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Wavelength λ (nm) — Log"); ax.set_ylabel("Energy E (J) — Log")
        ax.set_title("Optics Rule: Small λ = High Energy", fontweight="bold"); ax.grid(True, alpha=0.3)
        ax.annotate("Gamma\nTreatment", xy=(0.001, E_arr[0]), fontsize=7, fontweight="bold", color="black")
        ax.annotate("Laser 635nm\nAlignment only", xy=(635, E_arr[4]), fontsize=7, fontweight="bold", color="black")
        st.pyplot(fig)

        fig2, ax2 = plt.subplots(figsize=(5.5, 3.2))
        fig2.patch.set_facecolor('white'); ax2.set_facecolor('white')
        ax2.plot([-2, 2], [-1, 1], color="#9CA3AF", linewidth=10, alpha=0.9); ax2.text(0, 0.6, "45° MIRROR", ha="center", fontsize=7, fontweight="bold", color="black")
        ax2.annotate("", xy=(0, 0), xytext=(-2, 2), arrowprops=dict(arrowstyle="->", color="#DC2626", lw=2.5)); ax2.text(-1.9, 2.2, "Incident i", fontsize=7, color="#DC2626", fontweight="bold")
        ax2.annotate("", xy=(2, 0), xytext=(0, 0), arrowprops=dict(arrowstyle="->", color="#D4AF37", lw=2.5)); ax2.text(1.6, 0.5, "Reflected r", fontsize=7, color="#92400E", fontweight="bold")
        ax2.text(0, -1.6, "Optics Lab: i = r | Medical: Mirror throws Light Field onto Patient", ha="center", fontsize=7, fontweight="bold", color="black", bbox=dict(facecolor="#FEF3C7", edgecolor="#D4AF37", boxstyle="round,pad=0.4"))
        ax2.set_xlim(-3, 3); ax2.set_ylim(-2.2, 3); ax2.set_aspect("equal"); ax2.axis("off"); ax2.set_title("Reflection Diagram — From Optics to Medical", fontweight="bold", color="black")
        st.pyplot(fig2)
        st.caption("The LINAC mirror is the same 45° mirror we study in Optics. And the Collimator does the same work as a Lens — focusing / shaping the beam.")

    # ======================================================
    # 4. COBALT — DIFFRACTION / PENUMBRA + INVERSE SQUARE
    # ======================================================
    elif optics_mirror == "Cobalt-60":
        st.markdown("### 4. Cobalt-60 — Diffraction (Penumbra) + Inverse Square Law")
        st.info("**In Optics:** When light passes through a wide slit, its edge is not sharp, it is blurred. This is called Diffraction. And if distance from a Point Source increases, Intensity falls as 1/d² — this is the Inverse Square Law.")
        st.success("**In Medical:** Cobalt source is 2 cm wide, not a point source. So its beam edge is blurred. This blur is called Penumbra. This is Diffraction.")
        st.latex(r"\text{Penumbra} = \text{Source Size} \times \frac{\text{SSD + Depth}}{\text{SSD}}")
        st.latex(r"I \propto \frac{1}{d^2}")

        d_src = st.slider("Slit / Source Size d (cm) — Width of slit in Optics", 1.0, 3.0, 2.0, 0.1)
        ssd = st.slider("Distance / SSD (cm)", 60, 100, 80, 5)
        penumbra = d_src * 1.2
        st.metric("Penumbra / Blur Width", f"{penumbra:.2f} cm", f"Slit {d_src} cm | Distance {ssd} cm")
        st.caption("Optics Rule: Wider slit → More blur. Medical Rule: Bigger source → Bigger penumbra.")

        fig, ax = white_fig()
        ax.add_patch(patches.Rectangle((-1, 2.5), 2, 0.5, facecolor="#374151", edgecolor="black")); ax.text(0, 2.75, f"Slit / Source d={d_src}cm", ha="center", fontsize=7, fontweight="bold", color="white")
        ax.plot([-d_src/2, -1], [2.5, -1], color="#DC2626", linewidth=2.5); ax.plot([d_src/2, 1], [2.5, -1], color="#DC2626", linewidth=2.5)
        ax.plot([-d_src/2, 1], [2.5, -1], color="#D4AF37", linewidth=1.5, linestyle="--"); ax.plot([d_src/2, -1], [2.5, -1], color="#D4AF37", linewidth=1.5, linestyle="--")
        ax.add_patch(patches.Rectangle((-1, -1.5), 2, 0.5, facecolor="#DC2626", alpha=0.9)); ax.text(0, -1.25, "UMBRA — Full Light", ha="center", fontsize=7, fontweight="bold", color="white")
        ax.add_patch(patches.Rectangle((-1.8, -1.5), 0.8, 0.5, facecolor="#FEF3C7", edgecolor="black")); ax.add_patch(patches.Rectangle((1.0, -1.5), 0.8, 0.5, facecolor="#FEF3C7", edgecolor="black"))
        ax.text(-1.4, -1.9, "PENUMBRA", ha="center", fontsize=6, color="black", fontweight="bold"); ax.text(1.4, -1.9, "PENUMBRA", ha="center", fontsize=6, color="black", fontweight="bold")
        ax.set_xlim(-3, 3); ax.set_ylim(-2.5, 3.5); ax.axis("off"); ax.set_title("Diffraction — Blur Edge of Light from a Slit", fontweight="bold", color="black")
        st.pyplot(fig)

        dist = np.linspace(50, 150, 100); inten = 10000 / (dist**2) * 100
        fig2, ax2 = white_fig()
        ax2.plot(dist, inten, color="#1E40AF", linewidth=3)
        ax2.set_xlabel("Distance d (cm) — From Source to Screen"); ax2.set_ylabel("Intensity")
        ax2.set_title("Inverse Square Law — Most Basic Rule of Optics", fontweight="bold"); ax2.grid(True, alpha=0.3)
        ax2.text(80, 25, "80 cm → 100%\n100 cm → 64%", fontsize=7, fontweight="bold", color="black", bbox=dict(facecolor="white", edgecolor="#CCCCCC", boxstyle="round,pad=0.3"))
        st.pyplot(fig2)
        st.caption("Penumbra is the same as the blur edge in Diffraction. Cobalt source is big, so its blur is big. LINAC source is small, so its edge is sharp.")

    # ======================================================
    # 5. CSI — INTERFERENCE AT JUNCTION
    # ======================================================
    else:
        st.markdown("### 5. CSI Junction — Interference at Junction")
        st.info("**In Optics:** When 2 waves meet at the same place, sometimes they add up to a bigger wave (Constructive), sometimes they cancel each other (Destructive). This is Young's Interference.")
        st.success("**In Medical:** In CSI, Brain field and Spine field meet at the junction. If they overlap → Constructive = Hot Spot (extra dose). If there is a gap → Destructive = Cold Spot (less dose).")
        st.latex(r"I = I_1 + I_2 + 2\sqrt{I_1 I_2}\cos\delta")

        gap = st.slider("Junction Gap / Overlap (cm) — Path difference of 2 waves", -1.0, 1.0, 0.0, 0.1)
        st.caption("0 = Perfect Interference | + Gap = Destructive | - Overlap = Constructive")
        x = np.linspace(-3, 3, 300)
        b1 = np.exp(-((x+gap/2+1)**2)/0.5); b2 = np.exp(-((x-gap/2-1)**2)/0.5)
        total = b1 + b2
        fig, ax = white_fig()
        ax.plot(x, b1, color="#DC2626", linestyle="--", label="Wave 1 — Brain Field", linewidth=2)
        ax.plot(x, b2, color="#111827", linestyle="--", label="Wave 2 — Spine Field", linewidth=2)
        ax.plot(x, total, color="#D4AF37", linewidth=3, label="Total — Interference Result")
        ax.fill_between(x, total, alpha=0.15, color="#D4AF37")
        ax.set_xlabel("Position — On Screen"); ax.set_ylabel("Intensity / Dose"); ax.set_title(f"Interference at Junction — Gap {gap} cm", fontweight="bold"); ax.legend(); ax.grid(True, alpha=0.3)
        st.pyplot(fig)
        if gap == 0:
            st.success("Perfect — Both waves met correctly, no Hot / Cold Spot")
        elif gap > 0:
            st.error(f"Gap {gap} cm = Destructive Interference = Cold Spot — Dose will be low")
        else:
            st.error(f"Overlap {abs(gap)} cm = Constructive Interference = Hot Spot — Dose will be high")
        st.caption("CSI Junction is the same as 2 waves meeting in Young. We correct it by Feathering, meaning we shift the junction a little every time, so that Hot Spot does not form at one place.")

    st.markdown("---")
    st.markdown("**Optics → Medical Summary Table:**")
    st.table({
        "Optics Concept": ["Absorption — Beer-Lambert", "Interference — Young", "Reflection — Mirror i=r", "Refraction — Lens", "Diffraction — Blur Edge", "Inverse Square Law"],
        "Optics Lab Example": ["Light decreasing through Coloured Glass", "Bright / Dark Fringes from 2 Slits", "Light bending from 45° Mirror", "Lens focusing Light", "Blur from Wide Slit", "Light decreasing as Torch moves away"],
        "Medical Use": ["CT Sim — Bone Bright, Lung Dark", "TPS — Tumour Bright, Organ Dark", "LINAC — Mirror throws Light Field onto Patient", "LINAC Collimator — Shapes the Beam", "Cobalt — Penumbra (Blur Edge)", "Cobalt / LINAC — Dose falls as Distance increases"]
    })

st.markdown("---")
st.markdown("""
<div style="background: white; border: 1px solid #CCCCCC; border-top: 4px solid #D4AF37; padding: 20px 22px; border-radius: 12px; text-align: center; color: black;">
  <div style="font-size: 18px; font-weight: 700; color: black;">Optics Behind Virtual RT Mirror App</div>
  <div style="font-size: 12.5px; color: #6B7280; margin-top: 4px;">Part 1: Simulation &nbsp;|&nbsp; Part 2: Pure Optics — Absorption, Reflection, Refraction, Interference, Diffraction</div>
  <div style="font-size: 12px; color: #92400E; font-weight: 600; margin-top: 8px; letter-spacing: 0.5px;">DEVELOPED BY: NAHEED &nbsp;|&nbsp; BS PHYSICS</div>
</div>
""", unsafe_allow_html=True) 
