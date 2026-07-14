import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# --- 페이지 설정 ---
st.set_page_config(
    page_title="인터랙티브 주식 분석 대시보드",
    page_icon="📈",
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
        color: #1E88E5;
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

# --- 사이드바 컨트롤러 ---
st.sidebar.header("⚙️ 분석 설정")

# 1. 주식 티커 입력
ticker = st.sidebar.text_input("주식 티커 입력 (Yahoo Finance 기준)", value="AAPL").upper()

# 2. 기간 선택
today = datetime.today()
default_start = today - timedelta(days=365)

start_date = st.sidebar.date_input("시작일", default_start)
end_date = st.sidebar.date_input("종료일", today)

# 3. 기술적 지표 설정
st.sidebar.markdown("---")
st.sidebar.subheader("기술적 지표 설정")
show_ma = st.sidebar.checkbox("이동평균선(SMA) 표시", value=True)
ma_period_1 = st.sidebar.slider("단기 SMA 기간", min_value=5, max_value=50, value=20)
ma_period_2 = st.sidebar.slider("장기 SMA 기간", min_value=20, max_value=200, value=50)

show_macd = st.sidebar.checkbox("MACD 보조지표 표시", value=True)

# --- 데이터 로드 함수 (캐싱 적용) ---
@st.cache_data(ttl=3600)  # 1시간 동안 캐시 유지
def load_data(ticker_symbol, start, end):
    try:
        data = yf.download(ticker_symbol, start=start, end=end)
        if data.empty:
            return None
        # MultiIndex 컬럼 골칫거리 해결을 위해 플랫화
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.droplevel(1)
        return data
    except Exception as e:
        st.error(f"데이터 로드 중 오류가 발생했습니다: {e}")
        return None

# --- 데이터 불러오기 및 예외 처리 ---
df = load_data(ticker, start_date, end_date)

# 타이틀 영역
st.title("📈 인터랙티브 주식 데이터 분석 웹")
st.markdown(f"**Yahoo Finance** 데이터를 기반으로 실시간에 가까운 {ticker} 주가 분석 정보를 제공합니다.")
st.markdown("---")

if df is None or len(df) == 0:
    st.warning("⚠️ 데이터를 가져오지 못했습니다. 티커명이 정확한지, 기간 설정이 올바른지 확인해주세요. (예: AAPL, TSLA, 005930.KS)")
else:
    # --- 1. 주요 지표 요약 (Key Metrics) ---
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
            value=f"${latest_close:.2f}" if "." in ticker or len(ticker) < 5 else f"{latest_close:,.0f}원", 
            delta=f"{price_change:+.2f} ({pct_change:+.2f}%)"
        )
    with col2:
        st.metric(label="52주 최고가", value=f"${high_52w:.2f}" if "." in ticker or len(ticker) < 5 else f"{high_52w:,.0f}원")
    with col3:
        st.metric(label="52주 최저가", value=f"${low_52w:.2f}" if "." in ticker or len(ticker) < 5 else f"{low_52w:,.0f}원")
    with col4:
        st.metric(label="평균 거래량", value=f"{vol_mean:,.0f}")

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
    # MACD 표시 여부에 따라 서브플롯 레이아웃 동적 결정
    if show_macd:
        fig = make_subplots(
            rows=3, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.03, 
            subplot_titles=('주가 차트', '거래량 (Volume)', 'MACD Indicator'),
            row_width=[0.2, 0.15, 0.65] # 각 서브플롯의 세로 비율
        )
    else:
        fig = make_subplots(
            rows=2, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.04, 
            subplot_titles=('주가 차트', '거래량 (Volume)'),
            row_width=[0.25, 0.75]
        )

    # 3-1. 메인 캔들스틱/라인 차트
    fig.add_trace(
        go.Candlestick(
            x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], 
            name='주가 (Candlestick)',
            increasing_line_color='#ef5350', decreasing_line_color='#26a69a' # 한국식 빨강/초록 테마 원할 시 교체 가능
        ),
        row=1, col=1
    )

    # 이동평균선 추가
    if show_ma:
        fig.add_trace(go.Scatter(x=df.index, y=df['SMA1'], mode='lines', name=f'{ma_period_1} SMA', line=dict(color='#ff9800', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df['SMA2'], mode='lines', name=f'{ma_period_2} SMA', line=dict(color='#2196f3', width=1.5)), row=1, col=1)

    # 3-2. 거래량 차트
    # 주가 상승/하락에 따라 거래량 바 색상 매칭
    colors = ['#ef5350' if df['Close'].iloc[i] >= df['Open'].iloc[i] else '#26a69a' for i in range(len(df))]
    fig.add_trace(
        go.Bar(x=df.index, y=df['Volume'], name='거래량', marker_color=colors, opacity=0.8),
        row=2, col=1
    )

    # 3-3. MACD 차트
    if show_macd:
        fig.add_trace(go.Scatter(x=df.index, y=df['MACD'], mode='lines', name='MACD', line=dict(color='#ff007f', width=1.5)), row=3, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df['Signal'], mode='lines', name='Signal', line=dict(color='#00e5ff', width=1.5)), row=3, col=1)
        
        hist_colors = ['#ef5350' if val >= 0 else '#26a69a' for val in df['Hist']]
        fig.add_trace(go.Bar(x=df.index, y=df['Hist'], name='Histogram', marker_color=hist_colors, opacity=0.5), row=3, col=1)

    # 스타일 업데이트 및 인터랙티브 레이아웃 적용
    fig.update_layout(
        height=750,
        hovermode='x unified',
        template='plotly_dark',
        xaxis_rangeslider_visible=False, # 하단 기본 슬라이더는 제거하고 Plotly 드래그로 줌인하도록 함
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=20, r=20, t=50, b=20)
    )

    # X축 레이아웃 통합
    fig.update_xaxes(showgrid=True, gridwidth=1, gridcolor='#2d3142')
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor='#2d3142')

    # 웹 화면에 플롯 출력
    st.plotly_chart(fig, use_container_width=True)

    # --- 4. raw 데이터 테이블 및 다운로드 기능 ---
    st.subheader("📊 주가 데이터 상세 보기")
    
    with st.expander("여기를 클릭하여 전체 데이터 테이블 보기"):
        st.dataframe(df.sort_index(ascending=False), use_container_width=True)
        
        # CSV 다운로드 버튼
        csv = df.to_csv().encode('utf-8')
        st.download_button(
            label="CSV 파일로 다운로드",
            data=csv,
            file_name=f"{ticker}_stock_data.csv",
            mime="text/csv",
        )
