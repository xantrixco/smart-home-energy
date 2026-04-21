import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# ============================
# ตั้งค่าหน้าเว็บ
# ============================
st.set_page_config(
    page_title="Smart Home Energy",
    page_icon="⚡",
    layout="wide"
)

# ============================
# ค่าตั้งต้น (แก้ได้ตรงนี้)
# ============================
FILE = "Ex_Data_Filled.xlsx"   # ชื่อไฟล์ Excel (วางไว้โฟลเดอร์เดียวกัน)
SHEET = "ข้อมูลรายวินาที"      # ชื่อ sheet
ZONE = "ห้องรวมชาย-หญิง"
DATE = "20/04/2026"
DEFAULT_RATE = 4.18             # บาท/หน่วย (PEA)

# ============================
# โหลดข้อมูล (cache = โหลดครั้งเดียว)
# ============================
@st.cache_data
def load_data(file, sheet):
    df = pd.read_excel(file, sheet_name=sheet)
    df.columns = ["datetime", "air_kw", "air_w", "light_w", "outlet_w", "total_w"]
    df["datetime"] = pd.to_datetime(df["datetime"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["datetime", "total_w"])
    df["hour"] = df["datetime"].dt.hour
    df["minute"] = df["datetime"].dt.minute
    return df

try:
    df = load_data(FILE, SHEET)
except FileNotFoundError:
    st.error(f"ไม่พบไฟล์ '{FILE}' — กรุณาวางไฟล์ไว้ในโฟลเดอร์เดียวกับ dashboard.py")
    st.stop()

# ============================
# Sidebar — ตั้งค่า
# ============================
with st.sidebar:
    st.header("⚙️ ตั้งค่า")
    rate = st.number_input("อัตราค่าไฟ (บาท/หน่วย)", value=DEFAULT_RATE, step=0.01, format="%.2f")
    threshold_pct = st.slider("เกณฑ์แจ้งเตือน (% เกินค่าเฉลี่ย)", 5, 100, 20, step=5)
    hour_range = st.slider("ช่วงชั่วโมงที่แสดง", 0, 23, (0, 23))

    st.divider()
    st.caption(f"โซน: {ZONE}")
    st.caption(f"วันที่: {DATE}")
    st.caption(f"ข้อมูล: {len(df):,} แถว")

# ============================
# คำนวณพลังงาน (kWh)
# ============================
kwh_air    = df["air_w"].sum()    / 1000 / 3600
kwh_light  = df["light_w"].sum()  / 1000 / 3600
kwh_outlet = df["outlet_w"].sum() / 1000 / 3600
kwh_total  = df["total_w"].sum()  / 1000 / 3600

# ============================
# Header
# ============================
st.title("⚡ Smart Home Energy Dashboard")
st.caption(f"{ZONE}  |  {DATE}  |  PEA {rate:.2f} บาท/หน่วย")
st.divider()

# ============================
# Metric Cards — แถวบนสุด
# ============================
c1, c2, c3, c4 = st.columns(4)
c1.metric("รวมทั้งวัน",      f"{kwh_total:.2f} kWh",  f"฿{kwh_total*rate:.2f}")
c2.metric("❄️ แอร์",         f"{kwh_air:.2f} kWh",    f"฿{kwh_air*rate:.2f}")
c3.metric("💡 ไฟส่องสว่าง",  f"{kwh_light:.2f} kWh",  f"฿{kwh_light*rate:.2f}")
c4.metric("🔌 เต้าเสียบ",    f"{kwh_outlet:.2f} kWh", f"฿{kwh_outlet*rate:.2f}")

st.divider()

# ============================
# สรุปรายชั่วโมง
# ============================
hourly = df.groupby("hour").agg(
    air_kwh    = ("air_w",    lambda x: x.sum() / 1000 / 3600),
    light_kwh  = ("light_w",  lambda x: x.sum() / 1000 / 3600),
    outlet_kwh = ("outlet_w", lambda x: x.sum() / 1000 / 3600),
    total_kwh  = ("total_w",  lambda x: x.sum() / 1000 / 3600),
).reset_index()

# กรองตามช่วงเวลาที่เลือก
hourly_filtered = hourly[
    (hourly["hour"] >= hour_range[0]) &
    (hourly["hour"] <= hour_range[1])
]

avg_kwh = hourly["total_kwh"].mean()
threshold_val = avg_kwh * (1 + threshold_pct / 100)

# ============================
# กราฟแท่ง + กราฟวงกลม
# ============================
col_left, col_right = st.columns([3, 2])

with col_left:
    st.subheader("การใช้พลังงานรายชั่วโมง")

    # กราฟแท่ง stacked
    fig_bar = px.bar(
        hourly_filtered,
        x="hour",
        y=["air_kwh", "light_kwh", "outlet_kwh"],
        labels={
            "value": "kWh",
            "hour": "ชั่วโมง",
            "variable": "ประเภท"
        },
        color_discrete_map={
            "air_kwh":    "#378ADD",
            "light_kwh":  "#EF9F27",
            "outlet_kwh": "#1D9E75",
        },
        barmode="stack",
    )
    # เส้นเกณฑ์แจ้งเตือน
    fig_bar.add_hline(
        y=threshold_val,
        line_dash="dash",
        line_color="#E24B4A",
        annotation_text=f"เกณฑ์ {threshold_val:.2f} kWh",
        annotation_position="top right",
    )
    # ตั้งชื่อ legend ให้อ่านง่าย
    fig_bar.for_each_trace(lambda t: t.update(name={
        "air_kwh": "แอร์",
        "light_kwh": "ไฟ",
        "outlet_kwh": "เต้าเสียบ"
    }.get(t.name, t.name)))
    fig_bar.update_layout(
        xaxis_title="ชั่วโมง",
        yaxis_title="kWh",
        legend_title="ประเภท",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with col_right:
    st.subheader("สัดส่วนโหลด")
    fig_pie = px.pie(
        values=[kwh_air, kwh_light, kwh_outlet],
        names=["แอร์", "ไฟส่องสว่าง", "เต้าเสียบ"],
        color_discrete_sequence=["#378ADD", "#EF9F27", "#1D9E75"],
        hole=0.45,
    )
    fig_pie.update_traces(textposition="outside", textinfo="percent+label")
    fig_pie.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_pie, use_container_width=True)

# ============================
# กราฟเส้น — ค่า Total W รายวินาที (sample)
# ============================
st.subheader("พลังงานรวมตลอดวัน (W)")

# sample ทุก 60 วินาที เพื่อให้กราฟไม่หนักเกิน
df_sample = df.iloc[::60].copy()
fig_line = px.line(
    df_sample,
    x="datetime",
    y="total_w",
    labels={"datetime": "เวลา", "total_w": "พลังงานรวม (W)"},
    color_discrete_sequence=["#378ADD"],
)
fig_line.update_layout(
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    xaxis_title="เวลา",
    yaxis_title="W",
)
st.plotly_chart(fig_line, use_container_width=True)

st.divider()

# ============================
# แจ้งเตือน
# ============================
st.subheader("🔔 การแจ้งเตือน")

anomaly = hourly[hourly["total_kwh"] > threshold_val]
if len(anomaly) > 0:
    for _, row in anomaly.iterrows():
        exceed = (row["total_kwh"] / avg_kwh - 1) * 100
        st.warning(
            f"⚠️  ชั่วโมง **{int(row['hour']):02d}:00** — "
            f"ใช้พลังงาน **{row['total_kwh']:.2f} kWh** "
            f"(เกินค่าเฉลี่ย {exceed:.1f}%)  "
            f"ค่าไฟชั่วโมงนี้ประมาณ ฿{row['total_kwh']*rate:.2f}"
        )
else:
    st.success("✅ ไม่มีชั่วโมงที่ใช้พลังงานเกินเกณฑ์")

st.divider()

# ============================
# ตารางสรุปรายชั่วโมง
# ============================
with st.expander("📋 ดูตารางข้อมูลรายชั่วโมง"):
    display = hourly.copy()
    display["cost_baht"] = (display["total_kwh"] * rate).round(2)
    display.columns = [
        "ชั่วโมง", "แอร์ (kWh)", "ไฟ (kWh)", "เต้าเสียบ (kWh)",
        "รวม (kWh)", "ค่าไฟ (฿)"
    ]
    st.dataframe(
        display.style.format({
            "แอร์ (kWh)": "{:.3f}",
            "ไฟ (kWh)": "{:.3f}",
            "เต้าเสียบ (kWh)": "{:.3f}",
            "รวม (kWh)": "{:.3f}",
            "ค่าไฟ (฿)": "{:.2f}",
        }).highlight_max(subset=["รวม (kWh)"], color="#fde8e8"),
        use_container_width=True,
        hide_index=True,
    )

# ============================
# ข้อมูลดิบ (ตัวอย่าง)
# ============================
with st.expander("🔍 ดูข้อมูลดิบ (100 แถวแรก)"):
    st.dataframe(df.head(100), use_container_width=True, hide_index=True)
