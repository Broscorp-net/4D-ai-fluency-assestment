"""
4D AI Fluency Auditor — Streamlit app.
Upload a ChatGPT / Claude / Gemini chat export and get a personalized
4D (Delegation, Description, Discernment, Diligence) score + report.
"""
import os
import streamlit as st
from dotenv import load_dotenv

from core.parsers import auto_detect_and_parse, sample_exchanges, format_for_analysis
from core.evaluator import evaluate
from core.reporter import generate_html

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="4D AI Fluency Auditor",
    page_icon="🧠",
    layout="wide",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .main { background: #0F1117; }
  .block-container { padding-top: 2rem; max-width: 900px; }
  h1 { color: #7C83FF !important; }
  .stButton > button {
    background: linear-gradient(135deg, #7C83FF, #4A90D9);
    color: white; font-weight: 700; border: none;
    padding: 0.6rem 2rem; border-radius: 10px; font-size: 1rem;
    transition: opacity 0.2s;
  }
  .stButton > button:hover { opacity: 0.85; }
  .metric-box {
    background: #1A1D27; border: 1px solid #2E3250;
    border-radius: 16px; padding: 20px;
    text-align: center; height: 100%;
  }
  .metric-icon { font-size: 2rem; }
  .metric-label { font-size: 0.85rem; color: #8892B0; margin-top: 4px; }
  .metric-score { font-size: 3rem; font-weight: 800; line-height: 1.1; }
  .metric-status { font-size: 0.8rem; font-weight: 600; margin-top: 4px; }
  .disclaimer-box {
    background: #2A1F0E; border: 1px solid #7A5C1E;
    border-radius: 12px; padding: 14px 18px;
    font-size: 0.85rem; color: #F0C040; line-height: 1.7;
  }
</style>
""", unsafe_allow_html=True)

# ── Helpers ───────────────────────────────────────────────────────────────────
SCORE_COLORS = {range(0, 4): "#E74C3C", range(4, 7): "#F39C12", range(7, 11): "#27AE60"}
D_META = {
    "delegation":  ("🎯", "Delegation",   "Делегування"),
    "description": ("✍️", "Description",  "Опис"),
    "discernment": ("🔍", "Discernment",  "Розсудливість"),
    "diligence":   ("✅", "Diligence",    "Ретельність"),
}


def score_color(s: int) -> str:
    for r, c in SCORE_COLORS.items():
        if s in r:
            return c
    return "#27AE60"


def score_label(s: int) -> str:
    if s >= 8: return "Відмінно"
    if s >= 6: return "Добре"
    if s >= 4: return "Задовільно"
    return "Потребує розвитку"


def render_scorecard(scores: dict):
    cols = st.columns(4)
    for col, key in zip(cols, ["delegation", "description", "discernment", "diligence"]):
        icon, eng, ua = D_META[key]
        s = scores.get(key, 0)
        c = score_color(s)
        col.markdown(f"""
        <div class="metric-box">
          <div class="metric-icon">{icon}</div>
          <div class="metric-label">{eng}<br><small>{ua}</small></div>
          <div class="metric-score" style="color:{c}">{s}</div>
          <div class="metric-status" style="color:{c}">{score_label(s)}</div>
        </div>
        """, unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Налаштування")
    api_key = st.text_input(
        "Anthropic API Key",
        value=os.getenv("ANTHROPIC_API_KEY", ""),
        type="password",
        help="Отримати ключ: console.anthropic.com",
    )
    st.divider()
    st.markdown("### 📖 Як використовувати")
    st.markdown("""
1. **Вставте API ключ** Anthropic вище
2. **Експортуйте чати** з ChatGPT, Claude або Gemini
3. **Завантажте JSON** файл
4. Натисніть **Аналізувати**
5. Отримайте **персональний звіт**
    """)
    st.divider()
    with st.expander("📤 Як експортувати чати"):
        st.markdown("""
**ChatGPT:**
Settings → Data Controls → Export Data → отримаєте `conversations.json`

**Claude:**
claude.ai → Settings → Export data → `conversations.json`

**Gemini:**
Google Takeout → Gemini Apps Activity → JSON файл
        """)
    st.divider()
    st.markdown("""
<div class="disclaimer-box">
⚠️ <b>Diligence:</b> Не завантажуйте файли з комерційною таємницею, персональними даними клієнтів або конфіденційною інформацією компанії.
</div>
""", unsafe_allow_html=True)

# ── Main ──────────────────────────────────────────────────────────────────────
st.title("🧠 4D AI Fluency Auditor")
st.markdown(
    "Завантажте архів чатів і отримайте персональний звіт по **Delegation · Description · Discernment · Diligence**"
)
st.divider()

uploaded = st.file_uploader(
    "Завантажте JSON файл з архівом чатів",
    type=["json"],
    help="Підтримується: ChatGPT conversations.json, Claude export, Gemini export",
)

source_override = st.selectbox(
    "Джерело (авто-визначення або вкажіть вручну)",
    ["Авто", "ChatGPT", "Claude", "Gemini"],
    index=0,
)

col1, col2 = st.columns([1, 3])
analyze_btn = col1.button("🚀 Аналізувати", use_container_width=True)

if analyze_btn:
    if not api_key:
        st.error("Введіть Anthropic API Key у бічній панелі.")
        st.stop()
    if not uploaded:
        st.error("Завантажте JSON файл.")
        st.stop()

    with st.spinner("Читаємо та парсимо файл..."):
        raw = uploaded.read()
        try:
            exchanges, detected_source = auto_detect_and_parse(raw)
        except ValueError as e:
            st.error(str(e))
            st.stop()

        source = detected_source if source_override == "Авто" else source_override
        total = len(exchanges)

        if total == 0:
            st.error("Не вдалося знайти діалоги у файлі. Перевірте формат.")
            st.stop()

    st.success(f"✅ Знайдено {total} діалогів (джерело: **{source}**)")

    sample = sample_exchanges(exchanges, max_exchanges=40)
    conversation_text = format_for_analysis(sample)

    with st.spinner(f"Аналізуємо {len(sample)} діалогів по 4D фреймворку..."):
        try:
            result = evaluate(conversation_text, api_key)
        except Exception as e:
            st.error(f"Помилка API: {e}")
            st.stop()

    # ── Results ───────────────────────────────────────────────────────────────
    st.divider()
    scores = result.get("scores", {})
    overall = round(sum(scores.values()) / len(scores), 1) if scores else 0

    ocol1, ocol2 = st.columns([1, 3])
    ocol1.metric("🏆 Загальний Score", f"{overall}/10")
    ocol2.info(f"**Режим взаємодії:** {result.get('dominant_mode', '—')}  \n{result.get('summary', '')}")

    st.markdown("### Scorecard")
    render_scorecard(scores)

    st.divider()

    col_l, col_r = st.columns(2)

    with col_l:
        st.markdown("#### 📌 Виявлені патерни")
        for p in result.get("patterns", []):
            st.markdown(f"- {p}")

        st.markdown("#### 💪 Сильні сторони")
        for s in result.get("strengths", []):
            st.markdown(f"- {s}")

    with col_r:
        st.markdown("#### 🚧 Зони розвитку")
        for g in result.get("gaps", []):
            st.markdown(f"- {g}")

    st.divider()
    st.markdown("### 🎯 Actionable рекомендації")
    for i, rec in enumerate(result.get("recommendations", []), 1):
        with st.expander(f"{i}. {rec.get('title', '')}"):
            st.markdown(rec.get("description", ""))
            st.markdown("**💡 Шаблон промпту:**")
            st.code(rec.get("example_prompt", ""), language=None)

    st.divider()

    # Download HTML report
    html_report = generate_html(result, source, total)
    st.download_button(
        label="📥 Завантажити повний HTML звіт",
        data=html_report.encode("utf-8"),
        file_name="4d_ai_fluency_report.html",
        mime="text/html",
        use_container_width=False,
    )

else:
    # Empty state
    st.markdown("""
    <div style="text-align:center; padding: 60px 20px; color: #8892B0;">
      <div style="font-size: 4rem; margin-bottom: 16px;">🧠</div>
      <div style="font-size: 1.2rem; font-weight: 600; color: #E8EAF6;">Готовий до аналізу</div>
      <div style="margin-top: 8px;">Завантажте JSON файл і натисніть <b>Аналізувати</b></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### Що таке 4D фреймворк?")
    c1, c2, c3, c4 = st.columns(4)
    for col, (icon, eng, ua, desc) in zip(
        [c1, c2, c3, c4],
        [
            ("🎯", "Delegation", "Делегування", "Чи правильно обираєш коли і як залучати ШІ?"),
            ("✍️", "Description", "Опис", "Наскільки чіткі та конкретні твої промпти?"),
            ("🔍", "Discernment", "Розсудливість", "Чи перевіряєш і критично оцінюєш відповіді?"),
            ("✅", "Diligence", "Ретельність", "Чи несеш відповідальність за результат?"),
        ],
    ):
        col.markdown(f"""
        <div class="metric-box" style="height:auto; padding:16px;">
          <div class="metric-icon">{icon}</div>
          <div style="font-weight:700; margin-top:8px;">{eng}</div>
          <div class="metric-label">{ua}</div>
          <div style="font-size:0.82rem; color:#8892B0; margin-top:8px;">{desc}</div>
        </div>
        """, unsafe_allow_html=True)
