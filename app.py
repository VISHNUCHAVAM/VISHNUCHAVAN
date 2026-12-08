import json
import pandas as pd, plotly.express as px, streamlit as st
import calc, db

st.set_page_config(page_title="EcoTrack", page_icon="🌿", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1150px}
h1,h2,h3{color:#14532d}
div[data-testid="stMetric"]{background:#f0fdf4;border:1px solid #bbf7d0;border-radius:14px;padding:14px;box-shadow:0 1px 4px rgba(20,83,45,.08)}
.hero{background:linear-gradient(135deg,#14532d,#059669);color:#fff;border-radius:18px;padding:2.2rem}
.hero h1{color:#fff;margin:0}
.note{font-size:.85rem;color:#4b5563}
</style>""", unsafe_allow_html=True)

F = calc.factors()
ss = st.session_state
ss.setdefault("user", None); ss.setdefault("page", "Home"); ss.setdefault("result", None)
MODES = list(F["transport"].index)
DEMO = {"transport": {"monthly": 62.0}, "electricity": {"monthly": 85.0, "per_person": 21.2},
        "water": {"daily": 480, "per_person_daily": 120}, "waste": {"diversion_pct": 35.0, "total": 24.0}}

def go(p): ss.page = p; st.rerun()

def disclaimer():
    st.caption(f"Factors v{F['version']} — status: **{F['status']}**. Values are illustrative demo factors, not official "
               "statistics. Replace them in `datasets/` with verified ones. The EcoTrack score is a custom educational metric.")

# ---------- public pages ----------
def home():
    st.markdown('<div class="hero"><h1>🌿 EcoTrack</h1><h3 style="color:#d1fae5">Track Your Impact. Transform Your Habits. '
                'Protect Our Planet.</h3><p>Estimate your carbon, energy, water and waste footprint, then see what changes make a difference.</p></div>',
                unsafe_allow_html=True)
    st.write("")
    a, b, c, d = st.columns(4)
    if a.button("Get started", type="primary", width="stretch"): go("Register")
    if b.button("Log in", width="stretch"): go("Login")
    if c.button("Register", width="stretch"): go("Register")
    if d.button("Try demo", width="stretch"):
        ss.user = {"id": None, "name": "Demo user", "role": "demo"}; ss.result = DEMO; go("Dashboard")
    st.subheader("How it works")
    x, y, z = st.columns(3)
    x.info("**1. Enter activities**\n\nTransport, electricity, water and waste.")
    y.info("**2. See your footprint**\n\nFormula-based estimates with visible assumptions.")
    z.info("**3. Save and compare**\n\nBuild a history and watch your score change.")
    st.write("Supports SDG 6, 7, 11, 12 and 13.")

def login_page():
    st.header("Log in")
    e = st.text_input("Email"); p = st.text_input("Password", type="password")
    if st.button("Log in", type="primary"):
        u = db.login(e, p)
        if u: ss.user = u; go("Dashboard")
        else: st.error("Email or password is incorrect.")
    if st.button("Back"): go("Home")

def register_page():
    st.header("Create your account")
    n = st.text_input("Full name"); e = st.text_input("Email")
    p = st.text_input("Password (8+ characters)", type="password"); p2 = st.text_input("Confirm password", type="password")
    city = st.text_input("City"); cat = st.selectbox("I am a", ["Student", "Employee", "Household", "Other"])
    if st.button("Register", type="primary"):
        err = db.register(n, e, p, p2, city, cat)
        if err: st.error(err)
        else: st.success("Account created. Log in to continue.")
    if st.button("Back"): go("Home")

# ---------- private pages ----------
def calculator():
    st.header("Footprint calculator")
    members = st.number_input("Household members", 1, 20, 1)
    t_tab, e_tab, w_tab, ws_tab = st.tabs(["🚗 Transport", "⚡ Electricity", "💧 Water", "♻️ Waste"])
    with t_tab:
        df = st.data_editor(pd.DataFrame([{"mode": "bus", "km_per_day": 0.0, "days_per_month": 22, "occupancy": 1}]),
            num_rows="dynamic", column_config={"mode": st.column_config.SelectboxColumn(options=MODES, required=True)}, key="tr")
        st.caption("Occupancy only affects car and motorcycle (per vehicle-km) factors; bus, train and metro use per-passenger-km factors.")
    with e_tab:
        use = st.radio("Source", ["Electricity bill (kWh/month)", "Appliance estimate"], horizontal=True)
        if use.startswith("Electricity"):
            kwh = st.number_input("Monthly kWh", 0.0, value=0.0)
        else:
            ap = st.data_editor(pd.DataFrame([{"appliance": "Fan", "watts": 60, "qty": 1, "hours_per_day": 8.0, "days": 30}]), num_rows="dynamic", key="ap")
            ap["kWh"] = [calc.appliance_kwh(r.watts, r.qty, r.hours_per_day, r.days) for r in ap.itertuples()]
            st.dataframe(ap); kwh = float(ap["kWh"].sum())
            tariff = st.number_input("Tariff (₹/kWh)", 0.0, value=6.0); st.write(f"Estimated cost: ₹{kwh * tariff:,.0f}")
        ren = st.slider("Renewable share (%)", 0, 100, 0)
    with w_tab:
        wl = st.number_input("Household water use (litres/day, total)", 0.0, value=0.0)
    with ws_tab:
        cats = ["Organic", "Food", "Plastic", "Paper", "Glass", "Metal", "Electronic", "Other"]
        wdf = st.data_editor(pd.DataFrame({"category": cats, "total_kg": 0.0, "recycled_kg": 0.0, "composted_kg": 0.0}), key="ws", disabled=["category"])
        st.caption("Plastic items are tracked here, so a separate plastic entry would double count.")
    if st.button("Calculate", type="primary"):
        try:
            ents = [r for r in df.to_dict("records") if r["mode"]]
            tr = calc.transport(ents, F); el = calc.electricity(kwh, members, ren, F); wa = calc.water(wl, members)
            ws = calc.waste({r.category: (r.total_kg, r.recycled_kg, r.composted_kg) for r in wdf.itertuples()})
        except ValueError as ex:
            st.error(str(ex)); return
        ss.result = {"transport": tr, "electricity": el, "water": wa, "waste": ws}
        st.success("Calculated. Open the Dashboard to see results, or save from there.")

def dashboard():
    st.header("Dashboard")
    r = ss.result
    if not r:
        st.info("No data yet. Open **Calculator** and enter your activities."); return
    if ss.user["role"] == "demo": st.warning("Demo mode: these figures are sample data, not yours.")
    tr, el, wa, ws = r["transport"], r["electricity"], r["water"], r["waste"]
    parts = {"transport": tr["monthly"] if tr["monthly"] > 0 else None,
             "electricity": el.get("per_person") if el.get("monthly", 0) > 0 else None,
             "water": wa["per_person_daily"] if wa["daily"] > 0 else None, "waste": ws["diversion_pct"]}
    s, cat, label = calc.score(parts, F)
    c = st.columns(4)
    c[0].metric("Transport (kg CO₂e/month)", f"{tr['monthly']:.1f}")
    c[1].metric("Electricity (kg CO₂e/month)", f"{el.get('monthly', 0):.1f}")
    c[2].metric("Water (L/day)", f"{wa['daily']:.0f}")
    c[3].metric("Waste diversion", "no data" if ws["diversion_pct"] is None else f"{ws['diversion_pct']:.0f}%")
    c = st.columns(2)
    carbon = pd.DataFrame({"Category": ["Transport", "Electricity"], "kg CO₂e/month": [tr["monthly"], el.get("monthly", 0)]})
    if carbon["kg CO₂e/month"].sum() > 0:
        c[0].plotly_chart(px.pie(carbon, names="Category", values="kg CO₂e/month", hole=.55, title="Carbon breakdown",
                                 color_discrete_sequence=["#14532d", "#34d399"]), width="stretch")
    if tr.get("by_mode"):
        bm = pd.DataFrame({"Mode": list(tr["by_mode"]), "kg CO₂e/month": list(tr["by_mode"].values())})
        c[1].plotly_chart(px.bar(bm, x="Mode", y="kg CO₂e/month", title="Transport by mode", color_discrete_sequence=["#059669"]), width="stretch")
    st.subheader("Sustainability score")
    if s is None: st.info("Not enough data to score. Missing categories are never counted as perfect.")
    else:
        st.progress(int(s), text=f"{s:.0f}/100 — {label}")
        st.write({k: round(v) for k, v in cat.items()}); st.caption("Categories without data are excluded and weights are renormalised.")
    if ss.user["role"] != "demo" and st.button("Save assessment"):
        db.save(ss.user["id"], r, F["version"], F["status"]); st.success("Saved to History.")
    disclaimer()

def simulator():
    st.header("What-if simulator")
    r = ss.result
    if not r: st.info("Run the calculator first."); return
    car_cut = st.slider("Replace private vehicle km with metro/bus (%)", 0, 100, 0)
    kwh_cut = st.slider("Reduce electricity use (%)", 0, 50, 0)
    water_cut = st.slider("Reduce water use (%)", 0, 50, 0)
    priv = sum(v for k, v in r["transport"]["by_mode"].items() if "car" in k or "motorcycle" in k)
    t_save = priv * car_cut / 100 * (1 - F["transport"].loc["metro", "value"] / 0.17)   # approx. petrol-car baseline
    e_save = r["electricity"].get("monthly", 0) * kwh_cut / 100
    c = st.columns(3)
    c[0].metric("Carbon saved / month", f"{t_save + e_save:.1f} kg CO₂e"); c[1].metric("Per year", f"{(t_save + e_save) * 12:.0f} kg CO₂e")
    c[2].metric("Water saved / day", f"{r['water']['daily'] * water_cut / 100:.0f} L")
    st.caption("Hypothetical scenario estimates only. Nothing is saved. The transport saving uses a petrol-car baseline approximation.")

def history():
    st.header("History")
    if ss.user["role"] == "demo": st.info("Create an account to save history."); return
    rows = db.history(ss.user["id"])
    if not rows: st.info("No saved assessments yet. Save one from the Dashboard."); return
    df = pd.DataFrame([{"id": x["id"], "date": x["created"], "carbon_kg_month": json.loads(x["payload"])["transport"]["monthly"] + json.loads(x["payload"])["electricity"].get("monthly", 0),
                        "factors": f"v{x['factor_version']} ({x['factor_status']})"} for x in rows])
    st.dataframe(df); st.download_button("Export CSV", df.to_csv(index=False), "ecotrack_history.csv")
    if len(df) > 1: st.plotly_chart(px.line(df, x="date", y="carbon_kg_month", markers=True, title="Carbon trend"), width="stretch")
    did = st.selectbox("Delete record", df["id"])
    if st.checkbox("Confirm deletion") and st.button("Delete"): db.delete(ss.user["id"], int(did)); st.rerun()

PRIVATE = {"Dashboard": dashboard, "Calculator": calculator, "Simulator": simulator, "History": history}
PUBLIC = {"Home": home, "Login": login_page, "Register": register_page}

if ss.user is None:
    PUBLIC.get(ss.page, home)()
else:
    with st.sidebar:
        st.markdown("## 🌿 EcoTrack"); st.write(ss.user["name"])
        ss.page = st.radio("Navigate", list(PRIVATE), index=list(PRIVATE).index(ss.page) if ss.page in PRIVATE else 0)
        if st.button("Log out"): ss.user = None; ss.result = None; ss.page = "Home"; st.rerun()
    PRIVATE[ss.page]()
