import streamlit as st
import streamlit.components.v1 as components
import math
import io
import requests
import pydicom
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import base64
from dicom_utils import (
    DICOMValidationError,
    contour_matches_slice,
    dicom_to_pixels,
    load_dicom_series,
    validate_rtstruct_for_series,
)
from physics_utils import calculate_educational_mu, cobalt_decay, example_pdd
from qa_utils import cobalt_demo_qa_status, linac_demo_qa_status
from tutor_utils import MAX_QUESTION_CHARACTERS, fetch_tutor_answer

# --- 1. SAB SE PEHLE YE HONA CHAHIYE ---
st.set_page_config(
    page_title="Virtual RT Mirror | Radiotherapy Simulation",
    page_icon=":material/medical_services:",
    layout="wide",
    initial_sidebar_state="collapsed"
)

def img_to_base64(path):
    try:
        with open(path, "rb") as f:
            return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
    except:
        return ""

def show_room_photo(path, caption):
    image = img_to_base64(path)
    if image:
        st.markdown(
            f'<figure class="room-photo"><img src="{image}" alt="{caption}">'
            f'<figcaption>{caption}</figcaption></figure>',
            unsafe_allow_html=True,
        )

if "messages" not in st.session_state:
    st.session_state.messages = []

st.warning("Disclaimer: This app is an Educational Demo Only — Not for Real Treatment.")
st.markdown(
    """
    <style>
    div[data-testid="stSegmentedControl"] button { font-weight:600; }
    .workspace-progress { display:flex; align-items:center; justify-content:space-between;
      gap:16px; padding:12px 16px; margin:14px 0 18px; background:#141414;
      border:1px solid #2A2A2A; border-radius:12px; }
    .workspace-progress strong { color:#fff; font-size:13px; }
    .workspace-progress span { color:#aaa; font-size:12px; }
    .block-container { max-width:1440px; padding-top:1.4rem; padding-bottom:2rem; }
    .room-photo { margin:0; overflow:hidden; border:1px solid #2A2A2A; border-radius:14px; }
    .room-photo img { display:block; width:100%; height:240px; object-fit:cover; }
    .room-photo figcaption { padding:8px 12px; background:#141414; color:#aaa;
      font-size:12px; }
    </style>
    """,
    unsafe_allow_html=True,
)
selected_page = st.segmented_control(
    "Main navigation",
    ["Main App", "AI Tutor", "VR Mode"],
    default="Main App",
    key="top_nav_icons",
    label_visibility="collapsed",
)
page = {
    "Main App": "Main App",
    "AI Tutor": "AI Tutor",
    "VR Mode": "VR Mode",
}[selected_page]

visited_modules = st.session_state.setdefault("modules_visited", [])
mirror = st.session_state.get("mirror_tabs", "A — CT Sim")
if (
    page == "Main App"
    and st.session_state.get("sub", "Part 1") == "Part 1"
):
    active_module = st.session_state.get("mirror_tabs", "A — CT Sim")
    if active_module not in visited_modules:
        visited_modules.append(active_module)

# ======================================================
# VR MODE - Inside Virtual RT Mirror - 3D Curved + Real Pics
# ======================================================

if page == "VR Mode":
    st.title("VR Mode - Real 3D Machines")

    img_ct = img_to_base64("CT Sim.jpg")
    img_tps = img_to_base64("TPS.jpg")
    img_cobalt = img_to_base64("cobalt 60.jpg")
    img_linac = img_to_base64("linac.jpg")

    vr_room = st.selectbox("Room چنیں", ["CT Sim", "TPS", "Cobalt 60", "Linac"], key="vr_final_3d")
    c1, c2, c3 = st.columns(3)
    with c1:
        vr_gantry = st.slider("Gantry Angle", 0, 360, 0, 5, key="vr_g_final")
    with c2:
        vr_couch = st.slider("Couch X-Y", -1.0, 1.0, 0.0, 0.1, key="vr_c_final")
    with c3:
        vr_beam = st.toggle("Show simulated beam", value=False, key="vr_b_final")

    beam_label = "SIMULATED BEAM ON" if vr_beam else "SIMULATED BEAM OFF"
    beam_op = "0.9" if vr_beam else "0.0"
    beam_col = "0xff0000" if vr_beam else "0x333333"

    if vr_room == "CT Sim":
        main_img = img_ct; room_title = "1 - CT Sim"; room_color = "#60A5FA"
    elif vr_room == "TPS":
        main_img = img_tps; room_title = "2 - TPS"; room_color = "#C084FC"
    elif vr_room == "Cobalt 60":
        main_img = img_cobalt; room_title = "3 - Cobalt 60"; room_color = "#FCA5A5"
    else:
        main_img = img_linac; room_title = "4 - Linac"; room_color = "#FACC15"

    vr_html = f"""
    <div style="background:#000; padding:10px; border-radius:12px; text-align:center;">
      <img src="{main_img}" style="width:100%; max-height:230px; object-fit:cover; border-radius:12px; border:2px solid {room_color}; margin-bottom:8px;">
      <div id="box3d" style="width:100%; height:400px; background:#1a1a1a; border:2px solid {room_color}; border-radius:12px;"></div>
      <p style="color:{room_color}; font-weight:bold;">{room_title} | {beam_label} | Gantry {vr_gantry} | Couch {vr_couch}</p>
      <p style="color:#aaa; font-size:12px;">انگلی سے مشین کو گھماؤ</p>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <script>
      try{{
        var box = document.getElementById('box3d');
        var scene = new THREE.Scene();
        scene.background = new THREE.Color(0x1a1a1a);
        var cam = new THREE.PerspectiveCamera(60, box.clientWidth/400, 0.1, 100);
        cam.position.set(4, 3, 5);
        cam.lookAt(0,1,0);
        var ren = new THREE.WebGLRenderer();
        ren.setSize(box.clientWidth, 400);
        box.appendChild(ren.domElement);
        scene.add(new THREE.AmbientLight(0xffffff, 1.0));
        var floor = new THREE.Mesh(new THREE.PlaneGeometry(12,12), new THREE.MeshBasicMaterial({{color:0x333333}}));
        floor.rotation.x = -Math.PI/2; scene.add(floor);
        var g = new THREE.Group(); g.position.set(0,2.2,-1.2); g.rotation.z = {vr_gantry} * 3.14159 / 180; scene.add(g);
        var ring = new THREE.Mesh(new THREE.TorusGeometry(1.4, 0.2, 10, 40), new THREE.MeshBasicMaterial({{color:0xffffff}}));
        g.add(ring);
        var head = new THREE.Mesh(new THREE.BoxGeometry(0.8, 1.0, 0.8), new THREE.MeshBasicMaterial({{color:0xd4af37}}));
        head.position.set(0,-1.4,0); g.add(head);
        var stand = new THREE.Mesh(new THREE.BoxGeometry(0.5, 2.2, 0.5), new THREE.MeshBasicMaterial({{color:0x888888}}));
        stand.position.set(0,1.1,-1.2); scene.add(stand);
        var beam = new THREE.Mesh(new THREE.ConeGeometry(0.5, 1.8, 20), new THREE.MeshBasicMaterial({{color:{beam_col}, transparent:true, opacity:{beam_op}}}));
        beam.position.set(0,-2.3,0); beam.rotation.x = 3.14159; g.add(beam);
        var couch = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.12, 2.4), new THREE.MeshBasicMaterial({{color:0xffffff}}));
        couch.position.set({vr_couch}, 0.7, 0.5); scene.add(couch);
        var pat = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 1.6, 15), new THREE.MeshBasicMaterial({{color:0xfacc15}}));
        pat.rotation.x = 1.57; pat.position.set({vr_couch}, 0.95, 0.5); scene.add(pat);
        var isDown=false, px=0, rotY=0.7;
        box.addEventListener('touchstart', e=>{{isDown=true; px=e.touches[0].clientX;}}, {{passive:true}});
        box.addEventListener('touchmove', e=>{{ if(!isDown) return; rotY += (e.touches[0].clientX-px)*0.01; px=e.touches[0].clientX; cam.position.x = 5*Math.sin(rotY); cam.position.z = 5*Math.cos(rotY); cam.lookAt(0,1,0); }}, {{passive:true}});
        box.addEventListener('touchend', ()=>{{isDown=false;}});
        box.addEventListener('mousedown', e=>{{isDown=true; px=e.clientX;}});
        window.addEventListener('mousemove', e=>{{ if(!isDown) return; rotY += (e.clientX-px)*0.01; px=e.clientX; cam.position.x = 5*Math.sin(rotY); cam.position.z = 5*Math.cos(rotY); cam.lookAt(0,1,0); }});
        window.addEventListener('mouseup', ()=>{{isDown=false;}});
        function loop(){{ requestAnimationFrame(loop); ren.render(scene, cam); }}
        loop();
      }}catch(e){{ document.getElementById('box3d').innerHTML = '<p style="color:white; padding:20px;">3D لوڈ ہو رہا ہے... پیج کو ریفریش کرو</p>'; }}
    </script>
    """
    components.html(vr_html, height=750)
    st.stop()

