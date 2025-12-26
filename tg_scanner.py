import streamlit as st
import requests
import pandas as pd
import numpy as np

# --- НАСТРОЙКИ ---
st.set_page_config(page_title="Ultimate Halal Hunter", layout="wide", page_icon="🦁")

st.title("🦁 ULTIMATE SPOT HUNTER 2.0")
st.markdown("""
Этот алгоритм анализирует не только RSI, но и:
* 📊 **Объемы** (зашли ли деньги?)
* 🧱 **Уровни поддержки** (низко ли цена?)
* 🕯 **Свечные паттерны** (есть ли разворот?)
""")

# --- 1. АВТО-СПИСОК МОНЕТ ---
@st.cache_data(ttl=300)
def get_top_coins():
    try:
        url = "https://api.binance.com/api/v3/ticker/24hr"
        data = requests.get(url, timeout=5).json()
        df = pd.DataFrame(data)
        df['quoteVolume'] = df['quoteVolume'].astype(float)
        df = df.sort_values(by='quoteVolume', ascending=False)
        df = df[df['symbol'].str.endswith('USDT')]
        ignore = ['USDCUSDT', 'FDUSDUSDT', 'USDPUSDT', 'TUSDUSDT', 'DAIUSDT']
        return df[~df['symbol'].isin(ignore)]['symbol'].head(30).str.replace('USDT', '').tolist()
    except:
        return ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "MATIC", "LTC", "LINK", "ATOM", "PEPE"]

# --- 2. МАТЕМАТИКА АНАЛИЗА ---
def analyze_coin(coin):
    try:
        # Берем 100 свечей (15 минутки)
        url = "https://api.binance.com/api/v3/klines"
        params = {"symbol": coin + "USDT", "interval": "15m", "limit": 100}
        resp = requests.get(url, params=params, timeout=2)
        if resp.status_code != 200: return None
        
        data = resp.json()
        df = pd.DataFrame(data, columns=['Time', 'Open', 'High', 'Low', 'Close', 'Volume', 'x', 'y', 'z', 'a', 'b', 'c'])
        
        # Превращаем строки в числа
        df['Open'] = df['Open'].astype(float)
        df['High'] = df['High'].astype(float)
        df['Low'] = df['Low'].astype(float)
        df['Close'] = df['Close'].astype(float)
        df['Volume'] = df['Volume'].astype(float)
        
        # --- ИНДИКАТОРЫ ---
        
        # 1. RSI (Индекс силы)
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = rsi.iloc[-1]
        
        # 2. Уровень поддержки (Минимум за последние 50 свечей)
        support_level = df['Low'].tail(50).min()
        current_price = df['Close'].iloc[-1]
        dist_to_support = (current_price - support_level) / current_price * 100 # % от дна
        
        # 3. Объем (Volume Spike)
        avg_volume = df['Volume'].tail(20).mean()
        current_volume = df['Volume'].iloc[-1]
        vol_ratio = current_volume / avg_volume # Если > 1.5, значит объем большой
        
        # 4. Свечной паттерн "МОЛОТ" (Hammer) - разворот вверх
        # (Маленькое тело, длинная тень снизу)
        last_candle = df.iloc[-1]
        body = abs(last_candle['Close'] - last_candle['Open'])
        lower_shadow = min(last_candle['Close'], last_candle['Open']) - last_candle['Low']
        upper_shadow = last_candle['High'] - max(last_candle['Close'], last_candle['Open'])
        
        is_hammer = False
        if body > 0:
            if (lower_shadow > 2 * body) and (upper_shadow < body):
                is_hammer = True
        
        # --- СИСТЕМА БАЛЛОВ (SCORING) ---
        score = 0
        reasons = []
        
        # Баллы за RSI
        if current_rsi < 30: 
            score += 30
            reasons.append("✅ RSI перепродан (<30)")
        elif current_rsi < 40:
            score += 15
        
        # Баллы за Поддержку
        if dist_to_support < 1.0: # Если цена близко к дну (менее 1%)
            score += 25
            reasons.append("✅ Цена на ДНЕ (Уровень поддержки)")
        elif dist_to_support < 3.0:
            score += 10
            
        # Баллы за Объем
        if vol_ratio > 1.5:
            score += 20
            reasons.append(f"✅ Всплеск объема (x{vol_ratio:.1f})")
            
        # Баллы за Паттерн
        if is_hammer:
            score += 25
            reasons.append("✅ Свеча 'Молот' (Сигнал разворота)")
            
        return {
            "coin": coin,
            "price": current_price,
            "score": score,
            "reasons": reasons,
            "rsi": current_rsi
        }
        
    except: return None

# --- 3. ИНТЕРФЕЙС ---

if st.button("🦁 НАЧАТЬ ПОЛНЫЙ АНАЛИЗ"):
    coins = get_top_coins()
    st.info(f"Анализирую {len(coins)} монет по стратегии 'Снайпер'...")
    
    progress = st.progress(0)
    
    strong_buy = [] # > 70 баллов
    medium_buy = [] # 50-70 баллов
    
    for i, coin in enumerate(coins):
        progress.progress((i + 1) / len(coins))
        result = analyze_coin(coin)
        
        if result:
            if result['score'] >= 70:
                strong_buy.append(result)
            elif result['score'] >= 50:
                medium_buy.append(result)
                
    progress.empty()
    
    # ВЫВОД РЕЗУЛЬТАТОВ
    
    st.header("💎 СИЛЬНЫЕ СИГНАЛЫ (Score > 70)")
    if not strong_buy:
        st.warning("Сейчас нет идеальных сигналов. Рынок спокойный.")
    else:
        for item in strong_buy:
            with st.container(border=True):
                c1, c2 = st.columns([1, 3])
                c1.metric(item['coin'], f"${item['price']}", f"RSI: {item['rsi']:.1f}")
                c2.write(f"### Рейтинг: {item['score']}/100 ⭐️")
                for reason in item['reasons']:
                    c2.success(reason)
                st.markdown(f"[👉 Торговать {item['coin']} на Binance](https://www.binance.com/ru/trade/{item['coin']}_USDT)")

    st.divider()
    
    st.subheader("👀 Присмотреться (Score 50-70)")
    if medium_buy:
        # Показываем таблицей для экономии места
        for item in medium_buy:
            with st.expander(f"{item['coin']} (Рейтинг: {item['score']})"):
                st.write(f"Цена: ${item['price']}")
                for r in item['reasons']:
                    st.write(r)

    st.success("Анализ завершен! Помни: покупаем на Споте, без плечей. Халяль Трейдинг. 🤝")