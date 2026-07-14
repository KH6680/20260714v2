import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# --- 페이지 설정 ---
st.set_page_config(
    page_title="국내 AI·반도체 주식 분석 대시보드",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CSS 커스텀 스타일링 ---
st.markdown("""
    <style>
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    h1 {
        color: #FF4B4B;
        font-weight: 700;
    }
    .stMetric {
        background-color: #1e2130;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #2d3142;
    }
    </style>
""", unsafe_allow_html=True)

# --- 한국 AI 및 반도체 핵심 기업 프리셋 목록 ---
PRESET_STOCKS = {
    "삼성전자 (005930.KS) - 종합 반도체": "005930.KS",
    "SK하이닉스 (000660.KS) - HBM 대장주": "000660.KS",
    "한미반도체 (042700.KS) - HBM TC본더 핵심": "042700.KS",
    "리노공업 (058470.KQ) - 반도체 테스트 소켓": "058470.KQ",
    "HPSP (403870.KQ) - 고압 수소 어닐링 장비": "403870.KQ",
    "이수페타시스 (007660.KS) - AI 가속기용 MLB 기판": "007660.KS",
    "가온칩스 (399720.KQ) - AI 반도체 디자인하우스": "399720.KQ"
}

# --- 사이드바 컨트롤러 ---
st.sidebar.header("🇰🇷 국내 AI·반도체 선택")

# 1. 프리셋 선택 또는 직접 입력
selected_preset = st.sidebar.selectbox("추천 핵심 종목 선택", list(PRESET_STOCKS.keys()))
custom_ticker = st.sidebar.text_input("직접 입력 (코스피는 .KS / 코스닥은 .KQ 붙여야 함)", value="")

# 최종 사용할 티커 결정
if custom_ticker.strip():
    ticker = custom_ticker.strip().upper()
else:
    ticker = PRESET_STOCKS[selected_preset]

# 2. 기간 선택
today = datetime.today()
default_start = today - timedelta(days=365)

start_date = st.sidebar.date_input("시작일", default_start)
end_date = st.sidebar.date_input("종료일", today)

# 3. 기술적 지표 설정
st.sidebar.markdown("---")
st.sidebar.subheader("차트 및 지표 설정")
show_ma = st.sidebar.checkbox("이동평균선(SMA) 표시", value=True)
ma_period_1 = st.sidebar.slider("단기 SMA 기간", min_value=5, max_value=50, value=20)
ma_period_2 = st.sidebar.slider("장기 SMA 기간", min_value=20, max_value=200, value=60)

show_macd = st.sidebar.checkbox("MACD 보조지표 표시", value=True)

# --- 데이터 로드 함수 (캐싱 적용) ---
@st.cache_data(ttl=1800)  # 30분 동안 캐시 유지
def load_data(ticker_symbol, start, end):
    try:
        data = yf.download(ticker_symbol, start=start, end=end)
        if data.empty:
            return None
        # yfinance MultiIndex 컬럼 제거 프로세스
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.droplevel(1)
        return data
    except Exception as e:
        st.error(f"데이터 로드 중 오류가 발생했습니다: {e}")
        return None

# --- 데이터 불러오기 및 예외 처리 ---
df = load_data(ticker, start_date, end_date)

# 타이틀 영역
st.title("⚡ K-반도체 & AI 주식 인터랙티브 대시보드")
st.markdown(f"선택된 종목: **{ticker}** | 국내 주요 반도체/AI 밸류체인 기업의 주가를 정밀 분석합니다.")
st.markdown("---")

if df is None or len(df) == 0:
    st.warning("⚠️ 데이터를 가져오지 못했습니다. 직접 입력한 경우 티커 형식이 올바른지 확인해주세요. (예: 코스피는 005930.KS / 코스닥은 058470.KQ)")
else:
    # --- 1. 주요 지표 요약 (원화 특화) ---
    latest_close = df['Close'].iloc[-1]
    prev_close = df['Close'].iloc[-2] if len(df) > 1 else latest_close
    price_change = latest_close - prev_close
    pct_change = (price_change / prev_close) * 100
    
    high_52w = df['High'].max()
    low_52w = df['Low'].min()
    vol_mean = df['Volume'].mean()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(
            label="현재가 (종가 기준)", 
            value=f"{int(latest_close):,} 원", 
            delta=f"{int(price_change):+,} 원 ({pct_change:+.2f}%)"
        )
    with col2:
        st.metric(label="조회기간 최고가", value=f"{int(high_52w):,} 원")
    with col3:
        st.metric(label="조회기간 최저가", value=f"{int(low_52w):,} 원")
    with col4:
        st.metric(label="평균 거래량", value=f"{vol_mean:,.0f} 주")

    # --- 2. 기술적 지표 계산 (SMA, MACD) ---
    if show_ma:
        df['SMA1'] = df['Close'].rolling(window=ma_period_1).mean()
        df['SMA2'] = df['Close'].rolling(window=ma_period_2).mean()

    if show_macd:
        exp1 = df['Close'].ewm(span=12, adjust=False).mean()
        exp2 = df['Close'].ewm(span=26, adjust=False).mean()
        df['MACD'] = exp1 - exp2
        df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
        df['Hist'] = df['MACD'] - df['Signal']

    # --- 3. Plotly 멀티 서브플롯 그래프 그리기 ---
    if show_macd:
        fig = make_subplots(
            rows=3, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.03, 
            subplot_titles=('주가 차트 (원화)', '거래량 (Volume)', 'MACD 보조지표'),
            row_width=[0.2, 0.15, 0.65]
        )
    else:
        fig = make_subplots(
            rows=2, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.04, 
            subplot_titles=('주가 차트 (원화)', '거래량 (Volume)'),
            row_width=[0.25, 0.75]
        )

    # 3-1. 메인 캔들스틱 차트 (한국 투자자 친화적인 빨강=상승 / 파랑=하락 테마 반영)
    fig.add_trace(
        go.Candlestick(
            x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], 
            name='주가 (Candlestick)',
            increasing_line_color='#d32f2f', decreasing_line_color='#1976d2',
            increasing_fillcolor='#d32f2f', decreasing_fillcolor='#1976d2'
        ),
        row=1, col=1
    )

    # 이동평균선 추가
    if show_ma:
        fig.add_trace(go.Scatter(x=df.index, y=df['SMA1'], mode='lines', name=f'{ma_period_1}일선', line=dict(color='#ff9800', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df['SMA2'], mode='lines', name=f'{ma_period_2}일선', line=dict(color='#00e5ff', width=1.5)), row=1, col=1)

    # 3-2. 거래량 차트 (상승일은 빨강, 하락일은 파랑)
    colors = ['#d32f2f' if df['Close'].iloc[i] >= df['Open'].iloc[i] else '#1976d2' for i in range(len(df))]
    fig.add_trace(
        go.Bar(x=df.index, y=df['Volume'], name='거래량', marker_color=colors, opacity=0.7),
        row=2, col=1
    )

    # 3-3. MACD 차트
    if show_macd:
        fig.add_trace(go.Scatter(x=df.index, y=df['MACD'], mode='lines', name='MACD', line=dict(color='#e91e63', width=1.5)), row=3, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df['Signal'], mode='lines', name='Signal', line=dict(color='#4caf50', width=1.5)), row=3, col=1)
        
        hist_colors = ['#d32f2f' if val >= 0 else '#1976d2' for val in df['Hist']]
        fig.add_trace(go.Bar(x=df.index, y=df['Hist'], name='Histogram', marker_color=hist_colors, opacity=0.5), row=3, col=1)

    # 스타일 업데이트 및 인터랙티브 레이아웃 적용
    fig.update_layout(
        height=780,
        hovermode='x unified',
        template='plotly_dark',
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=50, b=20)
    )

    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='#2d3142')
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='#2d3142')

    # 웹 화면에 플롯 출력
    st.plotly_chart(fig, use_container_width=True)

    # --- 4. raw 데이터 테이블 및 다운로드 기능 ---
    st.subheader("📊 주가 데이터 상세 정보")
    
    with st.expander("여기를 클릭하여 일별 데이터 테이블 보기"):
        # 가독성을 위해 숫자에 쉼표(,) 포맷팅 처리
        formatted_df = df.copy()
        for col in ['Open', 'High', 'Low', 'Close']:
            formatted_df[col] = formatted_df[col].map('{:,.0f}원'.format)
        formatted_df['Volume'] = formatted_df['Volume'].map('{:,.0f}주'.format)
        
        st.dataframe(formatted_df.sort_index(ascending=False), use_container_width=True)
        
        # 순수 수치 다운로드 기능
        csv = df.to_csv().encode('utf-8')
        st.download_button(
            label="엑셀/CSV 파일 다운로드",
            data=csv,
            file_name=f"K_AI_Stock_{ticker}.csv",
            mime="text/csv",
        )