if page == "AI Tutor":
# --- Girl Tutor Avatar ---
    import base64
    def get_AItutor_img():
        try:
            with open("AI tutor.jpg", "rb") as f:
                return "data:image/jpg;base64," + base64.b64encode(f.read()).decode()
        except:
            return ""

    AItutor_img = get_AItutor_img()

    st.markdown(f"""
    <div style="display:flex; align-items:center; gap:15px; background:#FFE4EC; padding:15px; border-radius:20px; border:2px solid #FFB6C1;">
        <img src="{AItutor_img}" style="width:110px; height:110px; border-radius:50%; object-fit:cover; border:3px solid #fff; box-shadow:0 4px 12px rgba(0,0,0,0.2);">
        <div>
            <h2 style="margin:0; color:#000;">Hi! I'm Aina </h2>
            <p style="margin:5px 0 0; color:#555;">Your RT Tutor | CT Sim • TPS • LINAC • Cobalt-60</p>
            <p style="margin:5px 0 0; background:#fff; padding:6px 12px; border-radius:20px; display:inline-block; font-size:13px;">Ask me anything about RT!</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.title(" AI Tutor")
    st.caption("Ask anything about RT /کے بارے میں کچھ بھی پوچھیں RT")

    # ---- 1. LANGUAGE ----
    lang_choice = st.radio("Choose Language / زبان چنیں:", [" English", " اردو (Urdu)", " Roman Urdu"], horizontal=True)
    if "English" in lang_choice:
        speak_lang = "en-US"; rec_lang = "en-US"; lang_key = "en"
        ai_instruction = "Use simple English, a short definition and example, and no more than 120 words."
        placeholder = "Ask anything about RT - e.g. What is QUANTEC?"; voice_label = "Voice Tutor"; mic_text = "Speak"
    elif "اردو" in lang_choice:
        speak_lang = "ur-PK"; rec_lang = "ur-PK"; lang_key = "ur"
        ai_instruction = "سادہ اردو میں مختصر تعریف اور مثال دیں، جواب 120 الفاظ سے کم رکھیں۔"
        placeholder = "Kuch bhi poochain - Misal: QUANTEC kya hai?"; voice_label = "وائس ٹیوٹر"; mic_text = "بولیں"
    else:
        speak_lang = "ur-PK"; rec_lang = "ur-PK"; lang_key = "roman"
        ai_instruction = "Roman Urdu mein mukhtasar definition aur misaal dein, jawab 120 alfaaz se kam rakhein."
        placeholder = "Kuch bhi poochain - Misal: QUANTEC kya hai?"; voice_label = "Voice Tutor - Roman Urdu"; mic_text = "Bolain"

    st.warning(
        "Tutor questions are sent to the external Pollinations service. "
        "Do not enter patient names, health information, or other sensitive data. "
        "Browser speech recognition may also be processed by your browser provider."
    )
    external_tutor_consent = st.checkbox(
        "I understand and want to use the external AI tutor.",
        key="external_tutor_consent",
    )
    if not external_tutor_consent:
        st.info("Enable the checkbox to use text or voice tutoring.")
        st.stop()

    st.markdown(f"### {voice_label}")

    # ---- 2. VOICE TUTOR - ENGLISH US / URDU PK ----
    components.html(f"""
    <div style="text-align:center; background:#1a1a1a; padding:15px; border-radius:12px; border:2px solid #D4AF37;">
      <button id="micBtn" style="background:#D4AF37; padding:12px 25px; border-radius:50px; font-weight:bold; cursor:pointer;">{mic_text}</button>
      <button id="stopBtn" style="background:#ff4444; color:white; padding:10px 20px; border-radius:50px; margin-left:8px; cursor:pointer;">Stop</button>
      <p id="youSaid" style="color:white;">You said: ---</p>
      <p id="aiSaid" style="color:#D4AF37; background:#2a2a2a; padding:10px; border-radius:8px; text-align:left;">AI Answer here...</p>
    </div>
    <script>
    const SPEAK_LANG = '{speak_lang}'; const LANG_KEY = '{lang_key}'; const AI_INST = `{ai_instruction}`;
    const MAX_QUESTION_LENGTH = {MAX_QUESTION_CHARACTERS};
    const micBtn=document.getElementById('micBtn'), stopBtn=document.getElementById('stopBtn');
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR){{
      micBtn.disabled=true;
      micBtn.innerText="Voice unavailable";
      document.getElementById('youSaid').innerText="This browser does not support speech recognition.";
    }}
    let rec = SR ? new SR() : null;
    if(rec){{ rec.lang='{rec_lang}'; rec.interimResults=false; }}
    let ALL_VOICES = [];
    function loadVoices(){{ if(window.speechSynthesis) ALL_VOICES = window.speechSynthesis.getVoices(); }}
    if(window.speechSynthesis){{ window.speechSynthesis.onvoiceschanged = loadVoices; loadVoices(); }}
    function cleanForSpeech(t){{ return t.replace(/\\*\\*/g,'').replace(/\\*/g,'').replace(/#/g,'').replace(/\\//g,' ya ').replace(/\\n/g,'. '); }}
    function pickVoice(){{
      if(SPEAK_LANG === 'en-US'){{
        let us = ALL_VOICES.filter(v => v.lang === 'en-US');
        return us.find(v => v.name.includes('Natural')) ||
               us.find(v => v.name.includes('Google US')) ||
               us.find(v => v.name.includes('Aria')) ||
               us.find(v => v.name.includes('Jenny')) ||
               us.find(v => v.name.includes('Guy')) ||
               us[0];
      }}
      else {{
        let pk = ALL_VOICES.filter(v => v.lang === 'ur-PK');
        return pk.find(v => v.name.includes('Uzma')) ||
               pk.find(v => v.name.includes('Asad')) ||
               pk.find(v => v.name.includes('Google')) ||
               pk[0] ||
               ALL_VOICES.find(v => v.lang === 'ur');
      }}
    }}
    function speak(t){{ if(!window.speechSynthesis || typeof SpeechSynthesisUtterance==='undefined') return; window.speechSynthesis.cancel(); let u = new SpeechSynthesisUtterance(cleanForSpeech(t)); u.lang = SPEAK_LANG; u.rate = 0.9; u.pitch = 1.0; let v = pickVoice(); if(v) u.voice = v; window.speechSynthesis.speak(u); }}
    micBtn.onclick=()=>{{ if(!rec) return; document.getElementById('youSaid').innerText="Listening... / Sun rahi hoon..."; micBtn.innerText="Recording..."; try{{rec.start();}}catch(e){{ document.getElementById('youSaid').innerText="Microphone could not start. Please try again."; micBtn.innerText="{mic_text}"; }} }};
    stopBtn.onclick=()=>{{ if(window.speechSynthesis) window.speechSynthesis.cancel(); if(rec){{ try{{rec.stop();}}catch(e){{}} }} micBtn.innerText="{mic_text}"; }};
    if(rec) rec.onresult=async(e)=>{{
      const q=e.results[0][0].transcript; document.getElementById('youSaid').innerText="You said: "+q; micBtn.innerText="{mic_text}"; document.getElementById('aiSaid').innerText="Thinking... / Soch rahi hoon...";
      if(q.length>MAX_QUESTION_LENGTH){{ document.getElementById('aiSaid').innerText="Please keep the question under "+MAX_QUESTION_LENGTH+" characters."; return; }}
      let lowQ = q.toLowerCase();
      if(lowQ.includes('yaar')||lowQ.includes('kya haal')||lowQ.includes('kese ho')||lowQ.includes('kaise ho')||lowQ.includes('hi')||lowQ.includes('hello')||lowQ.includes('salam')||lowQ.includes('how are you')){{
        let g = LANG_KEY==='ur' ? 'یار میں بالکل ٹھیک ہوں، تم سناؤ؟ آج آر ٹی میں کیا پڑھنا ہے؟' : (LANG_KEY==='roman' ? 'Yaar main bilkul theek hun, tum sunao? Aaj RT me kya parhna hai?' : 'I am doing great, how are you? What do you want to learn today?');
        document.getElementById('aiSaid').innerText="AI: "+g; speak(g); return;
      }}
      const prompt=`You are Radiotherapy Physics professor. Only answer about Radiotherapy, CT Sim, TPS, LINAC, Cobalt-60, CSI, Optics. ${{AI_INST}} Question: ${{q}}`;
      const controller=new AbortController(); const timer=setTimeout(()=>controller.abort(),20000);
      try{{ const r=await fetch("https://text.pollinations.ai/"+encodeURIComponent(prompt),{{signal:controller.signal}}); if(!r.ok) throw new Error("Tutor service unavailable"); let a=await r.text(); a = cleanForSpeech(a.slice(0,4000)); document.getElementById('aiSaid').innerText="AI: "+a; speak(a); }}
      catch(err){{ document.getElementById('aiSaid').innerText="Tutor unavailable or timed out. Please try again later."; }}
      finally{{ clearTimeout(timer); }}
    }};
    if(rec) rec.onerror=(e)=>{{ document.getElementById('youSaid').innerText="Mic Error: "+e.error+" - Dobara try karain"; micBtn.innerText="{mic_text}"; }};
    </script>
    """, height=300)

    # ---- 3. TEXT CHAT ----
    if "messages" not in st.session_state:
        st.session_state.messages = []
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"], avatar="AI tutor.jpg" if msg["role"]=="assistant" else None):
            st.markdown(msg["content"])
    if prompt := st.chat_input(placeholder):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant",avatar="AI tutor.jpg"):
            with st.spinner("Thinking... / Soch rahi hoon..."):
                pl = prompt.lower()
                if any(w in pl for w in ["yaar","kya haal","kese ho","kaise ho","hi","hello","salam","how are you"]):
                    if lang_key == "ur": ans = "یار میں بالکل ٹھیک ہوں، تم سناؤ؟ آج آر ٹی میں کیا پڑھنا ہے؟"
                    elif lang_key == "roman": ans = "Yaar main bilkul theek hun, tum sunao? Aaj RT me kya parhna hai?"
                    else: ans = "I am doing great, how are you? What do you want to learn today?"
                else:
                    try:
                        ans = fetch_tutor_answer(prompt, ai_instruction)
                        ans = ans.replace("**","").replace("*","").replace("#","").replace("/"," ya ")
                    except ValueError:
                        ans = f"Please keep the question between 1 and {MAX_QUESTION_CHARACTERS} characters."
                    except requests.RequestException:
                        ans = "Tutor unavailable or timed out. Please try again later."
                st.markdown(ans)
                st.session_state.messages.append({"role": "assistant", "content": ans})

    st.stop()
    
# Tutor khula ho to neeche wala Main App na chale, isse p wala NameError bhi khatam
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; background: #0A0A0A; color: #F1F1F1; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
    background: #0A0A0A !important; color: #F1F1F1;
}
[data-testid="stHeader"] { background: #0A0A0A; }
[data-testid="stAlert"] p { color: #1F2937 !important; }
.stProgress > div > div > div { background: #D4AF37; }
[data-testid="stAlertContentInfo"], [data-testid="stAlertContentSuccess"] {
    background: #171717 !important; border-left: 3px solid #D4AF37;
    border-radius: 8px; color: #E5E5E5 !important;
}
[data-testid="stAlertContentInfo"] p, [data-testid="stAlertContentSuccess"] p {
    color: #E5E5E5 !important;
}
div[data-testid="stNumberInput"] input {
    background: #141414 !important; color: #F1F1F1 !important;
    border-color: #333333 !important;
}
h1, h2, h3, h4 { font-family: 'Playfair Display', serif; color: #FFFFFF; }
p, label, span, div { color: #E5E5E5; }
.stRadio > div { background: #141414; padding: 8px 12px; border-radius: 10px; border: 1px solid #2A2A2A; }
.stSelectbox > div > div { border-radius: 8px !important; border: 1px solid #333333 !important; background: #141414 !important; color: white !important; }
.stSelectbox div[data-baseweb="select"] span { color: white !important; }
.stSlider > div > div > div > div { background: #D4AF37 !important; }
.stButton>button {
    border-radius: 8px !important; font-weight: 600 !important; height: 46px !important; font-size: 14px !important;
    background: #171717 !important; color: #F1F1F1 !important; border: 1px solid #333333 !important;
}
.stButton>button:hover { background: #242424 !important; color: #FFFFFF !important; border-color: #D4AF37 !important; }
div[data-testid="stBaseButton-primary"] > button { background: #D4AF37 !important; color: #000000 !important; border-color: #D4AF37 !important; }
div[data-testid="stExpander"] { background: #141414; border-radius: 10px; border: 1px solid #2A2A2A; }
div[data-testid="stExpander"] p { color: #E5E5E5; }
hr { border-color: #2A2A2A; }
[data-testid="stTable"] { background: #141414; }
table { color: white !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="background: linear-gradient(135deg, #000000 0%, #111111 55%, #1E1E1E 100%); border: 1px solid #2A2A2A; border-left: 4px solid #D4AF37; padding: 28px 24px; border-radius: 14px; color: white;">
  <div style="font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; color: #D4AF37; font-weight: 700;">Radiotherapy simulation &amp; learning</div>
  <div style="font-family: 'Playfair Display', serif; font-size: 32px; font-weight: 700; margin: 8px 0; line-height: 1.1; color: white;">Virtual RT Mirror</div>
  <div style="font-size: 14px; color: #BBBBBB;">CT Simulation &nbsp;→&nbsp; Treatment Planning &nbsp;→&nbsp; LINAC / Cobalt-60 Delivery</div>
</div>
""", unsafe_allow_html=True)
st.markdown(
    f'<div class="workspace-progress"><strong>Learning progress</strong>'
    f'<span>{len(visited_modules)} of 4 modules explored this session</span></div>',
    unsafe_allow_html=True,
)
st.progress(len(visited_modules) / 4)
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
# PART 1 / PART 2 - Stable Buttons
if "sub" not in st.session_state:
    st.session_state.sub = "Part 1"
p1, p2 = st.columns(2)
with p1:
    if st.button(" PART 1 | Simulation", use_container_width=True, type="primary" if st.session_state.sub=="Part 1" else "secondary"):
        st.session_state.sub = "Part 1"
        st.rerun()
with p2:
    if st.button(" PART 2 | Nuclear physics behind it", use_container_width=True, type="primary" if st.session_state.sub=="Part 2" else "secondary"):
        st.session_state.sub = "Part 2"
        st.rerun()
sub_page = st.session_state.sub
part = "PART 1 - Virtual RT Mirror" if sub_page == "Part 1" else "PART 2 - Nuclear physics Behind It"
ct_mode = "Simulated CT"
tps_mode = "Simulated TPS"

if "PART 1" in part:
    patient = st.selectbox("Select Patient / Site", list(PATIENTS.keys()))
    p = PATIENTS[patient]
    c1, c2, c3 = st.columns(3)
    with c1: prof_card("SITE", p["site"], "#D4AF37")
    with c2: prof_card("ORGAN AT RISK", p["oar"], "#FFFFFF")
    with c3: prof_card("PRESCRIBED DOSE", f"{p['dose']} Gy / {p['fx']} Fractions", "#B45309")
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
    st.caption("Choose a module to explore its workflow and interactive visuals.")
    modules = [
        ("A — CT Sim", "CT", "CT Simulation", "View anatomy and imaging"),
        ("B — TPS", "TPS", "Treatment Planning", "Explore dose and contours"),
        ("C — LINAC", "LINAC", "LINAC", "Explore the treatment machine"),
        ("D — Cobalt-60", "Co-60", "Cobalt-60", "Explore source decay and QA"),
    ]
    current_module = st.session_state.get("mirror_tabs", "A — CT Sim")

    def open_module(module):
        st.session_state["mirror_tabs"] = module
        explored = st.session_state.setdefault("modules_visited", [])
        if module not in explored:
            explored.append(module)

    module_columns = st.columns(4)
    for column, (module_id, icon, title, description) in zip(module_columns, modules):
        with column:
            st.markdown(
                f"""
                <div style="min-height:112px; padding:14px; margin-bottom:8px; background:#141414;
                            border:1px solid {'#D4AF37' if current_module == module_id else '#2A2A2A'};
                            border-radius:12px; border-top:3px solid {'#D4AF37' if current_module == module_id else '#333333'};">
                  <div style="font-size:16px; font-weight:700; letter-spacing:1px; color:#D4AF37;">{icon}</div>
                  <div style="font-size:13px; font-weight:700; color:#fff; margin-top:7px;">{title}</div>
                  <div style="font-size:11px; color:#aaa; margin-top:4px;">{description}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.button(
                "Open module" if current_module != module_id else "Selected",
                key=f"open_{module_id}",
                type="primary" if current_module == module_id else "secondary",
                use_container_width=True,
                disabled=current_module == module_id,
                on_click=open_module,
                args=(module_id,),
            )
    mirror = st.session_state.get("mirror_tabs", "A — CT Sim")
    if mirror not in st.session_state["modules_visited"]:
        st.session_state["modules_visited"].append(mirror)
    # Default values taake NameError na aaye
    ct_mode = "Simulated CT"
    tps_mode = "Simulated TPS"

    if mirror == "A — CT Sim":
        st.subheader("A — CT Simulation")
        img_ct = img_to_base64("CT Sim.jpg")
        st.markdown(f'<img src="{img_ct}" alt="CT simulation room" style="width:100%; height:240px; object-fit:cover; border-radius:15px;">', unsafe_allow_html=True)
        
        ct_mode = st.radio(
            "CT workflow",
            ["Simulation", "Real CT DICOM Preview"],
            horizontal=True,
            key="ct_workflow",
        )

    if ct_mode == "Real CT DICOM Preview":
        st.markdown("### Real CT data preview")
        st.caption("Uploaded DICOM is displayed for review only; this app is not a scanner or treatment system.")
        st.warning("Do not upload identifiable or sensitive patient data.")
        st.info("Apni poori CT ke saare .dcm files ek saath select karo")
        uploaded_files = st.file_uploader("CT DICOM Upload Karo", type=["dcm"], accept_multiple_files=True)
        
        if uploaded_files:
            try:
                datasets = load_dicom_series(uploaded_files)
            except DICOMValidationError as exc:
                st.error(str(exc))
                st.stop()
            if not datasets:
                st.error("No valid CT DICOM files were found.")
                st.stop()
            
            slice_num = st.slider("Real Slice Badlo", 0, len(datasets)-1, len(datasets)//2)
            ds = datasets[slice_num]
            
            window = st.selectbox("Window", ["Brain", "Lung", "Bone", "Soft Tissue"])
            
            try:
                img = ds.pixel_array.astype(float)
                img = img * float(ds.get("RescaleSlope", 1)) + float(
                    ds.get("RescaleIntercept", 0)
                )
            except (AttributeError, KeyError, TypeError, ValueError, RuntimeError):
                st.error("This CT slice could not be decoded. Check the DICOM pixel data.")
                st.stop()
            
            windows = {"Brain": (40, 80), "Lung": (-600, 1500), "Bone": (400, 1800), "Soft Tissue": (50, 350)}
            center, width = windows[window]
            low = center - width/2
            high = center + width/2
            img = np.clip(img, low, high)
            img = ((img - low) / (high - low) * 255).astype(np.uint8)
            
            st.image(img, caption=f"Uploaded CT - Slice {slice_num+1} / {len(datasets)}", use_column_width=True)
            st.write(f"Patient: Anonymous | Thickness: {ds.get('SliceThickness', 'Unknown')} mm")
        else:
            st.info("Upload a de-identified CT DICOM series to preview it here.")
    if ct_mode == "Simulation":
        st.markdown("### Simulated CT")
        # --- YAHAN SE TUMHARA PURANA CT SIM CODE SHURU HOGA ---
        scan_type = st.radio("Scan Protocol", ["1 — Plain Scan", "2 — Contrast Scan", "3 — Post-Contrast Scan"], horizontal=True)
        slice_no = st.slider("CT Slice Number", 1, 20, 10)
        if "Plain" in scan_type:
            bg = "white"; gtv_col = "#94A3B8"; gtv_alpha = 0.7; desc = "Plain scan: anatomy without contrast."
            enh = "No Enhancement"
        elif "Post" not in scan_type:
            bg = "white"; gtv_col = "#DC2626"; gtv_alpha = 0.9; desc = "Contrast scan: contrast highlights tissues and vessels."
            enh = "Bright Enhancement"
        else:
            bg = "white"; gtv_col = "#B45309"; gtv_alpha = 0.85; desc = "Post-contrast scan: shows later contrast changes."
            enh = "Washout Phase"
        st.write(desc)
        if st.button("ACQUIRE SIMULATED SCAN", use_container_width=True):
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
    """Loads and sorts a CT series from uploaded DICOM files."""
    return load_dicom_series(uploaded_files)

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
    st.subheader("B — Treatment Planning System")
    img_tps = img_to_base64("TPS.jpg")
    st.markdown(f'<img src="{img_tps}" alt="Treatment planning room" style="width:100%; height:240px; object-fit:cover; border-radius:15px;">', unsafe_allow_html=True)
            
    st.caption("Planning concepts.")
    tps_mode = st.radio(
        "TPS workflow",
        ["Simulation", "Real RTSTRUCT DICOM Preview"],
        horizontal=True,
        key="tps_workflow",
    )

    if tps_mode == "Real RTSTRUCT DICOM Preview":
        st.markdown("### Real DICOM structure preview")
        st.caption("Displays uploaded CT and RTSTRUCT contours only; it does not calculate or approve a clinical plan.")
        st.warning("Do not upload identifiable or sensitive patient data.")
        st.info("First upload CT, then upload the RTSTRUCT file (RS...dcm)")
        ct_files = st.file_uploader("1. Upload CT DICOM", type=["dcm"], accept_multiple_files=True, key="tps_ct")
        rs_file = st.file_uploader("2. Upload RTSTRUCT File (Only 1 file)", type=["dcm"], key="tps_rs")

        if ct_files and rs_file:
            try:
                ct_datasets = load_ct_series(ct_files)
            except DICOMValidationError as exc:
                st.error(str(exc))
                st.stop()
            if not ct_datasets:
                st.error("No valid CT file found.")
                st.stop()

            try:
                rs_file.seek(0)
                rs = pydicom.dcmread(io.BytesIO(rs_file.read()))
            except (OSError, pydicom.errors.InvalidDicomError, ValueError, AttributeError):
                st.error("The structure file could not be read as DICOM.")
                st.stop()

            try:
                validate_rtstruct_for_series(rs, ct_datasets)
            except DICOMValidationError as exc:
                st.error(str(exc))
                st.stop()

            if not hasattr(rs, "StructureSetROISequence") or not hasattr(rs, "ROIContourSequence"):
                st.error("RTSTRUCT is missing its ROI definitions or contours.")
                st.stop()
            if not rs.StructureSetROISequence or not rs.ROIContourSequence:
                st.error("RTSTRUCT contains no ROI definitions or contours to display.")
                st.stop()
            roi_names = {roi.ROINumber: roi.ROIName for roi in rs.StructureSetROISequence}
            st.write("--- **Structures Found:** ---")
            for name in roi_names.values():
                st.write(f"- {name}")

            selected_roi = st.multiselect("Which Marking to Show?", list(roi_names.values()), default=list(roi_names.values()))
            slice_no = st.slider("Change Slice", 0, len(ct_datasets)-1, len(ct_datasets)//2)
            ds = ct_datasets[slice_no]
            try:
                img = apply_window(ds, center=40, width=400)
            except (AttributeError, KeyError, TypeError, ValueError, RuntimeError):
                st.error("This CT slice could not be decoded. Check the DICOM pixel data.")
                st.stop()

            fig, ax = plt.subplots(figsize=(6, 6))
            ax.imshow(img, cmap='gray')
            color_map = {"GTV": "red", "CTV": "orange", "PTV": "yellow", "Heart": "pink", "Lung": "green", "Spinal Cord": "cyan", "Cord": "cyan", "Bladder": "blue", "Rectum": "purple"}

            seen = set()
            for roi_contour in rs.ROIContourSequence:
                roi_name = roi_names.get(roi_contour.ReferencedROINumber, "")
                if roi_name not in selected_roi or not hasattr(roi_contour, 'ContourSequence'):
                    continue
                for contour in roi_contour.ContourSequence:
                    if not contour_matches_slice(contour, ds):
                        continue
                    try:
                        px, py = dicom_to_pixels(contour.ContourData, ds)
                    except DICOMValidationError as exc:
                        st.error(str(exc))
                        st.stop()
                    c = get_roi_color(roi_name, color_map)
                    label = roi_name if roi_name not in seen else None
                    seen.add(roi_name)
                    ax.plot(px, py, color=c, linewidth=2, label=label)

            ax.set_title(f"RTSTRUCT Overlay — Slice {slice_no+1} / {len(ct_datasets)}")
            ax.axis('off')
            if seen:
                ax.legend()
            st.pyplot(fig)
            st.info("RTSTRUCT contours are shown on the selected CT slice.")
            st.caption("Verify contours in a trusted DICOM viewer.")

            st.stop()
        st.info("Upload both a de-identified CT series and its matching RTSTRUCT to view contours.")
        st.stop()

    st.markdown("### Simulated treatment plan")
    dose = st.slider("Prescription Dose (Gy)", 30, 70, p["dose"], 5)
    beam_type = st.selectbox("Beam Technique", ["VMAT — 2 Arcs", "IMRT — 5 Fields", "3D-CRT — 3 Fields", "SRS / SBRT — 1-2 Fractions"])
    tech_factor = {"VMAT — 2 Arcs": 0.38, "IMRT — 5 Fields": 0.45, "3D-CRT — 3 Fields": 0.58, "SRS / SBRT — 1-2 Fractions": 0.30}[beam_type]
    oar_dose = round(p["limit"] * tech_factor, 1)
    if "VMAT" in beam_type:
        st.caption("VMAT - Machine moves in circle. For Brain, Head-Neck, Pelvis.")
    elif "IMRT" in beam_type:
        st.caption("IMRT - 5 beams. Light high in one place, low in another. For Head-Neck, Prostate.")
    elif "SRS" in beam_type:
        st.caption("SRS / SBRT - Very sharp high dose. For very small Brain tumor. In 1-2 days only.")
    else:
        st.caption("3D-CRT - 3 beams. Simple. For Breast, Abdomen.")

    if patient == "CSI":
        st.warning("CSI — 3 Fields: Brain + Upper Spine + Lower Spine. Check Junction carefully.")
        st.caption("Accurate field matching is important at the CSI junction.")
        junction_gap = st.slider("Junction Gap / Overlap (cm)", -1.0, 1.0, 0.0, 0.1)
        if junction_gap == 0:
            st.info("No offset in this model.")
        elif junction_gap > 0:
            st.info(f"{junction_gap} cm gap — modeled cold region.")
        else:
            st.info(f"{abs(junction_gap)} cm overlap — modeled hot region.")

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
    st.info(
        f"{p['oar']}: {oar_dose} Gy (reference: {p['limit']} Gy)."
    )
    
    st.pyplot(plot_dvh(patient, p, dose, oar_dose, beam_type))
    st.caption("PTV shows target dose; OAR shows organ dose.")
    plan_signature = (patient, dose, beam_type, oar_dose)
    if st.button(
        "Approve simulated plan for learning review",
        use_container_width=True,
        key="approve_simulated_tps_plan",
    ):
        st.session_state["approved_simulated_plan"] = plan_signature
    if st.session_state.get("approved_simulated_plan") == plan_signature:
        st.success("Simulated plan approved for learning review only. This is not clinical approval.")
    else:
        st.caption("Approval applies only to the current simulated settings.")
# MU CALCULATOR
# ======================================================
if "PART 1" in part and mirror == "B — TPS":
    st.markdown("---")
    st.subheader("MU Calculator")
    st.info("Estimate MU from dose, depth, and dose-per-MU.")

    # --- Inputs ---
    c1, c2, c3 = st.columns(3)
    with c1:
        prescribed_dose = st.number_input("1. Prescribed Dose (cGy)", min_value=10, max_value=500, value=200, step=10, key="mu_dose")
        st.caption("Enter dose in cGy.")
    with c2:
        depth = st.slider("2. Tumor Depth (cm)", 0.0, 20.0, 5.0, 0.5, key="mu_depth")
        st.caption("How deep is the tumor?")
    with c3:
        dose_per_mu = st.number_input("3. Dose per 1 MU (cGy/MU)", min_value=0.5, max_value=2.0, value=1.0, step=0.1, key="mu_per")
        st.caption("Usually 1.0")

    # Educational PDD approximation shared with tests and the graph.
    pdd = example_pdd(depth)
    st.caption("PDD curve.")

    if st.button("Calculate MU", use_container_width=True, key="mu_calc_btn"):
        mu, pdd = calculate_educational_mu(prescribed_dose, depth, dose_per_mu)

        st.info(f"Estimated MU: **{mu:.0f}**.")

        m1, m2, m3 = st.columns(3)
        with m1:
            st.metric("Prescribed Dose", f"{prescribed_dose} cGy")
        with m2:
            st.metric(f"PDD at {depth} cm Depth", f"{pdd:.1f} %")
        with m3:
            st.metric("Final MU", f"{mu:.0f} MU")

        st.caption(
            f"PDD at {depth} cm: {pdd:.1f}%. "
            "Formula: MU = dose / ((PDD / 100) × dose per MU)."
        )

        # --- Small Graph ---
        import numpy as np
        import matplotlib.pyplot as plt
        depths = np.linspace(0, 20, 20)
        mus = [
            calculate_educational_mu(prescribed_dose, d, dose_per_mu)[0]
            for d in depths
        ]
        fig, ax = plt.subplots(figsize=(5, 2.5))
        ax.plot(depths, mus, color="#D4AF37", linewidth=2, marker="o", markersize=3)
        ax.axvline(depth, color="red", linestyle="--", label=f"Your Depth: {depth} cm")
        ax.set_xlabel("Depth (cm)")
        ax.set_ylabel("MU")
        ax.set_title("Depth Increases -> MU Increases")
        ax.legend()
        ax.grid(True, alpha=0.3)
        st.pyplot(fig)

    st.caption("In a real hospital, the Physicist also applies Output Factor, Wedge Factor, and Tray Factor.")
# ======================================================
# C — LINAC | D — COBALT-60
# FRACTION TRACKER - After LINAC / Cobalt - For BOTH
# ======================================================
fraction_tracker_is_simulated = (
    mirror == "C — LINAC"
    and st.session_state.get("linac_c_mode_v2", "Simulation") == "Simulation"
) or (
    mirror == "D — Cobalt-60"
    and st.session_state.get("cobalt_d_mode_v2", "Simulation") == "Simulation"
)
if "PART 1" in part and mirror in ("C — LINAC", "D — Cobalt-60") and fraction_tracker_is_simulated:
    st.markdown("---")
    st.subheader("Fraction Tracker")
    st.info("Not a patient treatment record.")

    # Safe values - will not crash even if p is changed
    safe_fx = int(p.get("fx", 25))
    safe_dose = int(p.get("dose", 50))

    total_fx = st.slider("Total Fractions", 1, 35, safe_fx, key="fx_total")
    done_fx = st.slider("Fractions Completed", 0, total_fx, 1, key="fx_done")

    dose_per_fx = round(safe_dose / total_fx, 2)
    given_dose = round(dose_per_fx * done_fx, 2)
    left_dose = round(safe_dose - given_dose, 2)
    left_fx = total_fx - done_fx

    f1, f2, f3 = st.columns(3)
    with f1:
        st.metric("Given Dose", f"{given_dose} Gy")
    with f2:
        st.metric("Remaining Dose", f"{left_dose} Gy")
    with f3:
        st.metric("Remaining Days", f"{left_fx} Days")

    st.progress(done_fx / total_fx if total_fx > 0 else 0)
    st.caption(f"Day {done_fx} / {total_fx} — Each day = {dose_per_fx} Gy")

    if done_fx == 0:
        st.info("No fractions completed yet.")
    elif done_fx < total_fx:
        st.info(f"{left_fx} fractions remain.")
    else:
        st.success("All fractions completed.")
# ======================================================
# HELPERS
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

# ======================================================
# WORKING DIAGRAM - LINAC
# ======================================================
def plot_varian_linac(gantry, field_x, field_y, beam_on, cbct, energy="6 MV", couch_x=0, couch_y=0):
    fig, ax = plt.subplots(figsize=(7, 6.5))
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.add_patch(patches.Rectangle((-15, -15), 30, 30, facecolor="#F3F4F6", edgecolor="#CCCCCC"))
    ax.text(-14, 14, "TREATMENT ROOM - VARIAN TRUEBEAM", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(14, 14, f"{energy}", ha="right", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(-14, -14, "SSD 100 cm | Isocenter (0,0)", fontsize=7, color="#6B7280")

    # Couch + Patient
    px, py = couch_x * 0.4, couch_y * 0.4
    ax.add_patch(patches.Rectangle((-1.5 + px, -7 + py), 3, 14, facecolor="white", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Ellipse((px, py), 4.8, 8.5, facecolor="#E5E7EB", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Circle((px, py + 0.5), 0.95, facecolor="#DC2626", edgecolor="black"))
    ax.text(px, py + 0.5, "GTV", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
    ax.text(px, py - 5.8, "COUCH + PATIENT", ha="center", fontsize=7, fontweight="bold", color="black")
    ax.plot([-1.2, 1.2], [0, 0], color="#DC2626", linewidth=1, linestyle="--")
    ax.plot([0, 0], [-1.2, 1.2], color="#DC2626", linewidth=1, linestyle="--")
    ax.text(1.5, 0.3, "ISOCENTER", fontsize=6, color="#DC2626", fontweight="bold")

    # Gantry
    ax.add_patch(patches.Circle((0, -11.5), 3.4, facecolor="white", edgecolor="black", linewidth=1.6))
    ax.text(0, -11.5, f"GANTRY\n{gantry} deg", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ang = math.radians(gantry)
    dx = math.sin(ang) * 9.8
    dy = math.cos(ang) * 9.8
    ax.plot([0, dx], [-8.5, dy], color="#374151", linewidth=13, solid_capstyle='round', alpha=0.95)

    # Head + MLC
    ax.add_patch(patches.FancyBboxPatch((dx - 2.8, dy - 1.9), 5.6, 3.8, boxstyle="round,pad=0.2", facecolor="white", edgecolor="black", linewidth=1.5))
    ax.text(dx, dy + 1.05, "VARIAN", ha="center", va="center", fontsize=7, color="#1E40AF", fontweight="bold")
    ax.text(dx, dy + 0.25, "TRUEBEAM HEAD", ha="center", va="center", fontsize=6, color="black", fontweight="bold")
    ax.text(dx, dy - 0.6, f"{field_x} x {field_y} cm", ha="center", va="center", fontsize=6, color="black")
    leaf_w = field_x / 10.0
    for i in range(5):
        ax.add_patch(patches.Rectangle((dx - 2.2, dy - 1.5 + i * 0.35), leaf_w * 0.4, 0.25, facecolor="#D4AF37", edgecolor="black", linewidth=0.5))
        ax.add_patch(patches.Rectangle((dx + 2.2 - leaf_w * 0.4, dy - 1.5 + i * 0.35), leaf_w * 0.4, 0.25, facecolor="#D4AF37", edgecolor="black", linewidth=0.5))

    # Beam
    if beam_on and cbct:
        half_w = 0.8 + field_x * 0.12
        ax.plot([dx, px - half_w], [dy, py + 0.5], color="#D4AF37", linewidth=2, alpha=0.7)
        ax.plot([dx, px + half_w], [dy, py + 0.5], color="#D4AF37", linewidth=2, alpha=0.7)
        ax.add_patch(patches.Polygon([[dx, dy], [px - half_w, py + 0.5], [px + half_w, py + 0.5]], facecolor="#D4AF37", alpha=0.22, edgecolor="#D4AF37"))
        ax.text(7.5, 7.5, f"SIMULATED BEAM ON\n{energy}\n{field_x} x {field_y} cm\nGantry {gantry} deg", ha="center", fontsize=8, fontweight="bold", color="#92400E", bbox=dict(facecolor="white", edgecolor="#D4AF37", boxstyle="round,pad=0.4"))
    elif beam_on and not cbct:
        ax.text(0, 7, "SIMULATED BEAM HIDDEN\nAlignment not matched", ha="center", fontsize=9, fontweight="bold", color="white", bbox=dict(facecolor="#DC2626", edgecolor="black", boxstyle="round,pad=0.5"))
    else:
        ax.text(7.5, 7.5, "SIMULATED BEAM OFF", ha="center", fontsize=8, fontweight="bold", color="#475569", bbox=dict(facecolor="white", edgecolor="#94A3B8", boxstyle="round,pad=0.4"))

    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)
    ax.set_aspect("equal")
    ax.set_title(f"Varian TrueBeam - Gantry {gantry} deg - Field {field_x} x {field_y} cm - {energy}", fontweight="bold", color="black")
    ax.axis("off")
    return fig

# ======================================================
# WORKING DIAGRAM - COBALT-60
# ======================================================
def plot_theratron_cobalt(gantry, field_x, field_y, beam_on, drawer_out, decayed_rate, ssd=80):
    fig, ax = plt.subplots(figsize=(7, 6.5))
    fig.patch.set_facecolor('white')
    ax.set_facecolor('white')
    ax.add_patch(patches.Rectangle((-15, -15), 30, 30, facecolor="#F3F4F6", edgecolor="#CCCCCC"))
    ax.text(-14, 14, "TREATMENT ROOM - THERATRON 780", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(14, 14, "Co-60  1.25 MeV", ha="right", fontsize=8, color="#6B7280", fontweight="bold")
    ax.text(-14, -14, f"SSD {ssd} cm | Isocenter (0,0) | Half-Life 5.27 y", fontsize=7, color="#6B7280")

    # Couch + Patient
    ax.add_patch(patches.Rectangle((-1.5, -7), 3, 14, facecolor="white", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Ellipse((0, 0), 4.8, 8.5, facecolor="#E5E7EB", edgecolor="black", linewidth=1.2))
    ax.add_patch(patches.Circle((0, 0.5), 0.95, facecolor="#DC2626", edgecolor="black"))
    ax.text(0, 0.5, "GTV", ha="center", va="center", fontsize=7, fontweight="bold", color="white")
    ax.text(0, -5.8, "COUCH + PATIENT", ha="center", fontsize=7, fontweight="bold", color="black")
    ax.plot([-1.2, 1.2], [0, 0], color="#DC2626", linewidth=1, linestyle="--")
    ax.plot([0, 0], [-1.2, 1.2], color="#DC2626", linewidth=1, linestyle="--")
    ax.text(1.5, 0.3, "ISOCENTER", fontsize=6, color="#DC2626", fontweight="bold")

    # Gantry
    ax.add_patch(patches.Circle((0, -11.5), 3.4, facecolor="white", edgecolor="black", linewidth=1.6))
    ax.text(0, -11.5, f"GANTRY\n{gantry} deg", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ang = math.radians(gantry)
    dx = math.sin(ang) * 9.8
    dy = math.cos(ang) * 9.8
    ax.plot([0, dx], [-8.5, dy], color="#374151", linewidth=13, solid_capstyle='round', alpha=0.95)

    # Head + Drawer
    ax.add_patch(patches.FancyBboxPatch((dx - 2.8, dy - 1.9), 5.6, 3.8, boxstyle="round,pad=0.2", facecolor="#FACC15", edgecolor="black", linewidth=1.5))
    ax.text(dx, dy + 1.05, "THERATRON", ha="center", va="center", fontsize=7, color="black", fontweight="bold")
    ax.text(dx, dy + 0.25, "COBALT-60 HEAD", ha="center", va="center", fontsize=6, color="black", fontweight="bold")
    ax.text(dx, dy - 0.6, f"{field_x} x {field_y} cm", ha="center", va="center", fontsize=6, color="black")
    drawer_txt = "DRAWER OUT" if drawer_out else "DRAWER IN"
    drawer_col = "#16A34A" if drawer_out else "#DC2626"
    ax.add_patch(patches.Rectangle((dx - 1.5, dy - 2.6), 3.0, 0.7, facecolor=drawer_col, edgecolor="black", linewidth=1))
    ax.text(dx, dy - 2.25, drawer_txt, ha="center", va="center", fontsize=6, color="white", fontweight="bold")
    ax.text(dx, dy - 3.2, "JAWS ONLY - NO MLC", ha="center", fontsize=6, color="black", fontweight="bold", bbox=dict(facecolor="white", edgecolor="black", boxstyle="round,pad=0.3"))

    # Beam - with Penumbra
    if beam_on and drawer_out:
        half_w = 0.8 + field_x * 0.12
        ax.plot([dx, -half_w - 0.6], [dy, 0.5], color="#FACC15", linewidth=1, alpha=0.4, linestyle="--")
        ax.plot([dx, half_w + 0.6], [dy, 0.5], color="#FACC15", linewidth=1, alpha=0.4, linestyle="--")
        ax.plot([dx, -half_w], [dy, 0.5], color="#EAB308", linewidth=2, alpha=0.8)
        ax.plot([dx, half_w], [dy, 0.5], color="#EAB308", linewidth=2, alpha=0.8)
        ax.add_patch(patches.Polygon([[dx, dy], [-half_w, 0.5], [half_w, 0.5]], facecolor="#FACC15", alpha=0.30, edgecolor="#EAB308"))
        ax.add_patch(patches.Polygon([[dx, dy], [-half_w - 0.6, 0.5], [half_w + 0.6, 0.5]], facecolor="#FACC15", alpha=0.10, edgecolor="none"))
        ax.text(7.5, 7.5, f"SIMULATED BEAM ON\nCo-60  1.25 MeV\n{field_x} x {field_y} cm\n{decayed_rate:.2f} Gy/min", ha="center", fontsize=8, fontweight="bold", color="#92400E", bbox=dict(facecolor="white", edgecolor="#EAB308", boxstyle="round,pad=0.4"))
        ax.text(0, 9.5, "PENUMBRA = Blurry Edges (Source 2 cm)", ha="center", fontsize=7, color="#92400E", fontweight="bold")
    elif beam_on and not drawer_out:
        ax.text(0, 7, "SIMULATED BEAM HIDDEN\nDrawer in - source in shield", ha="center", fontsize=9, fontweight="bold", color="white", bbox=dict(facecolor="#DC2626", edgecolor="black", boxstyle="round,pad=0.5"))
    else:
        ax.text(7.5, 7.5, "SIMULATED BEAM OFF\nSource in shield", ha="center", fontsize=8, fontweight="bold", color="#475569", bbox=dict(facecolor="white", edgecolor="#94A3B8", boxstyle="round,pad=0.4"))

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
    st.subheader("C — Linear Accelerator")
    img_linac = img_to_base64("linac.jpg")
    st.markdown(f'<img src="{img_linac}" alt="LINAC treatment room" style="width:100%; height:240px; object-fit:cover; border-radius:15px;">', unsafe_allow_html=True)
    st.caption("LINAC makes high-energy X-rays with electricity. No radioactive source inside.")

    linac_mode = st.radio(
        "LINAC workflow",
        ["Simulation", "Manual reference values"],
        horizontal=True,
        key="linac_c_mode_v2",
    )

    if linac_mode == "Manual reference values":
        st.markdown("### Manual reference values")
        st.info("No real plan is loaded and no treatment machine is connected.")
        col_v1, col_v2, col_v3 = st.columns(3)
        with col_v1:
            st.markdown("**1. Case**")
            case = st.selectbox("Treatment Site", ["Brain", "Head and Neck", "CSI", "Left Breast", "Right Breast", "Abdomen", "Pelvis"], key="linac_c_case")
            auto_tech = {"Brain": "VMAT", "Head and Neck": "VMAT", "CSI": "VMAT", "Left Breast": "3D-CRT", "Right Breast": "3D-CRT", "Abdomen": "3D-CRT", "Pelvis": "VMAT"}
            technique = auto_tech[case]
            st.info(f"Technique: {technique}")
        with col_v2:
            st.markdown("**2. Alignment**")
            st.selectbox("Imaging Method", ["CBCT", "kV-kV Pair", "MV Portal"], key="linac_c_imaging")
            match_mm = st.slider("Match Shift (mm)", 0.0, 5.0, 0.8, 0.1, key="linac_c_match")
            if match_mm <= 2.0:
                st.info(f"{match_mm} mm is within the shown range.")
            else:
                st.warning(f"{match_mm} mm is outside the shown range.")
        with col_v3:
            st.markdown("**3. Timing**")
            mu = st.number_input("MU", 0, 2000, 250, key="linac_c_mu")
            dose_rate = st.slider("Rate (MU/min)", 100, 2400, 600, 100, key="linac_c_rate")
            st.write(f"Estimated time: {mu / dose_rate:.1f} min")
        st.stop()

    st.markdown("### Simulated machine")
    # --- LINAC Controls: Gantry + Field X1 X2 Y1 Y2 + Energy + Couch ---
    st.markdown("### Machine Setup")
    lc1, lc2, lc3 = st.columns(3)
    with lc1:
        gantry = st.slider("Gantry Angle", 0, 360, 0, 5, key="linac_c_gantry")
        energy = st.selectbox("Energy", ["6 MV", "6 MV FFF", "10 MV", "10 MV FFF", "15 MV", "6 MeV", "9 MeV", "12 MeV"], key="linac_c_energy")
    with lc2:
        x1 = st.slider("X1 (cm)", 0.0, 20.0, 5.0, 0.5, key="linac_c_x1")
        x2 = st.slider("X2 (cm)", 0.0, 20.0, 5.0, 0.5, key="linac_c_x2")
    with lc3:
        y1 = st.slider("Y1 (cm)", 0.0, 20.0, 5.0, 0.5, key="linac_c_y1")
        y2 = st.slider("Y2 (cm)", 0.0, 20.0, 5.0, 0.5, key="linac_c_y2")
    field_x, field_y, field_sym, shift_x, shift_y = get_field_info(x1, x2, y1, y2)
    st.info(f"Field: {field_x:.1f} x {field_y:.1f} cm | {field_sym}")

    cx = st.slider("Couch X (cm)", -10, 10, 0, key="linac_c_cx")
    cy = st.slider("Couch Y (cm)", -10, 10, 0, key="linac_c_cy")

    # --- Beam Control ---
    st.caption("Controls below update the diagram only; no machine is connected.")
    cbct = st.checkbox("Alignment marked as matched", value=True, key="linac_c_cbct")
    if not cbct:
        st.warning("Alignment is not marked as matched.")
    if "beam_on_state" not in st.session_state:
        st.session_state.beam_on_state = False
    b1, b2 = st.columns(2)
    with b1:
        if st.button("SHOW SIMULATED BEAM", use_container_width=True, key="linac_c_beam_on"):
            if not cbct:
                st.warning("Beam remains hidden until alignment is marked matched.")
            else:
                st.session_state.beam_on_state = True
    with b2:
        if st.button("HIDE SIMULATED BEAM", use_container_width=True, key="linac_c_beam_off"):
            st.session_state.beam_on_state = False
    beam_on = st.session_state.beam_on_state
    if beam_on and cbct:
        st.info(f"Beam shown - {field_x} x {field_y} cm at Gantry {gantry} deg - {energy}.")
    elif beam_on and not cbct:
        st.info("Beam hidden because alignment is not marked matched.")
    else:
        st.info("Beam is hidden.")

    st.pyplot(plot_varian_linac(gantry, field_x, field_y, beam_on, cbct, energy, cx, cy))
    st.caption("How it works: Electron Gun -> Waveguide -> Bending Magnet -> Target -> X-ray -> MLC shapes beam -> Tumor.")
    st.caption("LINAC has no radioactive source. Power OFF = Radiation OFF.")

    st.markdown("---")
    st.markdown("### Sample LINAC QA Checklist")
    qa_freq = st.selectbox("Checklist Schedule", ["Daily", "Weekly", "Monthly"], key="linac_c_checklist_schedule")
    q1 = st.slider("Output - Measured Dose (cGy) for 100 MU", 90, 110, 100, 1, key="linac_c_q1")
    q2 = st.slider("Flatness (%)", 0.0, 5.0, 1.5, 0.1, key="linac_c_q2")
    q3 = st.slider("Symmetry (%)", 0.0, 5.0, 1.0, 0.1, key="linac_c_q3")
    q4 = st.slider("Laser vs Isocenter Shift (mm)", 0.0, 3.0, 0.5, 0.1, key="linac_c_q4")
    q5 = st.slider("Light Field vs Radiation Field Mismatch (mm)", 0.0, 3.0, 0.5, 0.1, key="linac_c_q5")
    q6 = st.checkbox("Door Interlock Working?", value=True, key="linac_c_q6")
    q7 = st.checkbox("Emergency Stop Working?", value=True, key="linac_c_q7")
    q8 = st.checkbox("Gantry / Couch Movement OK?", value=True, key="linac_c_q8")
    linac_checks = linac_demo_qa_status(q1, q2, q3, q4, q5, q6, q7, q8)
    st.table({
        "Check": list(linac_checks),
        "Result": [f"{q1} cGy", f"{q2}%", f"{q3}%", f"{q4} mm", f"{q5} mm", "Checked" if q6 else "Not checked", "Checked" if q7 else "Not checked", "Checked" if q8 else "Not checked"],
        "Reference": ["98-102 cGy", "< 3%", "< 2%", "< 1 mm", "< 2 mm", "Checked", "Checked", "Checked"],
        "Status": ["Within range" if passed else "Outside range" for passed in linac_checks.values()]
    })
    if all(linac_checks.values()):
        st.info(f"{qa_freq}: all values are within the displayed ranges.")
    else:
        st.warning(f"{qa_freq}: one or more values are outside the displayed ranges.")

# ======================================================
# D - COBALT-60
# ======================================================
if "PART 1" in part and mirror == "D — Cobalt-60":
    st.subheader("D — Cobalt-60 Unit")
    img_cobalt = img_to_base64("cobalt 60.jpg")
    st.markdown(f'<img src="{img_cobalt}" alt="Cobalt-60 treatment room" style="width:100%; height:240px; object-fit:cover; border-radius:15px;">', unsafe_allow_html=True)
    st.caption("Machine: Theratron - Made by Theratronics International Ltd., Canada. Observed at CENAR, Quetta.")

    cobalt_mode = st.radio(
        "Cobalt-60 workflow",
        ["Simulation", "Manual reference values"],
        horizontal=True,
        key="cobalt_d_mode_v2",
    )

    # ---------- SIMULATED ----------
    if cobalt_mode == "Simulation":
        st.markdown("### Simulated Cobalt-60 unit")
        st.info("Model: Theratron 780 (Simulated) | Source: Co-60 | Energy 1.25 MeV | SSD 80 cm | Half-Life 5.27 years")

        sim_beam = st.radio("Beam Arrangement", ["Single Field", "Parallel Opposed", "4-Field Box"], horizontal=True, key="cobalt_d_sim_beam")
        if sim_beam == "Single Field":
            st.caption("Single Field: 1 field. Palliative / simple case.")
        elif sim_beam == "Parallel Opposed":
            st.caption("Parallel Opposed: 2 fields opposite. Pelvis / Chest.")
        else:
            st.caption("4-Field Box: 4 fields - Front, Back, Left, Right. Best dose in middle.")

        # --- Field Setting X1 X2 Y1 Y2 - NEW ---
        st.markdown("### Field Setting")
        cf1, cf2 = st.columns(2)
        with cf1:
            c_x1 = st.slider("X1 (cm)", 0.0, 20.0, 5.0, 0.5, key="cobalt_d_sim_x1")
            c_x2 = st.slider("X2 (cm)", 0.0, 20.0, 5.0, 0.5, key="cobalt_d_sim_x2")
        with cf2:
            c_y1 = st.slider("Y1 (cm)", 0.0, 20.0, 5.0, 0.5, key="cobalt_d_sim_y1")
            c_y2 = st.slider("Y2 (cm)", 0.0, 20.0, 5.0, 0.5, key="cobalt_d_sim_y2")
        s_field_x, s_field_y, s_sym, s_sx, s_sy = get_field_info(c_x1, c_x2, c_y1, c_y2)
        st.info(f"Field: {s_field_x:.1f} x {s_field_y:.1f} cm | {s_sym}")

        c1, c2 = st.columns(2)
        with c1:
            s_gantry = st.slider("Gantry Angle", 0, 360, 0, 15, key="cobalt_d_sim_gantry")
            s_ssd = st.slider("SSD (cm)", 60, 100, 80, 5, key="cobalt_d_sim_ssd")
        with c2:
            s_beam_on = st.toggle("Show simulated beam (drawer out)", value=True, key="cobalt_d_sim_beam_on")

        years = st.slider("Source Age (Years) - Simulated", 0.0, 10.0, 2.0, key="cobalt_d_sim_years")
        init_rate = 2.0
        decayed = cobalt_decay(init_rate, years)
        st.info(f"Rate after {years} years: {decayed:.2f} Gy/min.")

        dose_c = st.slider("Total Dose (Gy)", 10, 70, 60, key="cobalt_d_sim_dose")
        fx = st.slider("Fractions", 10, 35, 30, key="cobalt_d_sim_fx")
        dose_per_fx = dose_c / fx
        time_per_fx = dose_per_fx / decayed if decayed > 0 else 0
        st.write(f"Dose per fraction: {dose_per_fx:.2f} Gy | Timer: {time_per_fx:.1f} min | Arrangement: {sim_beam} | SSD {s_ssd} cm")
        st.pyplot(plot_theratron_cobalt(s_gantry, s_field_x, s_field_y, s_beam_on, s_beam_on, decayed, s_ssd))
        st.caption("Dose depends on source strength and exposure time. The source remains radioactive when power is off.")

    # ---------- ENTERED-VALUE EXAMPLE ----------
    else:
        st.markdown("### Manual reference values")
        st.info("Values and uploaded sheets are for display only. No Cobalt-60 machine is connected.")
        st.caption("Use non-identifiable values only.")
        thera_model = st.selectbox("Theratron Model", ["Theratron 780", "Theratron Equinox 100", "Theratron Phoenix", "Theratron 780-C"], index=0, key="cobalt_d_model")
        model_info = {
            "Theratron 780": "Classic - SSD 80 cm - Most common",
            "Theratron Equinox 100": "Newer - Digital timer - SSD 80 / 100 cm",
            "Theratron Phoenix": "Latest - Digital console - MLC option",
            "Theratron 780-C": "780 upgraded - Better couch"
        }
        st.info(f"{thera_model}: {model_info[thera_model]}")

        st.markdown("#### Source Values")
        r1, r2 = st.columns(2)
        with r1:
            cal_date = st.date_input("Calibration Date", key="cobalt_d_cal")
            init_rate_r = st.number_input("Dose Rate at Calibration (Gy/min)", min_value=0.0, value=2.0, step=0.1, key="cobalt_d_init")
        with r2:
            today_date = st.date_input("Date", key="cobalt_d_today")
        elapsed_days = (today_date - cal_date).days
        if elapsed_days < 0:
            st.error("Calibration date cannot be after the selected date.")
            st.stop()
        elapsed_years = elapsed_days / 365.25
        decayed_r = cobalt_decay(init_rate_r, elapsed_years)
        st.info(f"Estimated rate: {decayed_r:.2f} Gy/min after {elapsed_years:.2f} years.")

        # --- Field Setting X1 X2 Y1 Y2 ---
        st.warning("Only upload synthetic or de-identified documents.")
        st.markdown("#### Treatment Sheet / Decay Chart Upload")
        up = st.file_uploader("Upload Treatment Sheet / QA Sheet photo or PDF", type=["png", "jpg", "jpeg", "pdf"], key="cobalt_d_sheet")
        if up is not None:
            st.info(f"Uploaded {up.name} for display only; its contents are not checked or verified.")
            if up.type and "image" in up.type:
                st.image(up, caption="Uploaded Treatment Sheet", use_column_width=True)

        st.markdown("### Sample Cobalt QA Checklist")
        c_qa_freq = st.selectbox("Checklist Schedule", ["Daily", "Weekly", "Monthly"], key="cobalt_d_checklist_schedule")
        cq1 = st.slider("Measured dose rate (Gy/min)", 0.0, 2.5, round(decayed_r, 2), 0.05, key="cobalt_d_q1")
        cq2 = st.slider("Timer Error (sec)", 0.0, 5.0, 0.5, 0.1, key="cobalt_d_q2")
        cq3 = st.slider("Light Field vs Radiation Field Mismatch (mm)", 0.0, 3.0, 0.5, 0.1, key="cobalt_d_q3")
        cq4 = st.slider("Laser vs Isocenter Shift (mm)", 0.0, 3.0, 0.5, 0.1, key="cobalt_d_q4")
        cq5 = st.checkbox("Source Drawer Moves Smoothly ON/OFF?", value=True, key="cobalt_d_q5")
        cq6 = st.checkbox("Door Interlock Working?", value=True, key="cobalt_d_q6")
        cq7 = st.checkbox("Emergency Stop + Source Retract Working?", value=True, key="cobalt_d_q7")
        cq8 = st.checkbox("Radiation Monitor in Room Working?", value=True, key="cobalt_d_q8")
        cobalt_checks = cobalt_demo_qa_status(
            cq1, decayed_r, cq2, cq3, cq4, cq5, cq6, cq7, cq8
        )
        st.table({
            "Check": list(cobalt_checks),
            "Result": [f"{cq1} Gy/min", f"{cq2} sec", f"{cq3} mm", f"{cq4} mm", "Checked" if cq5 else "Not checked", "Checked" if cq6 else "Not checked", "Checked" if cq7 else "Not checked", "Checked" if cq8 else "Not checked"],
            "Reference": ["+/- 0.05", "< 1 sec", "< 2 mm", "< 1 mm", "Checked", "Checked", "Checked", "Checked"],
            "Status": ["Within range" if passed else "Outside range" for passed in cobalt_checks.values()]
        })
        if all(cobalt_checks.values()):
            st.info(f"{c_qa_freq}: all values are within the displayed ranges.")
        else:
            st.warning(f"{c_qa_freq}: one or more values are outside the displayed ranges.")

if "PART 2" in part:
    st.subheader("Part 2 — Nuclear Physics Behind It")
    nuclear_mirror = st.radio("Select Nuclear Module", ["CT Sim", "TPS", "LINAC", "Cobalt-60", "CSI Junction"], horizontal=True)

    def white_fig(w=6, h=3.2):
        fig, ax = plt.subplots(figsize=(w, h))
        fig.patch.set_facecolor('white'); ax.set_facecolor('white')
        ax.tick_params(colors='black'); ax.xaxis.label.set_color('black'); ax.yaxis.label.set_color('black'); ax.title.set_color('black')
        for s in ax.spines.values():
            s.set_color('#CCCCCC')
        return fig, ax

    # ===== 1. CT SIM =====
    if nuclear_mirror == "CT Sim":
        st.markdown("### 1. CT Sim — X-Ray Production + Beer-Lambert Law")
        show_room_photo("CT Sim.jpg", "CT simulation room")
        st.caption("Bremsstrahlung: electrons slowing in the tungsten target emit X-rays. Beer-Lambert law: X-ray intensity falls exponentially through tissue.")
        st.latex(r"I = I_0 e^{-\mu x}")
        st.caption("I₀ is incident intensity, I is transmitted intensity, μ is the tissue attenuation coefficient, and x is the path length.")
        mu = st.slider("Tissue absorption (μ)", 0.1, 1.0, 0.3, 0.05)
        x_arr = np.linspace(0, 20, 100); I_arr = np.exp(-mu * x_arr)
        fig, ax = white_fig()
        ax.plot(x_arr, I_arr, color="#1E40AF", linewidth=3, label=f"Your Tissue μ={mu}")
        ax.fill_between(x_arr, I_arr, alpha=0.15, color="#1E40AF")
        ax.plot(x_arr, np.exp(-0.8*x_arr), color="#9CA3AF", linestyle="--", label="Bone μ=0.8")
        ax.set_xlabel("Thickness (cm)"); ax.set_ylabel("X-rays transmitted"); ax.set_title("X-Ray Attenuation", fontweight="bold"); ax.grid(True, alpha=0.3); ax.legend()
        st.pyplot(fig)

    # ===== 2. TPS =====
    elif nuclear_mirror == "TPS":
        st.markdown("### 2. TPS — Absorbed Dose + Beam Addition")
        show_room_photo("TPS.jpg", "Treatment planning room")
        st.caption("Absorbed dose is energy deposited per unit mass; its SI unit is the gray (1 Gy = 1 J/kg). The superposition principle adds dose from each beam.")
        st.latex(r"D = \frac{E}{m} \quad , \quad D_{total} = \sum_i D_i")
        st.caption("D is dose, E is absorbed energy, m is mass, and Dᵢ is the contribution from beam i.")
        st.latex(r"\mathrm{MU} = \frac{D}{(PDD/100)\times c}")
        st.caption("For this simplified MU estimate, D is prescribed dose, PDD is the percentage depth dose, and c is dose per MU.")
        n_beams = st.slider("Number of beams", 1, 9, 6, 1)
        y = np.linspace(-5, 5, 500); I_y = (np.cos(y*2)**2) * np.exp(-y**2/8) * 100
        fig, ax = white_fig()
        ax.plot(y, I_y, color="#DC2626", linewidth=3); ax.fill_between(y, I_y, alpha=0.15, color="#DC2626")
        ax.set_xlabel("Position"); ax.set_ylabel("Relative dose"); ax.set_title(f"Beam Overlap: {n_beams} Beams", fontweight="bold"); ax.grid(True, alpha=0.3)
        st.pyplot(fig)

    # ===== 3. LINAC =====
    elif nuclear_mirror == "LINAC":
        st.markdown("### 3. LINAC — Electron Acceleration + Bremsstrahlung")
        show_room_photo("linac.jpg", "LINAC treatment room")
        st.caption("Acceleration: an electron gains energy across an electric potential. Bremsstrahlung: electrons braking in a target produce X-rays.")
        st.latex(r"E = eV")
        st.caption("E is energy gained, e is the electron charge, and V is the accelerating voltage. This is a simplified relation.")
        energy = st.slider("Electron energy (MeV)", 4, 18, 6, 1)
        lam_arr = np.array([4, 6, 10, 15, 18]); depth_arr = lam_arr * 1.5
        fig, ax = white_fig()
        ax.plot(lam_arr, depth_arr, marker="o", color="#1E40AF", linewidth=3, markersize=7)
        ax.set_xlabel("Electron energy (MeV)"); ax.set_ylabel("Relative penetration"); ax.set_title("Energy and Penetration", fontweight="bold"); ax.grid(True, alpha=0.3)
        st.pyplot(fig)

    # ===== 4. COBALT =====
    elif nuclear_mirror == "Cobalt-60":
        st.markdown("### 4. Cobalt-60 — Radioactive Decay + Gamma Emission")
        show_room_photo("cobalt 60.jpg", "Cobalt-60 treatment room")
        st.caption("Radioactive decay is exponential: unstable nuclei transform over time. Cobalt-60 emits two gamma rays, about 1.17 and 1.33 MeV.")
        st.latex(r"^{60}Co \rightarrow ^{60}Ni + \beta^- + \gamma_1 + \gamma_2")
        st.latex(r"N = N_0 e^{-\lambda t}")
        st.latex(r"T_{1/2} = \frac{\ln 2}{\lambda}")
        st.caption("N₀ is the starting amount, N is the amount remaining, λ is the decay constant, and t is elapsed time. The half-life T½ is 5.27 years.")
        years = st.slider("Years elapsed", 0, 15, 0, 1)
        left = 100 * (0.5 ** (years / 5.27))
        st.metric("Cobalt Left", f"{left:.1f} %", f"After {years} years")
        t_arr = np.linspace(0, 15, 100); n_arr = 100 * (0.5 ** (t_arr / 5.27))
        fig, ax = white_fig()
        ax.plot(t_arr, n_arr, color="#DC2626", linewidth=3); ax.fill_between(t_arr, n_arr, alpha=0.15, color="#DC2626")
        ax.set_xlabel("Years"); ax.set_ylabel("Cobalt remaining (%)"); ax.set_title("Cobalt-60 Decay", fontweight="bold"); ax.grid(True, alpha=0.3)
        st.pyplot(fig)

    # ===== 5. CSI =====
    else:
        st.markdown("### 5. CSI Junction — Dose Adding + Feathering")
        show_room_photo("linac.jpg", "LINAC room used for CSI")
        st.caption("Superposition adds the doses from adjoining fields. A junction gap can create a lower-dose region; overlap can create a higher-dose region. Feathering shifts the junction between fractions.")
        st.latex(r"D_{total} = D_1 + D_2")
        st.caption("D₁ and D₂ are dose contributions from the adjoining fields; Dtotal is their sum.")
        gap = st.slider("Junction offset (cm)", -1.0, 1.0, 0.0, 0.1)
        x = np.linspace(-3, 3, 300); b1 = np.exp(-((x+gap/2+1)**2)/0.5); b2 = np.exp(-((x-gap/2-1)**2)/0.5); total = b1 + b2
        fig, ax = white_fig()
        ax.plot(x, b1, color="#DC2626", linestyle="--", label="Brain Field", linewidth=2)
        ax.plot(x, b2, color="#111827", linestyle="--", label="Spine Field", linewidth=2)
        ax.plot(x, total, color="#D4AF37", linewidth=3, label="Total Dose")
        ax.fill_between(x, total, alpha=0.15, color="#D4AF37")
        ax.set_xlabel("Position"); ax.set_ylabel("Relative dose"); ax.set_title(f"Junction Offset: {gap} cm", fontweight="bold"); ax.legend(); ax.grid(True, alpha=0.3)
        st.pyplot(fig)

    st.markdown("---")
    st.markdown("**Principles at a glance**")
    st.table({
        "Topic": ["CT", "TPS", "LINAC", "Cobalt-60", "CSI"],
        "Principle": ["Beer-Lambert attenuation", "Absorbed dose and superposition", "Electron acceleration and Bremsstrahlung", "Exponential radioactive decay", "Dose superposition and feathering"],
        "In short": ["Intensity decreases through tissue.", "Dose is energy per mass; beam contributions add.", "Accelerated electrons can produce X-rays at a target.", "Activity halves every 5.27 years.", "Adjacent fields add; junctions shift between fractions."]
    })
    st.markdown("""
    <div style="background:white; border:1px solid #CCCCCC; border-top:4px solid #D4AF37; padding:20px; border-radius:12px; text-align:center;">
      <div style="font-size:18px; font-weight:800; color:black;">Virtual RT Mirror — Radiotherapy Physics Basics</div>
      <div style="font-size:12px; color:#92400E; font-weight:700; margin-top:8px;">DEVELOPED BY: NAHEED | BS PHYSICS</div>
    </div>
    """, unsafe_allow_html=True) 
    
