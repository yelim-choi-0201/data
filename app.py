import io
import pandas as pd
import streamlit as st
import plotly.express as px
import streamlit.components.v1 as components

st.set_page_config(
    page_title="죽전관리역 승하차인원 데이터 대시보드",
    page_icon="🚇",
    layout="wide"
)

# -----------------------------
# 디자인
# -----------------------------
st.markdown("""
<style>
.stApp {background:#F4F8FC;}
.block-container {padding-top:1.8rem; max-width:1500px;}
.dashboard-title {
    background:linear-gradient(100deg,#A9D8F5,#DCC8F2,#F5C9D8);
    padding:22px 26px; border-radius:20px; color:#34495E;
    font-size:clamp(22px,3vw,34px); font-weight:800; margin-bottom:22px;
}
section[data-testid="stSidebar"] {background:#EDF6FC;}
div[data-testid="stMultiSelect"] span[data-baseweb="tag"] {
    background:#D8ECFA; color:#315A78; border:1px solid #B8DDF4; border-radius:8px;
}
button[data-baseweb="tab"] {
    background:#EAF3FA; border-radius:10px 10px 0 0; margin-right:5px;
}
button[data-baseweb="tab"][aria-selected="true"] {
    background:#D7EAF8; color:#315A78; font-weight:700;
}
.stDownloadButton button {
    background:#D9ECF8; color:#315A78; border:1px solid #B8DDF4; border-radius:10px;
}
div[data-testid="stMetric"] {
    background:white; border:1px solid #E5EDF5;
    padding:clamp(10px,1.5vw,22px); border-radius:18px;
    min-width:0; overflow:visible; box-shadow:0 3px 12px rgba(100,130,160,.07);
}
div[data-testid="stMetricValue"] {width:100%; min-width:0;}
div[data-testid="stMetricValue"] > div {
    font-size:clamp(16px,2.2vw,34px) !important;
    white-space:normal !important; overflow:visible !important;
    text-overflow:clip !important; word-break:keep-all;
    overflow-wrap:anywhere; line-height:1.25;
}
div[data-testid="stMetricLabel"] {
    font-size:clamp(12px,1.1vw,16px) !important; white-space:normal !important;
}
div[data-testid="stDataFrame"] {border:1px solid #E5EDF5; border-radius:12px;}
div[data-testid="stCheckbox"] label {padding:5px 9px; border-radius:10px;}
@media print { section[data-testid="stSidebar"], header, footer, .stDownloadButton, button {display:none !important;} .block-container {max-width:100% !important;} }
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="dashboard-title">🚇 죽전관리역 승하차인원 데이터 대시보드</div>',
    unsafe_allow_html=True
)
st.caption("역별·날짜별 전철 승차 및 하차 인원을 확인할 수 있는 데이터 분석 대시보드입니다.")

# -----------------------------
# CSV 불러오기 및 정확한 열 지정
# -----------------------------
DATA_PATH = "raw.csv"

@st.cache_data
def load_data(file_path):
    # raw2.csv는 UTF-16이며, 상단 리포트 정보 뒤에 헤더가 있습니다.
    raw = pd.read_csv(file_path, encoding="utf-16", skiprows=5)
    raw.columns = [str(c).strip() for c in raw.columns]

    # 실제 파일 구조:
    # 운행일자, 전철선, 운행년월, Unnamed: 3,
    # 전철역(역코드), Unnamed: 5(역명), 운행요일구분,
    # Unnamed: 7, 전철하차인원수, 전철승차인원수
    if "Unnamed: 5" not in raw.columns:
        raise ValueError(
            "역명 열인 'Unnamed: 5'를 찾지 못했습니다. "
            f"읽은 열 이름: {list(raw.columns)}"
        )

    raw = raw.rename(columns={"Unnamed: 5": "역명"})

    required = [
        "운행일자", "역명", "운행요일구분",
        "전철승차인원수", "전철하차인원수"
    ]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(
            "필수 열이 없습니다: "
            + ", ".join(missing)
            + f"\n현재 열: {list(raw.columns)}"
        )

    # 필요한 열만 선택하고 중복 제거
    clean = raw[required].drop_duplicates().copy()

    # 날짜: 20180101 -> 날짜 형식
    clean["운행일자"] = pd.to_datetime(
        clean["운행일자"].astype(str).str.strip(),
        format="%Y%m%d",
        errors="coerce"
    )

    # 숫자 데이터의 쉼표 제거 후 숫자형 변환
    for col in ["전철승차인원수", "전철하차인원수"]:
        clean[col] = pd.to_numeric(
            clean[col].astype(str).str.replace(",", "", regex=False).str.strip(),
            errors="coerce"
        )

    # 역명은 Unnamed: 5 열에서 가져옴
    clean["역명"] = clean["역명"].astype(str).str.strip()
    clean["운행요일구분"] = clean["운행요일구분"].astype(str).str.strip()

    # 날짜·역명·요일·승하차 값이 유효한 행만 유지
    clean = clean.dropna(subset=[
        "운행일자", "전철승차인원수", "전철하차인원수"
    ])
    clean = clean[
        clean["역명"].notna()
        & (clean["역명"] != "")
        & (clean["역명"].str.lower() != "nan")
    ].copy()

    clean["운행일자"] = clean["운행일자"].dt.normalize()

    # 잘못된 역명 매핑이 다시 생기지 않도록 날짜 문자열/월 문자열 제외
    clean = clean[
        ~clean["역명"].str.match(r"^\d{4}([./-]\d{1,2})?$", na=False)
    ].copy()

    if clean.empty:
        raise ValueError("전처리 후 분석할 데이터가 없습니다.")

    return clean


try:
    df = load_data(DATA_PATH)
except FileNotFoundError:
    st.error("raw2.csv 파일을 찾을 수 없습니다. app.py와 같은 폴더에 넣어 주세요.")
    st.stop()
except Exception as e:
    st.error(f"데이터를 불러오는 중 문제가 발생했습니다: {e}")
    st.stop()

# -----------------------------
# 사이드바 필터
# -----------------------------
st.sidebar.markdown("## 🔎 데이터 조회 조건")
st.sidebar.caption("조회할 역과 기간을 선택하세요.")

station_list = sorted(df["역명"].unique().tolist())
default_stations = ["죽전"] if "죽전" in station_list else station_list[:1]

# 역명 체크박스를 버튼처럼 보이도록 배치
st.sidebar.markdown("""
<style>
section[data-testid="stSidebar"] div[data-testid="stCheckbox"] {
    margin: 0 0 2px 0 !important;
    padding: 0 !important;
}
section[data-testid="stSidebar"] div[data-testid="stCheckbox"] > label {
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    min-height: 30px !important;
    padding: 3px 7px !important;
    margin: 0 !important;
    border: 1px solid #E8DCEB !important;
    border-radius: 10px !important;
    background: linear-gradient(135deg, #FFF9FC 0%, #F5F0FF 100%) !important;
    box-shadow: 0 1px 4px rgba(176, 150, 190, .10);
    transition: background .15s ease, border-color .15s ease, box-shadow .15s ease;
}
section[data-testid="stSidebar"] div[data-testid="stCheckbox"] > label:hover {
    background: linear-gradient(135deg, #FCEAF2 0%, #EDE7FF 100%) !important;
    border-color: #D8BFD9 !important;
}
section[data-testid="stSidebar"] div[data-testid="stCheckbox"]:has(input:checked) > label {
    background: linear-gradient(135deg, #DDF3EA 0%, #E8E0FA 100%) !important;
    border: 1px solid #B8D9CE !important;
    color: #465B62 !important;
    font-weight: 700 !important;
    box-shadow: 0 2px 7px rgba(150, 184, 173, .18);
}
section[data-testid="stSidebar"] div[data-testid="stCheckbox"] input {
    accent-color: #A8CFC1;
}
section[data-testid="stSidebar"] div[data-testid="stCheckbox"] label p {
    font-size: 13px !important;
    margin: 0 !important;
}
</style>
""", unsafe_allow_html=True)

station_cols = st.sidebar.columns(2, gap="small")
selected_stations = []
for i, name in enumerate(station_list):
    with station_cols[i % 2]:
        checked = st.checkbox(
            name, value=(name in default_stations),
            key=f"station_{i}_{name}"
        )
        if checked:
            selected_stations.append(name)

min_date = df["운행일자"].min().date()
max_date = df["운행일자"].max().date()

# 기본 조회기간은 2026년(데이터 범위 내)
year_2026_start = max(min_date, pd.Timestamp("2026-01-01").date())
year_2026_end = min(max_date, pd.Timestamp("2026-12-31").date())
if year_2026_start <= year_2026_end:
    default_date_range = (year_2026_start, year_2026_end)
else:
    default_date_range = (min_date, max_date)

# Streamlit 기본 date_input은 달력을 항상 펼칠 수 없으므로,
# 사이드바에 상시 표시되는 월간 달력을 직접 구성
if "calendar_start" not in st.session_state:
    st.session_state.calendar_start = default_date_range[0]
if "calendar_end" not in st.session_state:
    st.session_state.calendar_end = default_date_range[1]
if "calendar_month" not in st.session_state:
    st.session_state.calendar_month = pd.Timestamp(default_date_range[0]).replace(day=1).date()
if "calendar_selecting_end" not in st.session_state:
    st.session_state.calendar_selecting_end = False

st.sidebar.markdown("### 📅 운행일자 선택")
st.sidebar.caption(
    f"선택 기간: {st.session_state.calendar_start:%Y-%m-%d} ~ "
    f"{st.session_state.calendar_end:%Y-%m-%d}"
)

nav_left, nav_title, nav_right = st.sidebar.columns([1, 3, 1])
with nav_left:
    if st.button("◀", key="calendar_prev", use_container_width=True):
        m = pd.Timestamp(st.session_state.calendar_month) - pd.DateOffset(months=1)
        st.session_state.calendar_month = m.date().replace(day=1)
        st.rerun()
with nav_title:
    st.markdown(
        f"<div style='text-align:center;padding-top:7px;font-weight:700;'>"
        f"{st.session_state.calendar_month:%Y년 %m월}</div>",
        unsafe_allow_html=True
    )
with nav_right:
    if st.button("▶", key="calendar_next", use_container_width=True):
        m = pd.Timestamp(st.session_state.calendar_month) + pd.DateOffset(months=1)
        st.session_state.calendar_month = m.date().replace(day=1)
        st.rerun()

calendar_month = pd.Timestamp(st.session_state.calendar_month)
month_start = calendar_month.replace(day=1)
month_end = (month_start + pd.offsets.MonthEnd(0)).date()
calendar_start_weekday = month_start.weekday()
days_in_month = month_end.day

weekday_headers = st.sidebar.columns(7, gap="small")
for col, day_name in zip(weekday_headers, ["월", "화", "수", "목", "금", "토", "일"]):
    col.markdown(
        f"<div style='text-align:center;font-size:11px;font-weight:700;color:#668096;'>{day_name}</div>",
        unsafe_allow_html=True
    )

calendar_cells = [None] * calendar_start_weekday + [
    month_start.date() + pd.Timedelta(days=i) for i in range(days_in_month)
]
while len(calendar_cells) % 7:
    calendar_cells.append(None)

for week_idx in range(len(calendar_cells) // 7):
    week_cols = st.sidebar.columns(7, gap="small")
    for day_idx in range(7):
        day = calendar_cells[week_idx * 7 + day_idx]
        with week_cols[day_idx]:
            if day is None or day < min_date or day > max_date:
                st.markdown("<div style='height:29px'></div>", unsafe_allow_html=True)
            else:
                in_range = st.session_state.calendar_start <= day <= st.session_state.calendar_end
                label = f"●{day.day}" if in_range else str(day.day)
                if st.button(
                    label, key=f"calendar_day_{day.isoformat()}",
                    use_container_width=True,
                    type="primary" if in_range else "secondary"
                ):
                    if not st.session_state.calendar_selecting_end:
                        st.session_state.calendar_start = day
                        st.session_state.calendar_end = day
                        st.session_state.calendar_selecting_end = True
                    else:
                        first = st.session_state.calendar_start
                        st.session_state.calendar_start = min(first, day)
                        st.session_state.calendar_end = max(first, day)
                        st.session_state.calendar_selecting_end = False
                    st.rerun()

if st.session_state.calendar_selecting_end:
    st.sidebar.caption("종료 날짜를 달력에서 선택하세요.")
else:
    if st.sidebar.button("날짜 선택 초기화", key="calendar_reset"):
        st.session_state.calendar_start = default_date_range[0]
        st.session_state.calendar_end = default_date_range[1]
        st.session_state.calendar_selecting_end = False
        st.rerun()

start_date = st.session_state.calendar_start
end_date = st.session_state.calendar_end

if not selected_stations:
    st.warning("사이드바에서 역명을 한 개 이상 선택해 주세요.")
    st.stop()

filtered = df[
    df["역명"].isin(selected_stations)
    & (df["운행일자"].dt.date >= start_date)
    & (df["운행일자"].dt.date <= end_date)
].copy()

if filtered.empty:
    st.warning("선택한 조건에 해당하는 데이터가 없습니다.")
    st.stop()

# -----------------------------
# 주요 통계
# -----------------------------
st.markdown("### 📌 주요 승하차 통계")
c1, c2, c3, c4, c5 = st.columns(5, gap="small")
operation_days = filtered["운행일자"].nunique()
total_boarding = filtered["전철승차인원수"].sum()
total_alighting = filtered["전철하차인원수"].sum()
avg_daily_transport = (total_boarding + total_alighting) / operation_days if operation_days else 0
c1.metric("🩵 총 승차 인원", f"{total_boarding:,.0f}명")
c2.metric("🌸 총 하차 인원", f"{total_alighting:,.0f}명")
c3.metric("🚉 일평균 수송인원", f"{avg_daily_transport:,.0f}명")
c4.metric("🏢 분석 역 개수", f"{filtered['역명'].nunique():,}개")
c5.metric("📅 운행일수", f"{operation_days:,}일")
st.divider()

# -----------------------------
# 집계
# -----------------------------
daily = (
    filtered.groupby("운행일자", as_index=False)[
        ["전철승차인원수", "전철하차인원수"]
    ].sum().sort_values("운행일자")
)

# 역명·날짜별 승하차 집계(역별 색상 범례 그래프에 사용)
station_daily = (
    filtered.groupby(["역명", "운행일자"], as_index=False)[
        ["전철승차인원수", "전철하차인원수"]
    ].sum().sort_values(["역명", "운행일자"])
)

station = (
    filtered.groupby("역명", as_index=False)[
        ["전철승차인원수", "전철하차인원수"]
    ].sum().sort_values("전철승차인원수", ascending=False)
)

grouped = (
    filtered.groupby(["역명", "운행일자"], as_index=False)[
        ["전철승차인원수", "전철하차인원수"]
    ].sum().sort_values(["역명", "운행일자"])
)

BLUE = "#9BCFF0"
PINK = "#F2B6CC"
COLOR_MAP = {"승차인원수": BLUE, "하차인원수": PINK}

def make_long(data, index_col):
    result = data.melt(
        id_vars=[index_col],
        value_vars=["전철승차인원수", "전철하차인원수"],
        var_name="구분",
        value_name="인원수"
    )
    result["구분"] = result["구분"].map({
        "전철승차인원수": "승차인원수",
        "전철하차인원수": "하차인원수"
    })
    return result

def make_excel(data, sheet_name):
    output = io.BytesIO()
    export = data.copy()
    if "운행일자" in export.columns:
        export["운행일자"] = pd.to_datetime(
            export["운행일자"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        export.to_excel(writer, index=False, sheet_name=sheet_name)
    output.seek(0)
    return output.getvalue()

# -----------------------------
# 탭 1~4
# -----------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 날짜별 총 승하차 인원 추이",
    "🏢 역별 승하차 인원 비교",
    "📅 일별 승하차 인원 분석",
    "🗓️ 평일·주말 수송량 비교",
    "📋 역명 및 운행일자별 승하차 데이터"
])

# 역마다 색상을 고정하는 파스텔 팔레트
station_palette = (
    px.colors.qualitative.Pastel
    + px.colors.qualitative.Pastel1
    + px.colors.qualitative.Set3
)
station_color_map = {
    name: station_palette[i % len(station_palette)]
    for i, name in enumerate(sorted(station_daily["역명"].unique()))
}

# 역·날짜별 총 승하차 인원(승차 + 하차)
daily_station_total = station_daily.copy()
daily_station_total["총승하차인원수"] = (
    daily_station_total["전철승차인원수"]
    + daily_station_total["전철하차인원수"]
)

with tab1:
    st.subheader("날짜별 총 승하차 인원 추이")
    st.caption("총 승하차 인원은 승차 인원과 하차 인원을 합산한 값입니다.")
    fig = px.line(
        daily_station_total, x="운행일자", y="총승하차인원수",
        color="역명", color_discrete_map=station_color_map,
        markers=True,
        labels={
            "운행일자": "운행일자",
            "총승하차인원수": "총 승하차 인원(명)",
            "역명": "역명"
        }
    )
    # 하루만 선택한 경우에도 단일 데이터 점이 보이도록 마커를 표시
    fig.update_traces(
        marker=dict(size=10, line=dict(width=1, color="white")),
        line=dict(width=3)
    )
    fig.update_layout(
        hovermode="x unified", plot_bgcolor="white",
        paper_bgcolor="rgba(0,0,0,0)", legend_title_text=""
    )
    fig.update_xaxes(tickformat="%Y-%m-%d", ticklabelmode="period")
    st.plotly_chart(fig, use_container_width=True)
    st.download_button(
        "📥 날짜별 승하차 통계 Excel 다운로드",
        data=make_excel(daily, "날짜별 통계"),
        file_name="날짜별_승하차_통계.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_daily"
    )

with tab2:
    st.subheader("역별 승하차 인원 비교")
    # 역별 승차·하차 막대를 한 축에서 나란히 표시해 역 사이의 과도한 공백을 줄임
    station_compare_long = station.melt(
        id_vars=["역명"],
        value_vars=["전철승차인원수", "전철하차인원수"],
        var_name="구분", value_name="인원수"
    )
    station_compare_long["구분"] = station_compare_long["구분"].map({
        "전철승차인원수": "승차인원",
        "전철하차인원수": "하차인원"
    })
    fig = px.bar(
        station_compare_long, x="역명", y="인원수", color="구분",
        barmode="group",
        color_discrete_map={"승차인원": "#A9D8F5", "하차인원": "#F5C9D8"},
        category_orders={"역명": station["역명"].tolist(), "구분": ["승차인원", "하차인원"]},
        labels={"역명": "역명", "인원수": "인원수(명)", "구분": ""}
    )
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)",
        legend_title_text="", bargap=0.16, bargroupgap=0.04,
        xaxis_tickangle=0
    )
    fig.update_xaxes(tickangle=0, automargin=True)
    chart_col, pie_col = st.columns([2, 1])
    with chart_col:
        st.plotly_chart(fig, use_container_width=True)
    with pie_col:
        pie_data = pd.DataFrame({
            "승하차 구분": ["승차 인원", "하차 인원"],
            "인원수": [station["전철승차인원수"].sum(), station["전철하차인원수"].sum()]
        })
        pie_fig = px.pie(
            pie_data, names="승하차 구분", values="인원수",
            color="승하차 구분", color_discrete_map={"승차 인원":"#A9D8F5", "하차 인원":"#F5C9D8"},
            hole=0.35
        )
        pie_fig.update_traces(textinfo="label+percent", textposition="inside")
        pie_fig.update_layout(plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)", legend_title_text="")
        st.plotly_chart(pie_fig, use_container_width=True)
    st.download_button(
        "📥 역별 승하차 통계 Excel 다운로드",
        data=make_excel(station, "역별 통계"),
        file_name="역별_승하차_통계.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_station"
    )

with tab3:
    st.subheader("일별 승하차 인원 분석")
    st.caption("선택한 역 전체의 날짜별 승차 및 하차 인원을 합산합니다.")
    # 일별 분석은 승차·하차 구분을 유지하고 역별 막대 색상은 파스텔 톤 적용
    daily_station_long = station_daily.melt(
        id_vars=["역명", "운행일자"],
        value_vars=["전철승차인원수", "전철하차인원수"],
        var_name="구분",
        value_name="인원수"
    )
    daily_station_long["구분"] = daily_station_long["구분"].map({
        "전철승차인원수": "승차인원",
        "전철하차인원수": "하차인원"
    })
    fig = px.bar(
        daily_station_long, x="운행일자", y="인원수", color="역명",
        barmode="group", facet_col="구분",
        color_discrete_map=station_color_map,
        labels={"운행일자":"운행일자", "인원수":"인원수(명)", "역명":"역명", "구분":""}
    )
    fig.update_layout(
        plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)",
        legend_title_text=""
    )
    # 첫 번째 패싯(승차인원)은 날짜 라벨을 수평(0도)으로 표시
    fig.update_xaxes(tickformat="%Y-%m-%d", tickangle=0, row=1, col=1)
    # 두 번째 패싯(하차인원)은 기존 기울기를 유지
    fig.update_xaxes(tickformat="%Y-%m-%d", tickangle=-35, row=1, col=2)
    st.plotly_chart(fig, use_container_width=True)
    st.download_button(
        "📥 일별 승하차 분석 Excel 다운로드",
        data=make_excel(daily, "일별 분석"),
        file_name="일별_승하차_분석.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_daily_analysis"
    )

with tab5:
    st.subheader("역명 및 운행일자별 승하차 데이터")
    display = grouped.copy()
    display["운행일자"] = display["운행일자"].dt.strftime("%Y-%m-%d")
    st.dataframe(display, use_container_width=True, hide_index=True)
    st.download_button(
        "📥 역명 및 운행일자별 데이터 Excel 다운로드",
        data=make_excel(grouped, "역명_운행일자별"),
        file_name="역명_운행일자별_승하차_데이터.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_grouped"
    )

with tab4:
    st.subheader("평일·주말 수송량 비교")
    st.caption("수송량은 승차 인원과 하차 인원의 합계이며, 평일(월~금)과 주말(토~일)의 날짜별 평균을 비교합니다.")

    weekday_map = {"월": "평일", "화": "평일", "수": "평일", "목": "평일", "금": "평일", "토": "주말", "일": "주말"}
    compare_source = filtered.copy()
    compare_source["요일구분"] = compare_source["운행요일구분"].map(weekday_map)
    compare_source = compare_source.dropna(subset=["요일구분"])
    compare_source["수송인원수"] = compare_source["전철승차인원수"] + compare_source["전철하차인원수"]

    # 역·날짜별 수송량을 먼저 계산한 뒤 평일/주말별 날짜 평균 산출
    compare_daily = (
        compare_source.groupby(["역명", "운행일자", "요일구분"], as_index=False)["수송인원수"]
        .sum()
    )
    compare_avg = (
        compare_daily.groupby(["역명", "요일구분"], as_index=False)["수송인원수"]
        .mean().rename(columns={"수송인원수": "일평균 수송인원수"})
    )
    compare_avg["요일구분"] = pd.Categorical(compare_avg["요일구분"], ["평일", "주말"], ordered=True)
    compare_avg = compare_avg.sort_values(["역명", "요일구분"])

    fig = px.bar(
        compare_avg, x="요일구분", y="일평균 수송인원수", color="역명",
        barmode="group",
        color_discrete_map=station_color_map,
        labels={"요일구분": "구분", "일평균 수송인원수": "일평균 수송인원(명)", "역명": "역명"}
    )
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="rgba(0,0,0,0)", legend_title_text="역명")
    st.plotly_chart(fig, use_container_width=True)
    st.download_button(
        "📥 평일·주말 수송량 비교 Excel 다운로드",
        data=make_excel(compare_avg, "평일_주말_비교"),
        file_name="평일_주말_일평균_수송량_비교.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_weekday_weekend"
    )

# -----------------------------
# 원본 데이터 미리보기
# -----------------------------
with st.expander("원본 데이터 미리보기"):
    st.write(f"필터링된 데이터 행 수: {len(filtered):,}행")
    preview_num = st.slider(
        "표시할 행 수",
        min_value=5,
        max_value=min(100, max(5, len(filtered))),
        value=min(10, max(5, len(filtered))),
        step=5
    )
    st.dataframe(
        filtered.head(preview_num),
        use_container_width=True,
        hide_index=True
    )
    st.download_button(
        "📥 필터링된 원본 데이터 Excel 다운로드",
        data=make_excel(filtered, "필터링 원본"),
        file_name="필터링된_승하차_원본데이터.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_filtered"
    )

st.caption("※ 분석 결과는 선택한 역명과 운행일자 조건을 기준으로 집계됩니다. 일평균 수송인원은 (총 승차+총 하차 인원) ÷ 운행일수로 산출합니다.")
