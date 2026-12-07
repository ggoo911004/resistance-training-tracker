!pip install -q gradio plotly

import os
import json
import html
from datetime import datetime, date, timedelta, timezone
import gradio as gr
import pandas as pd
import plotly.graph_objects as go

# ==============================================================================
# 0. 全域常數、台灣時區、複合動作肌群映射與解剖恢復資料庫
# ==============================================================================
TW_TZ = timezone(timedelta(hours=8))
DAILY_CSV_FILE = "daily_training_log.csv"
WEEKLY_CSV_FILE = "weekly_training_summary.csv"

MUSCLE_GROUPS = [
    "胸 (Chest)",
    "背 (Back)",
    "腿 (Legs)",
    "肩 (Shoulders)",
    "手臂 (Arms)",
    "核心 (Core)",
]

# 各肌群標準恢復時間（小時）：大肌群 72h、中肌群 48h、小肌群 24~36h
MUSCLE_RECOVERY_HOURS = {
    "胸 (Chest)": 48.0,
    "背 (Back)": 72.0,
    "腿 (Legs)": 72.0,
    "肩 (Shoulders)": 48.0,
    "手臂 (Arms)": 36.0,
    "核心 (Core)": 24.0,
}

# 常見動作：包含「主導肌群 (primary)」與「協同發力肌群 (secondary)」
QUICK_EXERCISES = {
    "平板槓鈴臥推": {"primary": "胸 (Chest)", "secondary": ["肩 (Shoulders)", "手臂 (Arms)"], "w": 70.0, "r": 8, "s": 4},
    "上斜啞鈴臥推": {"primary": "胸 (Chest)", "secondary": ["肩 (Shoulders)", "手臂 (Arms)"], "w": 24.0, "r": 10, "s": 4},
    "雙槓撐體": {"primary": "胸 (Chest)", "secondary": ["手臂 (Arms)", "肩 (Shoulders)"], "w": 65.0, "r": 10, "s": 3},
    "滑輪下拉": {"primary": "背 (Back)", "secondary": ["手臂 (Arms)"], "w": 55.0, "r": 10, "s": 4},
    "槓鈴划船": {"primary": "背 (Back)", "secondary": ["手臂 (Arms)", "核心 (Core)"], "w": 60.0, "r": 10, "s": 4},
    "引體向上": {"primary": "背 (Back)", "secondary": ["手臂 (Arms)", "核心 (Core)"], "w": 70.0, "r": 8, "s": 4},
    "槓鈴深蹲": {"primary": "腿 (Legs)", "secondary": ["核心 (Core)", "背 (Back)"], "w": 90.0, "r": 8, "s": 4},
    "傳統硬舉": {"primary": "腿 (Legs)", "secondary": ["背 (Back)", "核心 (Core)"], "w": 100.0, "r": 5, "s": 4},
    "羅馬尼亞硬舉": {"primary": "腿 (Legs)", "secondary": ["背 (Back)", "核心 (Core)"], "w": 70.0, "r": 10, "s": 4},
    "啞鈴肩推": {"primary": "肩 (Shoulders)", "secondary": ["手臂 (Arms)", "核心 (Core)"], "w": 18.0, "r": 10, "s": 4},
    "啞鈴側平舉": {"primary": "肩 (Shoulders)", "secondary": [], "w": 10.0, "r": 12, "s": 4},
    "二頭肌彎舉": {"primary": "手臂 (Arms)", "secondary": [], "w": 14.0, "r": 12, "s": 3},
    "三頭肌下壓": {"primary": "手臂 (Arms)", "secondary": [], "w": 25.0, "r": 12, "s": 3},
    "懸垂舉腿": {"primary": "核心 (Core)", "secondary": ["手臂 (Arms)"], "w": 15.0, "r": 12, "s": 3},
    "滑輪捲腹": {"primary": "核心 (Core)", "secondary": [], "w": 30.0, "r": 15, "s": 3},
}

# 3D 人體結構解剖學資料庫
MUSCLE_ANATOMY = {
    "胸 (Chest)": {
        "en": "Pectoralis Major & Minor",
        "regions": "上胸（鎖骨部）、中胸（胸骨部）、下胸（肋骨部）、前鋸肌",
        "function": "負責肩關節「水平內收」、肩屈曲與內旋，是所有水平推舉（如臥推、撐體）的主要動力來源。",
        "exercises": ["平板槓鈴臥推", "上斜啞鈴臥推", "雙槓撐體"],
        "tip": "下放時保持肩胛骨後收下壓，能最大化胸大肌張力並減少肩前側壓力。",
        "camera": "front",
        "recovery_hours": 48,
    },
    "背 (Back)": {
        "en": "Latissimus Dorsi, Trapezius & Erector Spinae",
        "regions": "闊背肌（倒三角寬度）、斜方肌上/中/下束、菱形肌、豎脊肌（下背穩定）",
        "function": "負責肩關節「伸展、內收」與肩胛骨後收下壓，維持脊椎剛性，與胸肌形成關鍵的推拉拮抗平衡。",
        "exercises": ["引體向上", "槓鈴划船", "滑輪下拉", "傳統硬舉（協同）"],
        "tip": "拉動時想像以「手肘往後下方帶」取代用手臂硬拉，更能精準啟動闊背肌。",
        "camera": "back",
        "recovery_hours": 72,
    },
    "腿 (Legs)": {
        "en": "Quadriceps, Glutes, Hamstrings & Calves",
        "regions": "股四頭肌（大腿前側）、臀大肌、腿後側肌群（膕繩肌）、小腿腓腸肌",
        "function": "人體最大肌群與下肢發力引擎，負責髖伸、膝伸與踝關節蹠屈，主導深蹲、硬舉與整體力量輸出。",
        "exercises": ["槓鈴深蹲", "傳統硬舉", "羅馬尼亞硬舉"],
        "tip": "下蹲時維持足底三點著地與膝蓋對齊腳尖方向，可提升發力效率並保護膝關節。",
        "camera": "front",
        "recovery_hours": 72,
    },
    "肩 (Shoulders)": {
        "en": "Deltoids (Anterior, Lateral & Posterior)",
        "regions": "三角肌前束、三角肌中束（決定肩寬立體感）、三角肌後束、旋轉肌袖",
        "function": "包覆肩關節提供 360° 穩定度，主導手臂外展、過頭推舉，並在臥推等水平推舉中扮演關鍵協同角色。",
        "exercises": ["啞鈴肩推", "啞鈴側平舉", "平板槓鈴臥推（協同）"],
        "tip": "側平舉微往前傾約 15–30°（肩胛骨平面）能避免肩峰夾擠並更集中刺激中束。",
        "camera": "front",
        "recovery_hours": 48,
    },
    "手臂 (Arms)": {
        "en": "Biceps Brachii, Triceps & Forearms",
        "regions": "肱二頭肌（長短頭）、肱三頭肌（推舉鎖定核心）、前臂屈伸與握力肌群",
        "function": "主導肘關節屈曲（二頭）與伸展（三頭）以及握力傳遞，是推舉、划船與引體向上不可或缺的協同發力肌群。",
        "exercises": ["二頭肌彎舉", "三頭肌下壓", "臥推/划船（協同）"],
        "tip": "複合動作中三頭肌負責推舉鎖定、二頭肌協助拉舉，孤立訓練時固定大臂可提升張力。",
        "camera": "front",
        "recovery_hours": 36,
    },
    "核心 (Core)": {
        "en": "Rectus Abdominis, Obliques & Transverse Abdominis",
        "regions": "腹直肌（六塊肌）、腹內外斜肌（側腰旋轉穩定）、腹橫肌（深層天然護腰）",
        "function": "透過腹內壓抗屈曲與抗旋轉，在深蹲、硬舉、肩推等複合動作中穩定脊椎並傳遞上下肢力量。",
        "exercises": ["懸垂舉腿", "滑輪捲腹", "深蹲/硬舉（協同）"],
        "tip": "大重量複合動作前深吸氣撐開腹腔 360°（伐氏呼吸），可大幅提升脊椎穩定性。",
        "camera": "front",
        "recovery_hours": 24,
    },
}

TABLE_COLS = [
    "紀錄時間",
    "訓練動作",
    "主導肌群",
    "協同肌群",
    "重量 (kg)",
    "次數",
    "組數",
    "RPE",
    "小計容量 (kg)",
    "預估 1RM (kg)",
]

PLAN_COLS = [
    "建議訓練動作",
    "主導肌群",
    "協同肌群",
    "建議重量 (kg)",
    "次數",
    "組數",
    "目標 RPE",
    "預估容量 (kg)",
    "調整說明",
]

DAILY_COLS = ["Date", "Saved_At", "Week_Start", "Week", "Exercises", "Total_Volume_kg", "Avg_RPE"] + MUSCLE_GROUPS
WEEKLY_COLS = ["Week_Start", "Week", "Train_Days", "Total_Volume_kg", "Avg_RPE"] + MUSCLE_GROUPS

# 精緻現代化全域介面樣式（大字體、寬敞無捲軸、適合簡報錄影展示）
CUSTOM_CSS = """
.gradio-container { max-width: 1500px !important; margin: 0 auto !important; }
.gradio-container table th, .gradio-container table td { font-size: 14px !important; padding: 8px 10px !important; }
.hero-banner {
    background: linear-gradient(125deg, #0f172a 0%, #1e3a8a 58%, #0369a1 100%);
    border-radius: 18px;
    padding: 20px 26px;
    color: #f8fafc;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.16);
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
}
.hero-title { font-size: 24px; font-weight: 800; letter-spacing: -0.3px; color: #ffffff; margin-bottom: 5px; }
.hero-sub { font-size: 14.5px; color: #cbd5e1; }
.hero-pills { display: flex; gap: 8px; flex-wrap: wrap; }
.hero-pill {
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.28);
    color: #e0f2fe;
    padding: 5px 13px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    backdrop-filter: blur(6px);
}
.kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 4px 0 14px 0; }
.kpi-card {
    background: linear-gradient(145deg, #ffffff 0%, #f8fafc 100%);
    border: 1px solid #e2e8f0;
    border-radius: 15px;
    padding: 16px 18px;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.05);
    transition: transform 0.15s ease;
}
.kpi-card:hover { transform: translateY(-1px); }
.kpi-title { font-size: 14px; color: #475569; font-weight: 700; margin-bottom: 6px; }
.kpi-value { font-size: 27px; color: #0f172a; font-weight: 800; line-height: 1.2; }
.kpi-sub { font-size: 13.5px; color: #2563eb; margin-top: 6px; font-weight: 600; }

/* 本週漸進超負荷進度條卡片 */
.progress-card {
    background: linear-gradient(135deg, #ffffff 0%, #f1f5f9 100%);
    border: 1px solid #cbd5e1;
    border-radius: 15px;
    padding: 15px 20px;
    margin-bottom: 16px;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.05);
}
.prog-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 9px;
}
.prog-title { font-size: 15.5px; font-weight: 800; color: #0f172a; }
.prog-meta { font-size: 14.5px; font-weight: 800; color: #2563eb; }
.prog-track {
    width: 100%;
    height: 16px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
    display: flex;
    position: relative;
}
.prog-fill-saved {
    height: 100%;
    background: linear-gradient(90deg, #2563eb 0%, #0ea5e9 100%);
    transition: width 0.4s ease;
}
.prog-fill-saved.done {
    background: linear-gradient(90deg, #16a34a 0%, #10b981 100%);
}
.prog-fill-pending {
    height: 100%;
    background: repeating-linear-gradient(
        45deg,
        #38bdf8,
        #38bdf8 6px,
        #7dd3fc 6px,
        #7dd3fc 12px
    );
    transition: width 0.4s ease;
}
.prog-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
    font-size: 13.5px;
    color: #334155;
    font-weight: 600;
}

/* 重訓打卡熱力日曆（週一～週日在最上方，每列代表一週） */
.cal-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 18px 22px;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.05);
    margin: 8px 0 16px 0;
}
.cal-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 14px;
}
.cal-title { font-size: 16.5px; font-weight: 800; color: #0f172a; }
.cal-stats { display: flex; gap: 16px; flex-wrap: wrap; font-size: 14px; color: #475569; font-weight: 600; }
.cal-stats b { color: #0f172a; font-weight: 800; }
.cal-table-wrap { overflow-x: auto; }
.cal-matrix {
    display: grid;
    grid-template-columns: 118px repeat(7, minmax(64px, 1fr));
    gap: 6px;
    align-items: center;
}
.cal-dow-head {
    text-align: center;
    font-size: 13.5px;
    font-weight: 800;
    color: #334155;
    padding: 6px 4px;
    background: #f1f5f9;
    border-radius: 8px;
}
.cal-dow-corner {
    text-align: center;
    font-size: 12.5px;
    font-weight: 700;
    color: #64748b;
    padding: 6px 4px;
}
.cal-wk-row-lbl {
    font-size: 12.5px;
    color: #475569;
    font-weight: 700;
    text-align: right;
    padding-right: 8px;
    white-space: nowrap;
}
.cal-day-cell {
    height: 32px;
    border-radius: 7px;
    border: 1px solid rgba(15, 23, 42, 0.09);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 700;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
    cursor: default;
}
.cal-day-cell:hover { transform: translateY(-1px); box-shadow: 0 3px 8px rgba(15, 23, 42, 0.16); border-color: #0f172a; }
.cal-day-cell.is-today { outline: 2.5px solid #2563eb; outline-offset: 1px; }
.cal-legend {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 6px;
    margin-top: 12px;
    font-size: 13px;
    color: #475569;
    font-weight: 600;
}
.cal-leg-box { width: 15px; height: 15px; border-radius: 3px; border: 1px solid rgba(15,23,42,0.08); }

.panel-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 16px !important;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
}
.left-equal-panel {
    min-height: 940px !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
}
@media (max-width: 768px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
"""

# ==============================================================================
# 1. 日期、週期時間引擎、肌群恢復度計算與資料讀寫
# ==============================================================================
def now_tw():
    return datetime.now(TW_TZ)


def today_tw_str():
    return now_tw().strftime("%Y-%m-%d")


def now_time_str():
    return now_tw().strftime("%H:%M:%S")


def now_datetime_str():
    return now_tw().strftime("%Y-%m-%d %H:%M:%S")


def parse_date_safe(date_str):
    if not date_str or not str(date_str).strip():
        return now_tw().date(), False
    s = str(date_str).strip().replace("/", "-")
    try:
        return datetime.strptime(s, "%Y-%m-%d").date(), True
    except ValueError:
        return now_tw().date(), False


def get_week_info(d: date):
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)
    iso_year, iso_week, _ = d.isocalendar()
    week_start_str = monday.strftime("%Y-%m-%d")
    week_label = f"{iso_year}-W{iso_week:02d} ({monday.strftime('%m/%d')}~{sunday.strftime('%m/%d')})"
    return week_start_str, week_label


def init_data():
    pd.DataFrame(columns=DAILY_COLS).to_csv(DAILY_CSV_FILE, index=False)
    pd.DataFrame(columns=WEEKLY_COLS).to_csv(WEEKLY_CSV_FILE, index=False)


def load_daily_df():
    if not os.path.exists(DAILY_CSV_FILE):
        init_data()
    df = pd.read_csv(DAILY_CSV_FILE)
    for c in DAILY_COLS:
        if c not in df.columns:
            df[c] = 0.0 if (c in MUSCLE_GROUPS or c in ("Total_Volume_kg", "Avg_RPE")) else ""
    return df[DAILY_COLS]


def build_weekly_df(daily_df=None):
    if daily_df is None:
        daily_df = load_daily_df()
    if daily_df.empty:
        wdf = pd.DataFrame(columns=WEEKLY_COLS)
        wdf.to_csv(WEEKLY_CSV_FILE, index=False)
        return wdf

    df = daily_df.copy()
    wk_starts, wk_labels = [], []
    for ds in df["Date"]:
        d_obj, _ = parse_date_safe(ds)
        ws, wl = get_week_info(d_obj)
        wk_starts.append(ws)
        wk_labels.append(wl)
    df["Week_Start"] = wk_starts
    df["Week"] = wk_labels

    rows = []
    for (ws, wl), grp in df.groupby(["Week_Start", "Week"], sort=True):
        tot_v = round(float(grp["Total_Volume_kg"].sum()), 1)
        if tot_v > 0:
            w_rpe = round(float((grp["Total_Volume_kg"] * grp["Avg_RPE"]).sum() / tot_v), 1)
        else:
            w_rpe = round(float(grp["Avg_RPE"].mean()), 1)
        train_days = int(grp["Date"].nunique())
        m_sums = {m: round(float(grp[m].sum()), 1) for m in MUSCLE_GROUPS}
        rows.append({
            "Week_Start": ws,
            "Week": wl,
            "Train_Days": train_days,
            "Total_Volume_kg": tot_v,
            "Avg_RPE": w_rpe,
            **m_sums,
        })

    wdf = pd.DataFrame(rows).sort_values("Week_Start").reset_index(drop=True)[WEEKLY_COLS]
    wdf.to_csv(WEEKLY_CSV_FILE, index=False)
    return wdf


def load_weekly_df():
    return build_weekly_df(load_daily_df())


def check_week_rollover_notice(weekly_df, ref_date_str=None):
    d_ref, _ = parse_date_safe(ref_date_str or today_tw_str())
    cur_ws, cur_wl = get_week_info(d_ref)
    if weekly_df.empty:
        return f"📅 所屬週次：{cur_wl}（尚未建立紀錄）", False
    last_ws = str(weekly_df["Week_Start"].iloc[-1])
    last_wl = str(weekly_df["Week"].iloc[-1])
    if cur_ws > last_ws:
        return f"🆕 已跨入新週次：{cur_wl}（上一紀錄週 {last_wl.split(' ')[0]}），結算本日將自動開啟新週！", True
    return f"📅 累積於週次：{cur_wl}（同週多日結算自動加總）", False


def short_muscle_name(m):
    return m.split(" ")[0] if m else ""


def format_secondary_label(sec_list):
    if not sec_list:
        return "—（孤立動作）"
    return "、".join(short_muscle_name(m) for m in sec_list)


def parse_secondary_from_label(label_str):
    if not label_str or "孤立" in label_str or label_str == "—":
        return []
    return [m for m in MUSCLE_GROUPS if short_muscle_name(m) in label_str]


def compute_muscle_volumes_from_records(records):
    """複合動作 70% 主導 / 30% 均分協同（總和 100% 不灌水）"""
    sums = {m: 0.0 for m in MUSCLE_GROUPS}
    for r in records:
        primary = r[2]
        sec_list = [m for m in parse_secondary_from_label(r[3]) if m != primary]
        vol = float(r[8])
        if sec_list:
            sums[primary] = sums.get(primary, 0.0) + vol * 0.70
            share = (vol * 0.30) / len(sec_list)
            for sm in sec_list:
                sums[sm] = sums.get(sm, 0.0) + share
        else:
            sums[primary] = sums.get(primary, 0.0) + vol
    return {k: round(v, 1) for k, v in sums.items()}


def compute_muscle_recovery(daily_df, records, ref_date_str=None):
    """依據各肌群最後一次有效訓練日期、RPE 強度與生理恢復週期（24h~72h），計算每個肌群恢復百分比"""
    ref_d, _ = parse_date_safe(ref_date_str or today_tw_str())
    today_vols = compute_muscle_volumes_from_records(records) if records else {m: 0.0 for m in MUSCLE_GROUPS}
    today_rpe = (sum(float(r[7]) for r in records) / len(records)) if records else 8.0

    recovery_map = {}
    for m in MUSCLE_GROUPS:
        base_need_h = MUSCLE_RECOVERY_HOURS[m]
        # 若本日暫存課表已有明顯刺激（>= 250 kg），視為剛訓練完（處於疲勞恢復初期）
        if today_vols.get(m, 0.0) >= 250.0:
            rpe_penalty = 10 if today_rpe >= 9.0 else 0
            pct = max(15, 25 - rpe_penalty)
            recovery_map[m] = {
                "pct": pct,
                "days_ago": 0,
                "last_date": ref_d.strftime("%Y-%m-%d"),
                "status": "本日訓練刺激中",
                "advice": f"建議後續預留 {int(base_need_h // 24)} 天恢復期",
            }
            continue

        # 否則回溯 daily_df 找該肌群最後一次有效訓練（>= 250 kg，且日期 <= ref_d）
        last_d = None
        last_rpe = 8.0
        last_v = 0.0
        if not daily_df.empty:
            for _, row in daily_df.iterrows():
                v = float(row.get(m, 0.0) or 0.0)
                if v < 250.0:
                    continue
                row_d, ok = parse_date_safe(row["Date"])
                if not ok or row_d > ref_d:
                    continue
                if last_d is None or row_d >= last_d:
                    last_d = row_d
                    last_rpe = float(row.get("Avg_RPE", 8.0) or 8.0)
                    last_v = v

        if last_d is None:
            recovery_map[m] = {
                "pct": 100,
                "days_ago": -1,
                "last_date": "近期未訓練",
                "status": "完全充沛 🟢",
                "advice": "已 100% 準備就緒，今日適合安排主項訓練！",
            }
        else:
            days_ago = max(0, (ref_d - last_d).days)
            # 假設距今滿整天，額外加上 6 小時自然作息恢復；若上次高 RPE (>=9) 需多休 12 小時
            elapsed_h = days_ago * 24.0 + (6.0 if days_ago > 0 else 4.0)
            need_h = base_need_h + (12.0 if last_rpe >= 9.0 else 0.0)
            if last_v < 700.0:
                need_h *= 0.8  # 輕度協同刺激恢復較快
            pct = int(min(100, max(15, round((elapsed_h / need_h) * 100))))
            remain_h = max(0.0, need_h - elapsed_h)
            remain_days = max(1, int(round(remain_h / 24.0))) if remain_h > 8 else 0

            if pct >= 90:
                st = "已完全恢復 🟢"
                adv = "狀態極佳，今日非常適合排入課表！"
            elif pct >= 55:
                st = "恢復進行中 🟡"
                adv = f"可進行中低強度輔助，或再休約 {max(1, remain_days)} 天達巔峰"
            else:
                st = "疲勞恢復期 🔴"
                adv = f"剛承受高強度刺激（RPE {last_rpe:.1f}），建議再休 {max(1, remain_days)} 天"

            recovery_map[m] = {
                "pct": pct,
                "days_ago": days_ago,
                "last_date": last_d.strftime("%Y-%m-%d"),
                "status": st,
                "advice": adv,
            }
    return recovery_map


def records_to_df(records):
    if not records:
        return pd.DataFrame(columns=TABLE_COLS)
    return pd.DataFrame(records, columns=TABLE_COLS)


def plan_to_df(plan_rows):
    if not plan_rows:
        return pd.DataFrame(columns=PLAN_COLS)
    return pd.DataFrame(plan_rows, columns=PLAN_COLS)


def compute_fatigue_status(weekly_df, records):
    rpe_today = sum(float(r[7]) for r in records) / len(records) if records else None
    last_rpe = float(weekly_df["Avg_RPE"].iloc[-1]) if not weekly_df.empty else None
    active_rpe = rpe_today if rpe_today is not None else (last_rpe if last_rpe is not None else 0.0)

    streak = 0
    if len(weekly_df) >= 2:
        vols = weekly_df["Total_Volume_kg"].tolist()
        for i in range(len(vols) - 1, 0, -1):
            if vols[i] > vols[i - 1]:
                streak += 1
            else:
                break

    acwr = 1.0
    if len(weekly_df) >= 2:
        avg_v = float(weekly_df["Total_Volume_kg"].mean())
        curr_v = float(weekly_df["Total_Volume_kg"].iloc[-1])
        acwr = curr_v / avg_v if avg_v > 0 else 1.0

    if active_rpe == 0.0:
        return "neutral", "⚪ 尚未累積疲勞數據", "新增動作並設定 RPE 後，系統將自動評估疲勞狀態與減壓週時機。", active_rpe, streak, acwr

    if active_rpe >= 9.0 or streak >= 3 or acwr >= 1.25:
        return (
            "high",
            f"🔴 高疲勞警戒（RPE {active_rpe:.1f}｜連漲 {streak} 週）",
            "偵測到高強度疲勞累積或連續多週超負荷！建議下週安排「減壓週（Deload）」，將總容量降至 65%～70% 以防過度訓練。",
            active_rpe,
            streak,
            acwr,
        )
    elif active_rpe >= 8.0 or streak >= 2 or acwr >= 1.10:
        return (
            "medium",
            f"🟡 疲勞累積中（RPE {active_rpe:.1f}｜負荷比 {acwr:.2f}）",
            "訓練刺激處於高效增肌區間，請留意睡眠與蛋白質補充；若下週 RPE 持續 ≥ 9.0 建議適度減壓。",
            active_rpe,
            streak,
            acwr,
        )
    else:
        return (
            "low",
            f"🟢 狀態充沛（RPE {active_rpe:.1f}｜負荷比 {acwr:.2f}）",
            "恢復良好、尚有漸進空間！下週可嘗試於主項複合動作微幅增加 +2.5 kg 或每組 +1 次。",
            active_rpe,
            streak,
            acwr,
        )


# ==============================================================================
# 2. 頂部 KPI 卡片 ＋ 🎯 本週漸進超負荷進度條 HTML
# ==============================================================================
def build_kpi_html(records, train_date_str=None):
    wdf = load_weekly_df()
    d_obj, _ = parse_date_safe(train_date_str or today_tw_str())
    cur_ws, cur_wl = get_week_info(d_obj)
    cur_week_short = cur_wl.split(" ")[0]

    today_vol = sum(float(r[8]) for r in records) if records else 0.0
    week_count = len(wdf)
    last_vol = float(wdf["Total_Volume_kg"].iloc[-1]) if week_count > 0 else 0.0
    best_vol = float(wdf["Total_Volume_kg"].max()) if week_count > 0 else 0.0
    avg_vol = float(wdf["Total_Volume_kg"].mean()) if week_count > 0 else 0.0
    last_week_label = str(wdf["Week"].iloc[-1]).split(" ")[0] if week_count > 0 else "尚無紀錄"

    # 計算目前所選週次「已結算容量」與「上一週基準目標（+3% 漸進超負荷）」
    cur_wk_row = wdf[wdf["Week_Start"] == cur_ws]
    cur_wk_saved = float(cur_wk_row["Total_Volume_kg"].iloc[0]) if not cur_wk_row.empty else 0.0
    cur_wk_days = int(cur_wk_row["Train_Days"].iloc[0]) if not cur_wk_row.empty else 0
    cur_wk_projected = cur_wk_saved + today_vol

    prev_wks = wdf[wdf["Week_Start"] < cur_ws]
    if not prev_wks.empty:
        prev_week_vol = float(prev_wks["Total_Volume_kg"].iloc[-1])
        prev_week_lbl = str(prev_wks["Week"].iloc[-1]).split(" ")[0]
        target_vol = round(prev_week_vol * 1.03, 0)
        target_basis = f"以上週 {prev_week_lbl}（{prev_week_vol:,.0f} kg）+3% 設定"
    else:
        target_vol = 10000.0
        target_basis = "首週預設目標（累積建立基準後自動依上週 +3% 調整）"

    saved_pct = min(100.0, (cur_wk_saved / target_vol) * 100.0) if target_vol > 0 else 0.0
    proj_pct = min(100.0, (cur_wk_projected / target_vol) * 100.0) if target_vol > 0 else 0.0
    pending_bar_pct = max(0.0, proj_pct - saved_pct)
    real_pct = (cur_wk_projected / target_vol) * 100.0 if target_vol > 0 else 0.0
    remain_kg = max(0.0, target_vol - cur_wk_projected)
    is_goal_done = cur_wk_saved >= target_vol

    if cur_wk_projected >= target_vol:
        prog_status_txt = f"🏆 已達成漸進超負荷目標（{real_pct:.1f}%）！留意 RPE 控制避免過度疲勞"
        prog_color = "#16a34a"
    else:
        prog_status_txt = f"再累積 {remain_kg:,.0f} kg 即可達成本週 +3% 漸進式超負荷！"
        prog_color = "#2563eb"

    level, _, _, active_rpe, streak, _ = compute_fatigue_status(wdf, records)
    fatigue_color = {"high": "#dc2626", "medium": "#d97706", "low": "#16a34a", "neutral": "#64748b"}[level]
    fatigue_short = {"high": "建議減壓週", "medium": "高效刺激期", "low": "適合超負荷", "neutral": "等待數據"}[level]

    if today_vol > 0:
        sub_today = f"📅 {d_obj.strftime('%Y-%m-%d')}｜結算後本週達 {cur_wk_projected:,.0f} kg"
        today_color = "#16a34a" if cur_wk_projected >= target_vol else "#2563eb"
    else:
        sub_today = f"📅 訓練日：{d_obj.strftime('%Y-%m-%d')}（{cur_week_short}）"
        today_color = "#64748b"

    if week_count >= 2:
        prev_v = float(wdf["Total_Volume_kg"].iloc[-2])
        diff = last_vol - prev_v
        pct = (diff / prev_v) * 100 if prev_v > 0 else 0.0
        wk_sub = f"最新 {last_week_label}（{diff:+.0f} kg / {pct:+.1f}%）"
    elif week_count == 1:
        wk_sub = f"最新 {last_week_label}（首週基準）"
    else:
        wk_sub = "尚無已結算週次"

    rpe_display = f"{active_rpe:.1f} / 10" if active_rpe > 0 else "--"
    pending_note = f" ＋ 本日待結算 {today_vol:,.0f} kg（斜紋區）" if today_vol > 0 else ""

    return f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-title">🔥 本日累積總容量（待結算）</div>
            <div class="kpi-value">{today_vol:,.0f} kg</div>
            <div class="kpi-sub" style="color:{today_color};">{sub_today}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">📅 最新週總容量（共 {week_count} 週）</div>
            <div class="kpi-value">{last_vol:,.0f} kg</div>
            <div class="kpi-sub">{wk_sub}</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">🏆 歷史最高週容量 (PR)</div>
            <div class="kpi-value">{best_vol:,.0f} kg</div>
            <div class="kpi-sub">平均週容量：{avg_vol:,.0f} kg</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-title">⚡ RPE 疲勞與恢復狀態</div>
            <div class="kpi-value" style="color:{fatigue_color};">{rpe_display}</div>
            <div class="kpi-sub" style="color:{fatigue_color};">{fatigue_short}（連漲 {streak} 週）</div>
        </div>
    </div>

    <div class="progress-card">
        <div class="prog-head">
            <div class="prog-title">🎯 本週漸進超負荷進度條（{cur_wl}｜已練 {cur_wk_days} 天）</div>
            <div class="prog-meta" style="color:{prog_color};">
                {cur_wk_projected:,.0f} / {target_vol:,.0f} kg（{real_pct:.1f}%）
            </div>
        </div>
        <div class="prog-track">
            <div class="prog-fill-saved {'done' if is_goal_done else ''}" style="width:{saved_pct:.1f}%;"></div>
            <div class="prog-fill-pending" style="width:{pending_bar_pct:.1f}%;"></div>
        </div>
        <div class="prog-foot">
            <span>已結算：{cur_wk_saved:,.0f} kg{pending_note}（{target_basis}）</span>
            <span style="color:{prog_color};">{prog_status_txt}</span>
        </div>
    </div>
    """


# ==============================================================================
# 3. GitHub 風格「重訓打卡熱力日曆」HTML（近 8 週每日訓練規律與強度）
# ==============================================================================
def build_calendar_heatmap_html(daily_df=None, ref_date_str=None):
    if daily_df is None:
        daily_df = load_daily_df()
    ref_d, _ = parse_date_safe(ref_date_str or today_tw_str())
    this_monday = ref_d - timedelta(days=ref_d.weekday())
    start_monday = this_monday - timedelta(weeks=7)  # 共顯示 8 週（56 天）

    # 依 Date 彙整每日總容量與 RPE
    day_map = {}
    if not daily_df.empty:
        for _, row in daily_df.iterrows():
            ds = str(row["Date"]).strip()
            v = float(row.get("Total_Volume_kg", 0.0) or 0.0)
            rpe = float(row.get("Avg_RPE", 8.0) or 8.0)
            if ds not in day_map:
                day_map[ds] = {"vol": 0.0, "rpe_sum": 0.0, "cnt": 0}
            day_map[ds]["vol"] += v
            day_map[ds]["rpe_sum"] += rpe * max(v, 1.0)
            day_map[ds]["cnt"] += 1

    vols_nonzero = [info["vol"] for info in day_map.values() if info["vol"] > 0]
    max_day_vol = max(vols_nonzero) if vols_nonzero else 5000.0
    total_days_8w = 0
    total_vol_8w = 0.0

    # 計算最近連續有訓練的週數
    active_weeks = 0
    for w_i in range(7, -1, -1):
        wk_m = start_monday + timedelta(weeks=w_i)
        has_train = any((wk_m + timedelta(days=d)).strftime("%Y-%m-%d") in day_map for d in range(7))
        if has_train:
            active_weeks += 1
        elif w_i < 7:
            break

    palette = ["#f1f5f9", "#bbf7d0", "#4ade80", "#22c55e", "#15803d"]
    text_colors = ["#94a3b8", "#166534", "#14532d", "#ffffff", "#ffffff"]

    matrix_items = [
        '<div class="cal-dow-corner">週次區間</div>',
        '<div class="cal-dow-head">星期一</div>',
        '<div class="cal-dow-head">星期二</div>',
        '<div class="cal-dow-head">星期三</div>',
        '<div class="cal-dow-head">星期四</div>',
        '<div class="cal-dow-head">星期五</div>',
        '<div class="cal-dow-head">星期六</div>',
        '<div class="cal-dow-head">星期日</div>',
    ]

    for w_i in range(8):
        wk_m = start_monday + timedelta(weeks=w_i)
        wk_s = wk_m + timedelta(days=6)
        wk_lbl = f"{wk_m.strftime('%m/%d')}~{wk_s.strftime('%m/%d')}"
        matrix_items.append(f'<div class="cal-wk-row-lbl">{wk_lbl}</div>')
        for d_i in range(7):
            cur_d = wk_m + timedelta(days=d_i)
            ds = cur_d.strftime("%Y-%m-%d")
            info = day_map.get(ds)
            if info and info["vol"] > 0:
                total_days_8w += 1
                total_vol_8w += info["vol"]
                ratio = info["vol"] / max_day_vol
                lvl = 1 if ratio < 0.30 else (2 if ratio < 0.60 else (3 if ratio < 0.85 else 4))
                avg_r = info["rpe_sum"] / max(info["vol"], 1.0)
                tip = f"{ds}｜訓練容量 {info['vol']:,.0f} kg｜平均 RPE {avg_r:.1f}"
            else:
                lvl = 0
                tip = f"{ds}｜休息恢復日"
            today_cls = " is-today" if cur_d == ref_d else ""
            day_short = cur_d.strftime("%m/%d")
            matrix_items.append(
                f'<div class="cal-day-cell{today_cls}" title="{html.escape(tip)}" '
                f'style="background:{palette[lvl]}; color:{text_colors[lvl]};">{day_short}</div>'
            )

    avg_day_vol = (total_vol_8w / total_days_8w) if total_days_8w > 0 else 0.0

    return f"""
    <div class="cal-card">
        <div class="cal-header">
            <div class="cal-title">🗓️ 近 8 週重訓打卡熱力日曆（星期一 ～ 星期日）</div>
            <div class="cal-stats">
                <span>累積打卡：<b>{total_days_8w} 天</b></span>
                <span>近期連續打卡週數：<b>{active_weeks} 週</b></span>
                <span>平均單日容量：<b>{avg_day_vol:,.0f} kg</b></span>
            </div>
        </div>
        <div class="cal-table-wrap">
            <div class="cal-matrix">{"".join(matrix_items)}</div>
        </div>
        <div class="cal-legend">
            <span>休息</span>
            <div class="cal-leg-box" style="background:{palette[0]};"></div>
            <div class="cal-leg-box" style="background:{palette[1]};"></div>
            <div class="cal-leg-box" style="background:{palette[2]};"></div>
            <div class="cal-leg-box" style="background:{palette[3]};"></div>
            <div class="cal-leg-box" style="background:{palette[4]};"></div>
            <span>高容量（藍框＝目前所選日期，滑鼠移至日期查看容量與 RPE）</span>
        </div>
    </div>
    """


# ==============================================================================
# 4. 升級版 3D 互動人體肌肉模型
#    - 三視角模式：「🎯 動作聚焦」｜「🔥 全身熱度」｜「🔋 恢復狀態 (48h/72h)」
#    - 新增「✨ 高亮：開 / 🚫 高亮：關」獨立切換鈕，檢視疲勞與恢復度時眼睛更舒適！
# ==============================================================================
def build_3d_anatomy_html(
    records,
    active_muscle=None,
    secondary_muscles=None,
    active_exercise=None,
    default_mode=None,
    ref_date_str=None,
):
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    if records:
        sums = compute_muscle_volumes_from_records(records)
        source_label = "本日即時數據"
    elif not wdf.empty:
        latest = wdf.iloc[-1]
        sums = {m: float(latest[m]) for m in MUSCLE_GROUPS}
        source_label = f"{str(latest['Week']).split(' ')[0]} 累積數據"
    else:
        sums = {m: 0.0 for m in MUSCLE_GROUPS}
        source_label = "尚未輸入動作"

    recovery_map = compute_muscle_recovery(ddf, records, ref_date_str)
    ready_muscles = [short_muscle_name(m) for m in MUSCLE_GROUPS if recovery_map[m]["pct"] >= 90]

    total_vol = sum(sums.values())
    max_vol = max(sums.values()) if total_vol > 0 else 1.0

    sec_clean = []
    if secondary_muscles:
        sec_clean = [m for m in secondary_muscles if m in MUSCLE_GROUPS and m != active_muscle]

    view_mode = default_mode if default_mode in ("focus", "heat", "recovery") else ("focus" if active_muscle else "recovery")
    # 動作聚焦模式預設開高亮；熱度/恢復模式預設關閉高亮閃爍，讓檢視疲勞更舒服！
    default_hl = (view_mode == "focus")

    payload = {
        "volumes": sums,
        "recovery": recovery_map,
        "readyMuscles": ready_muscles,
        "totalVol": total_vol,
        "maxVol": max_vol,
        "activeMuscle": active_muscle or "",
        "secondaryMuscles": sec_clean,
        "activeExercise": active_exercise or "",
        "sourceLabel": source_label,
        "viewMode": view_mode,
        "highlightOn": default_hl,
        "anatomy": MUSCLE_ANATOMY,
        "muscles": MUSCLE_GROUPS,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)

    doc = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft JhengHei", sans-serif; }}
  body {{
    background: radial-gradient(circle at 28% 18%, #162440 0%, #070c18 80%);
    color: #e2e8f0;
    height: 100vh;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .top-bar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: rgba(10, 16, 30, 0.95);
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
    gap: 8px;
    flex-wrap: wrap;
  }}
  .title-wrap {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .title-wrap h3 {{ font-size: 16.5px; font-weight: 800; color: #f8fafc; }}
  .badge {{
    font-size: 12.5px;
    padding: 3px 10px;
    border-radius: 999px;
    background: rgba(56, 189, 248, 0.16);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #7dd3fc;
    font-weight: 700;
  }}
  .ctrl-group {{ display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }}
  .mode-switch {{
    display: inline-flex;
    background: rgba(30, 41, 59, 0.95);
    border-radius: 10px;
    padding: 3px;
    border: 1px solid rgba(148, 163, 184, 0.3);
  }}
  .mode-btn {{
    background: transparent;
    color: #cbd5e1;
    border: none;
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.15s;
  }}
  .mode-btn.on-focus {{ background: linear-gradient(135deg, #eab308, #f59e0b); color: #0f172a; }}
  .mode-btn.on-heat {{ background: linear-gradient(135deg, #ef4444, #f97316); color: #ffffff; }}
  .mode-btn.on-recovery {{ background: linear-gradient(135deg, #16a34a, #10b981); color: #ffffff; }}

  .hl-btn {{
    background: rgba(30, 41, 59, 0.95);
    color: #cbd5e1;
    border: 1px solid rgba(148, 163, 184, 0.35);
    border-radius: 9px;
    padding: 6px 11px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.15s;
  }}
  .hl-btn.on {{
    background: rgba(250, 204, 21, 0.22);
    border-color: #fde047;
    color: #fef08a;
  }}
  .hl-btn.off {{
    background: rgba(51, 65, 85, 0.9);
    border-color: #64748b;
    color: #e2e8f0;
  }}
  .cam-btn {{
    background: rgba(30, 41, 59, 0.92);
    color: #e2e8f0;
    border: 1px solid rgba(148, 163, 184, 0.28);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s ease;
  }}
  .cam-btn:hover, .cam-btn.on {{ background: #2563eb; color: #ffffff; border-color: #60a5fa; }}

  .main-stage {{
    flex: 1;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }}
  .canvas-wrap {{
    position: relative;
    width: 100%;
    height: 415px;
    flex-shrink: 0;
    overflow: hidden;
    cursor: grab;
  }}
  .canvas-wrap:active {{ cursor: grabbing; }}
  #canvas3d {{ width: 100%; height: 100%; display: block; }}
  .hover-tip {{
    position: absolute;
    pointer-events: none;
    background: rgba(10, 16, 30, 0.96);
    border: 1px solid #38bdf8;
    color: #f8fafc;
    padding: 6px 12px;
    border-radius: 10px;
    font-size: 13.5px;
    font-weight: 700;
    box-shadow: 0 6px 18px rgba(0,0,0,0.48);
    display: none;
    z-index: 20;
    white-space: nowrap;
  }}
  .hint-overlay {{
    position: absolute;
    left: 12px;
    bottom: 10px;
    font-size: 12.5px;
    color: #cbd5e1;
    background: rgba(10, 16, 30, 0.86);
    padding: 5px 11px;
    border-radius: 8px;
    border: 1px solid rgba(148, 163, 184, 0.25);
    pointer-events: none;
    font-weight: 600;
  }}
  .legend-bar {{
    position: absolute;
    right: 12px;
    bottom: 10px;
    display: flex;
    align-items: center;
    gap: 9px;
    font-size: 12.5px;
    color: #e2e8f0;
    background: rgba(10, 16, 30, 0.88);
    padding: 5px 11px;
    border-radius: 9px;
    border: 1px solid rgba(148, 163, 184, 0.28);
    font-weight: 600;
  }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; margin-right: 4px; }}
  .dot-p {{ background: #ffe600; box-shadow: 0 0 8px #ffe600; }}
  .dot-s {{ background: #00f5ff; box-shadow: 0 0 8px #00f5ff; }}
  .dot-g {{ background: #22c55e; }}
  .dot-a {{ background: #f59e0b; }}
  .dot-r {{ background: #ef4444; }}
  .grad-strip {{
    width: 60px;
    height: 8px;
    border-radius: 99px;
    background: linear-gradient(90deg, #475569 0%, #38bdf8 35%, #f59e0b 70%, #ef4444 100%);
  }}

  .info-panel {{
    background: rgba(12, 19, 36, 0.92);
    border-top: 1px solid rgba(148, 163, 184, 0.22);
    padding: 12px 15px;
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 8px;
    overflow: hidden;
  }}
  .top-callout {{
    background: linear-gradient(135deg, rgba(234, 179, 8, 0.14), rgba(6, 182, 212, 0.12));
    border: 1px solid rgba(250, 204, 21, 0.45);
    border-radius: 10px;
    padding: 7px 12px;
    font-size: 13px;
    line-height: 1.42;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .top-callout.rec-banner {{
    background: linear-gradient(135deg, rgba(22, 163, 74, 0.17), rgba(16, 185, 129, 0.11));
    border-color: rgba(52, 211, 153, 0.48);
  }}
  .muscle-chips {{
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 6px;
  }}
  .m-chip {{
    background: rgba(30, 41, 59, 0.92);
    border: 1px solid rgba(148, 163, 184, 0.28);
    color: #e2e8f0;
    border-radius: 9px;
    padding: 6px 4px;
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
    text-align: center;
    transition: all 0.15s;
    white-space: nowrap;
  }}
  .m-chip:hover {{ border-color: #38bdf8; color: #fff; }}
  .m-chip.is-primary {{ border-color: #ffe600; color: #fef08a; }}
  .m-chip.is-secondary {{ border-color: #00f5ff; color: #67e8f9; }}
  .m-chip.selected {{
    background: linear-gradient(135deg, #2563eb, #0284c7);
    border-color: #ffffff;
    color: #ffffff;
  }}
  .card-box {{
    background: rgba(30, 41, 59, 0.68);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 13px;
    padding: 11px 14px;
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 8px;
  }}
  .m-title-row {{ display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap; }}
  .m-title-left {{ display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }}
  .m-title {{ font-size: 18px; font-weight: 800; color: #f8fafc; }}
  .role-pill {{ font-size: 11.5px; padding: 2px 9px; border-radius: 999px; font-weight: 800; }}
  .role-p {{ background: #ffe600; color: #0f172a; }}
  .role-s {{ background: #00f5ff; color: #0f172a; }}
  .m-en {{ font-size: 12.2px; color: #38bdf8; font-weight: 600; }}

  .bento-2col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .bento-tile {{
    background: rgba(15, 23, 42, 0.76);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 10px;
    padding: 8px 11px;
  }}
  .rec-top {{ display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; font-weight: 700; margin-bottom: 5px; gap: 4px; flex-wrap: wrap; }}
  .rec-track {{ width: 100%; height: 8px; background: #1e293b; border-radius: 99px; overflow: hidden; }}
  .rec-fill {{ height: 100%; border-radius: 99px; }}
  .rec-sub {{ font-size: 12px; color: #cbd5e1; margin-top: 5px; line-height: 1.4; }}

  .stat-inline {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin-top: 3px; flex-wrap: wrap; }}
  .stat-big {{ font-size: 18px; font-weight: 800; color: #f8fafc; }}
  .stat-badge {{ font-size: 13px; font-weight: 800; }}
  .sec-lbl {{ font-size: 12.5px; font-weight: 800; color: #7dd3fc; margin-bottom: 3px; }}
  .sec-txt {{ font-size: 12.8px; line-height: 1.46; color: #e2e8f0; }}
  .ex-tags {{ display: flex; flex-wrap: wrap; gap: 5px; margin-top: 3px; }}
  .ex-tag {{
    font-size: 12px;
    background: rgba(37, 99, 235, 0.28);
    border: 1px solid rgba(96, 165, 250, 0.45);
    color: #dbeafe;
    padding: 2px 9px;
    border-radius: 999px;
    font-weight: 600;
  }}
  .tip-box {{
    font-size: 12.5px;
    line-height: 1.45;
    color: #fef08a;
    background: rgba(234, 179, 8, 0.11);
    border: 1px solid rgba(250, 204, 21, 0.34);
    border-radius: 10px;
    padding: 8px 11px;
  }}
</style>
</head>
<body>
  <div class="top-bar">
    <div class="title-wrap">
      <h3>🧬 3D 肌群結構模型</h3>
      <span class="badge" id="sourceBadge"></span>
    </div>
    <div class="ctrl-group">
      <div class="mode-switch">
        <button class="mode-btn" id="btnModeFocus">🎯 動作聚焦</button>
        <button class="mode-btn" id="btnModeHeat">🔥 全身熱度</button>
        <button class="mode-btn" id="btnModeRec">🔋 恢復狀態</button>
      </div>
      <button class="hl-btn" id="btnHighlightToggle">✨ 高亮：開</button>
      <button class="cam-btn" id="btnFront">正面</button>
      <button class="cam-btn" id="btnBack">背面</button>
      <button class="cam-btn" id="btnSide">側面</button>
      <button class="cam-btn on" id="btnAuto">🔄</button>
    </div>
  </div>

  <div class="main-stage">
    <div class="canvas-wrap" id="canvasWrap">
      <canvas id="canvas3d"></canvas>
      <div class="hover-tip" id="hoverTip"></div>
      <div class="hint-overlay">🖱️ 拖曳 360°｜滾輪縮放｜點擊肌肉看解說</div>
      <div class="legend-bar" id="legendBar"></div>
    </div>

    <div class="info-panel">
      <div class="top-callout" id="topCallout"></div>
      <div class="muscle-chips" id="muscleChips"></div>
      <div class="card-box" id="infoCard"></div>
    </div>
  </div>

<script>
const DATA = {payload_json};

function loadScript(urls, idx, onReady) {{
  if (idx >= urls.length) {{ onReady(false); return; }}
  const s = document.createElement("script");
  s.src = urls[idx];
  s.onload = () => onReady(true);
  s.onerror = () => loadScript(urls, idx + 1, onReady);
  document.head.appendChild(s);
}}

const secondarySet = new Set(DATA.secondaryMuscles || []);
let viewMode = DATA.viewMode || "focus";
let highlightOn = Boolean(DATA.highlightOn);
let selectedMuscle = DATA.activeMuscle || (
  DATA.totalVol > 0
    ? Object.entries(DATA.volumes).sort((a,b) => b[1]-a[1])[0][0]
    : "胸 (Chest)"
);

document.getElementById("sourceBadge").textContent = DATA.sourceLabel;

function recColorHex(pct) {{
  if (pct >= 90) return 0x22c55e;
  if (pct >= 55) return 0xf59e0b;
  return 0xef4444;
}}
function recColorCss(pct) {{
  if (pct >= 90) return "#22c55e";
  if (pct >= 55) return "#f59e0b";
  return "#ef4444";
}}

function heatColorHex(vol) {{
  if (!vol || vol <= 0) return 0x475569;
  const ratio = Math.min(1, vol / Math.max(DATA.maxVol, 1));
  if (ratio < 0.35) return 0x38bdf8;
  if (ratio < 0.72) return 0xf59e0b;
  return 0xef4444;
}}

function heatLabel(vol) {{
  if (!vol || vol <= 0) return {{ text: "尚未訓練", color: "#94a3b8" }};
  const ratio = Math.min(1, vol / Math.max(DATA.maxVol, 1));
  if (ratio < 0.35) return {{ text: "輕度刺激", color: "#38bdf8" }};
  if (ratio < 0.72) return {{ text: "中度刺激", color: "#fbbf24" }};
  return {{ text: "主力高負荷 🔥", color: "#f87171" }};
}}

function updateCalloutAndControls() {{
  document.getElementById("btnModeFocus").className = "mode-btn" + (viewMode === "focus" ? " on-focus" : "");
  document.getElementById("btnModeHeat").className = "mode-btn" + (viewMode === "heat" ? " on-heat" : "");
  document.getElementById("btnModeRec").className = "mode-btn" + (viewMode === "recovery" ? " on-recovery" : "");

  const hlBtn = document.getElementById("btnHighlightToggle");
  hlBtn.className = "hl-btn " + (highlightOn ? "on" : "off");
  hlBtn.textContent = highlightOn ? "✨ 高亮：開" : "🚫 高亮：關";

  const lb = document.getElementById("legendBar");
  if (viewMode === "recovery") {{
    lb.innerHTML = '<span><i class="dot dot-g"></i>已恢復</span><span><i class="dot dot-a"></i>恢復中</span><span><i class="dot dot-r"></i>疲勞期</span>';
  }} else if (viewMode === "focus" && highlightOn) {{
    lb.innerHTML = '<span><i class="dot dot-p"></i>主導發力</span><span><i class="dot dot-s"></i>協同輔助</span>';
  }} else {{
    lb.innerHTML = '<span>未練</span><div class="grad-strip"></div><span>高容量</span>';
  }}

  const box = document.getElementById("topCallout");
  if (viewMode === "recovery") {{
    box.className = "top-callout rec-banner";
    const readyTxt = (DATA.readyMuscles && DATA.readyMuscles.length > 0)
      ? DATA.readyMuscles.join("、")
      : "目前全身皆在恢復期，建議輕度活動或休息";
    box.innerHTML = `
      <div style="font-weight:800;color:#6ee7b7;margin-bottom:2px;">🔋 48h/72h 肌群恢復狀態總覽</div>
      <div style="color:#d1fae5;">今日最適合開練（≥90%）：<b>${{readyTxt}}</b></div>
    `;
  }} else if (DATA.activeMuscle) {{
    box.className = "top-callout";
    const exLabel = DATA.activeExercise ? `【${{DATA.activeExercise}}】` : "目前動作";
    const secTxt = (DATA.secondaryMuscles && DATA.secondaryMuscles.length > 0)
      ? `<div><span style="color:#00f5ff;font-weight:700;">🩵 協同輔助</span>：${{DATA.secondaryMuscles.join("、")}}</div>`
      : `<div><span style="color:#94a3b8;">單關節孤立動作</span></div>`;
    box.innerHTML = `
      <div style="font-weight:800;color:#fef08a;margin-bottom:2px;">⚡ 動作發力連動：${{exLabel}}</div>
      <div><span style="color:#ffe600;font-weight:700;">🟡 主導發力</span>：${{DATA.activeMuscle}}</div>
      ${{secTxt}}
    `;
  }} else {{
    box.className = "top-callout rec-banner";
    box.innerHTML = `<div style="color:#cbd5e1;">💡 點擊左側 3D 肌肉或下方標籤，立即檢視解剖區域與恢復狀態。</div>`;
  }}
}}

function renderInfoCard(muscleKey) {{
  const info = DATA.anatomy[muscleKey];
  if (!info) return;
  const vol = DATA.volumes[muscleKey] || 0;
  const pct = DATA.totalVol > 0 ? ((vol / DATA.totalVol) * 100).toFixed(1) : "0.0";
  const hl = heatLabel(vol);
  const rec = DATA.recovery[muscleKey] || {{ pct: 100, last_date: "近期未訓練", status: "完全充沛 🟢", advice: "可安排訓練" }};
  const recColor = recColorCss(rec.pct);

  let roleTag = "";
  if (muscleKey === DATA.activeMuscle) {{
    roleTag = '<span class="role-pill role-p">🟡 主導發力</span>';
  }} else if (secondarySet.has(muscleKey)) {{
    roleTag = '<span class="role-pill role-s">🩵 協同發力</span>';
  }}

  document.querySelectorAll(".m-chip").forEach(btn => {{
    const m = btn.dataset.muscle;
    btn.classList.toggle("selected", m === muscleKey);
    btn.classList.toggle("is-primary", m === DATA.activeMuscle);
    btn.classList.toggle("is-secondary", secondarySet.has(m));
  }});

  document.getElementById("infoCard").innerHTML = `
    <div class="m-title-row">
      <div class="m-title-left">
        <div class="m-title">${{muscleKey}}</div>
        <div class="m-en">${{info.en}}（恢復週期：${{info.recovery_hours}}h）</div>
      </div>
      ${{roleTag}}
    </div>

    <div class="bento-2col">
      <div class="bento-tile">
        <div class="rec-top">
          <span style="color:#cbd5e1;">🔋 恢復度（${{rec.last_date}}）</span>
          <span style="color:${{recColor}};">${{rec.pct}}% · ${{rec.status}}</span>
        </div>
        <div class="rec-track">
          <div class="rec-fill" style="width:${{rec.pct}}%; background:${{recColor}};"></div>
        </div>
        <div class="rec-sub">${{rec.advice}}</div>
      </div>

      <div class="bento-tile">
        <div class="sec-lbl">📊 累積刺激容量與熱度佔比</div>
        <div class="stat-inline">
          <span class="stat-big">${{vol.toLocaleString()}} kg</span>
          <span class="stat-badge" style="color:${{hl.color}};">${{pct}}% · ${{hl.text}}</span>
        </div>
        <div class="rec-sub">含複合動作主導 (70%) 與協同 (30%) 刺激分攤</div>
      </div>
    </div>

    <div class="bento-2col">
      <div class="bento-tile">
        <div class="sec-lbl">📍 專門負責解剖區域</div>
        <div class="sec-txt">${{info.regions}}</div>
      </div>
      <div class="bento-tile">
        <div class="sec-lbl">⚙️ 生物力學與發力功能</div>
        <div class="sec-txt">${{info.function}}</div>
      </div>
    </div>

    <div class="bento-2col">
      <div class="bento-tile">
        <div class="sec-lbl">🏋️ 代表性訓練動作</div>
        <div class="ex-tags">${{info.exercises.map(e => `<span class="ex-tag">${{e}}</span>`).join("")}}</div>
      </div>
      <div class="tip-box">💡 <b>教練提示：</b>${{info.tip}}</div>
    </div>
  `;
}}

const chipsBox = document.getElementById("muscleChips");
DATA.muscles.forEach(m => {{
  const btn = document.createElement("button");
  btn.className = "m-chip";
  btn.dataset.muscle = m;
  const rPct = (DATA.recovery[m] || {{ pct: 100 }}).pct;
  const tag = m === DATA.activeMuscle ? "🟡 " : (secondarySet.has(m) ? "🩵 " : "");
  btn.textContent = `${{tag}}${{m.split(" ")[0]}} ${{rPct}}%`;
  btn.onclick = () => selectMuscle(m, true);
  chipsBox.appendChild(btn);
}});

const hasBackInvolvement = (DATA.activeMuscle === "背 (Back)") || secondarySet.has("背 (Back)");
const hasFrontInvolvement = (DATA.activeMuscle && DATA.activeMuscle !== "背 (Back)");
let targetYaw = (DATA.activeMuscle === "背 (Back)") ? Math.PI : (hasBackInvolvement && hasFrontInvolvement ? 0.78 : 0.25);
let targetPitch = 0.08;
let autoRotate = (!DATA.activeMuscle) || (hasBackInvolvement && hasFrontInvolvement);

function selectMuscle(muscleKey, rotateToFace) {{
  selectedMuscle = muscleKey;
  renderInfoCard(muscleKey);
  if (rotateToFace && DATA.anatomy[muscleKey]) {{
    autoRotate = false;
    document.getElementById("btnAuto").classList.remove("on");
    targetYaw = DATA.anatomy[muscleKey].camera === "back" ? Math.PI : 0.25;
    targetPitch = 0.08;
  }}
}}

updateCalloutAndControls();
renderInfoCard(selectedMuscle);
if (!autoRotate) document.getElementById("btnAuto").classList.remove("on");

document.getElementById("btnModeFocus").onclick = () => {{
  viewMode = "focus";
  highlightOn = true;
  updateCalloutAndControls();
}};
document.getElementById("btnModeHeat").onclick = () => {{
  viewMode = "heat";
  highlightOn = false;  // 切換看熱度時自動關閉閃爍高亮，檢視更舒適
  updateCalloutAndControls();
}};
document.getElementById("btnModeRec").onclick = () => {{
  viewMode = "recovery";
  highlightOn = false;  // 切換看恢復疲勞度時自動關閉閃爍高亮，檢視更舒適
  updateCalloutAndControls();
}};
document.getElementById("btnHighlightToggle").onclick = () => {{
  highlightOn = !highlightOn;
  updateCalloutAndControls();
}};

loadScript([
  "https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js",
  "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"
], 0, (ok) => {{
  if (!ok || typeof THREE === "undefined") {{
    document.getElementById("canvasWrap").innerHTML =
      '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#94a3b8;padding:20px;text-align:center;">3D 引擎載入中或網路受限，您仍可點擊右側肌群按鈕檢視解剖與恢復狀態。</div>';
    return;
  }}
  initThreeScene();
}});

function initThreeScene() {{
  const wrap = document.getElementById("canvasWrap");
  const canvas = document.getElementById("canvas3d");
  const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, alpha: true }});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
  let camRadius = 5.6;
  let userZoomOffset = 0.0;
  let currentYaw = targetYaw;
  let currentPitch = targetPitch;

  scene.add(new THREE.AmbientLight(0xdbeafe, 0.62));
  const keyLight = new THREE.DirectionalLight(0xffffff, 1.05);
  keyLight.position.set(3.5, 5.5, 4.5);
  scene.add(keyLight);
  const backRim = new THREE.DirectionalLight(0x38bdf8, 0.80);
  backRim.position.set(-3.5, 3.0, -4.5);
  scene.add(backRim);
  const fillLight = new THREE.DirectionalLight(0x93c5fd, 0.42);
  fillLight.position.set(-4.0, -1.5, 3.0);
  scene.add(fillLight);

  const ringGeo = new THREE.RingGeometry(0.95, 1.03, 64);
  const ringMat = new THREE.MeshBasicMaterial({{ color: 0x38bdf8, side: THREE.DoubleSide, transparent: true, opacity: 0.42 }});
  const ring = new THREE.Mesh(ringGeo, ringMat);
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = -1.62;
  scene.add(ring);

  const grid = new THREE.PolarGridHelper(1.25, 12, 4, 48, 0x1e3a5f, 0x162033);
  grid.position.y = -1.63;
  scene.add(grid);

  const bodyGroup = new THREE.Group();
  scene.add(bodyGroup);

  const baseMat = new THREE.MeshPhysicalMaterial({{
    color: 0x162033,
    roughness: 0.5,
    metalness: 0.25,
    transparent: true,
    opacity: 0.66,
  }});

  function addBasePart(geo, pos, scale, rot) {{
    const m = new THREE.Mesh(geo, baseMat);
    m.position.set(...pos);
    if (scale) m.scale.set(...scale);
    if (rot) m.rotation.set(...rot);
    bodyGroup.add(m);
  }}

  const sphere = new THREE.SphereGeometry(1, 24, 18);
  const cyl = new THREE.CylinderGeometry(1, 1, 1, 20);

  addBasePart(sphere, [0, 1.48, 0.02], [0.165, 0.205, 0.185]);
  addBasePart(cyl, [0, 1.24, 0], [0.072, 0.22, 0.072]);
  addBasePart(sphere, [0, 0.86, 0], [0.265, 0.295, 0.15]);
  addBasePart(cyl, [0, 0.44, 0], [0.19, 0.50, 0.13]);
  addBasePart(sphere, [0, 0.04, 0], [0.23, 0.165, 0.15]);
  [-1, 1].forEach(s => {{
    addBasePart(sphere, [s * 0.47, 0.54, 0.0], [0.056, 0.058, 0.056]);
    addBasePart(sphere, [s * 0.54, 0.11, 0.04], [0.045, 0.095, 0.032], [0, 0, s * 0.08]);
    addBasePart(sphere, [s * 0.185, -0.84, 0.02], [0.072, 0.075, 0.075]);
    addBasePart(cyl, [s * 0.19, -1.19, 0.015], [0.058, 0.62, 0.062]);
    addBasePart(sphere, [s * 0.195, -1.55, 0.08], [0.068, 0.05, 0.135]);
  }});

  const muscleMeshes = [];
  const muscleGroupsMap = {{}};
  const muscleMaterials = {{}};
  const auraMaterials = {{}};

  DATA.muscles.forEach(mKey => {{
    muscleGroupsMap[mKey] = [];
    const baseHex = heatColorHex(DATA.volumes[mKey] || 0);
    muscleMaterials[mKey] = new THREE.MeshPhysicalMaterial({{
      color: baseHex,
      emissive: baseHex,
      emissiveIntensity: 0.14,
      roughness: 0.30,
      metalness: 0.12,
      clearcoat: 0.35,
      transparent: true,
      opacity: 1.0,
    }});
    auraMaterials[mKey] = new THREE.MeshBasicMaterial({{
      color: 0xffe600,
      transparent: true,
      opacity: 0.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      side: THREE.FrontSide,
    }});
  }});

  function addMuscle(mKey, pos, scale, rot = [0, 0, 0]) {{
    const mesh = new THREE.Mesh(sphere, muscleMaterials[mKey]);
    mesh.position.set(...pos);
    mesh.scale.set(...scale);
    mesh.rotation.set(...rot);
    mesh.userData = {{ muscleKey: mKey, baseScale: [...scale] }};
    bodyGroup.add(mesh);
    muscleMeshes.push(mesh);

    const aura = new THREE.Mesh(sphere, auraMaterials[mKey]);
    aura.position.set(...pos);
    aura.scale.set(scale[0] * 1.15, scale[1] * 1.15, scale[2] * 1.15);
    aura.rotation.set(...rot);
    aura.visible = false;
    bodyGroup.add(aura);

    muscleGroupsMap[mKey].push({{ mesh, aura, baseScale: [...scale] }});
  }}

  [-1, 1].forEach(s => {{
    addMuscle("胸 (Chest)", [s * 0.155, 0.90, 0.138], [0.155, 0.125, 0.082], [0.08, -s * 0.22, -s * 0.08]);
    addMuscle("胸 (Chest)", [s * 0.135, 1.01, 0.122], [0.125, 0.062, 0.062], [0.12, -s * 0.18, -s * 0.18]);
  }});

  addMuscle("背 (Back)", [0, 0.94, -0.145], [0.165, 0.185, 0.072], [0, 0, 0]);
  [-1, 1].forEach(s => {{
    addMuscle("背 (Back)", [s * 0.135, 1.13, -0.055], [0.145, 0.082, 0.075], [0.1, s * 0.15, -s * 0.42]);
    addMuscle("背 (Back)", [s * 0.205, 0.72, -0.105], [0.145, 0.255, 0.092], [0.05, s * 0.38, s * 0.20]);
    addMuscle("背 (Back)", [s * 0.075, 0.36, -0.125], [0.068, 0.215, 0.060], [0, 0, 0]);
  }});

  [-1, 1].forEach(s => {{
    addMuscle("肩 (Shoulders)", [s * 0.345, 1.01, 0.065], [0.088, 0.112, 0.088], [0, 0, -s * 0.15]);
    addMuscle("肩 (Shoulders)", [s * 0.385, 1.00, 0.0], [0.098, 0.128, 0.098], [0, 0, -s * 0.18]);
    addMuscle("肩 (Shoulders)", [s * 0.345, 1.01, -0.065], [0.088, 0.112, 0.088], [0, 0, -s * 0.15]);
  }});

  [-1, 1].forEach(s => {{
    addMuscle("手臂 (Arms)", [s * 0.435, 0.72, 0.042], [0.072, 0.185, 0.074], [0, 0, s * 0.10]);
    addMuscle("手臂 (Arms)", [s * 0.435, 0.73, -0.046], [0.075, 0.195, 0.076], [0, 0, s * 0.10]);
    addMuscle("手臂 (Arms)", [s * 0.495, 0.36, 0.018], [0.060, 0.205, 0.062], [-0.08, 0, s * 0.12]);
  }});

  [-1, 1].forEach(s => {{
    addMuscle("核心 (Core)", [s * 0.062, 0.64, 0.145], [0.058, 0.072, 0.045]);
    addMuscle("核心 (Core)", [s * 0.058, 0.48, 0.148], [0.056, 0.072, 0.045]);
    addMuscle("核心 (Core)", [s * 0.052, 0.31, 0.142], [0.054, 0.088, 0.044]);
    addMuscle("核心 (Core)", [s * 0.198, 0.45, 0.052], [0.070, 0.185, 0.092], [0, -s * 0.35, 0]);
  }});

  [-1, 1].forEach(s => {{
    addMuscle("腿 (Legs)", [s * 0.21, -0.44, 0.058], [0.098, 0.34, 0.110], [0, 0, s * 0.04]);
    addMuscle("腿 (Legs)", [s * 0.125, -0.46, 0.065], [0.082, 0.30, 0.100], [0, 0, -s * 0.03]);
    addMuscle("腿 (Legs)", [s * 0.145, -0.06, -0.125], [0.132, 0.160, 0.110], [0, 0, 0]);
    addMuscle("腿 (Legs)", [s * 0.175, -0.46, -0.068], [0.100, 0.32, 0.100], [0, 0, s * 0.02]);
    addMuscle("腿 (Legs)", [s * 0.192, -1.11, -0.055], [0.078, 0.24, 0.082], [0, 0, 0]);
  }});

  const raycaster = new THREE.Raycaster();
  const mouse = new THREE.Vector2();
  const hoverTip = document.getElementById("hoverTip");
  let isDragging = false;
  let movedDist = 0;
  let prevX = 0, prevY = 0;
  let hoveredMuscle = null;

  function pickMuscle(clientX, clientY) {{
    const rect = canvas.getBoundingClientRect();
    mouse.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    mouse.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(mouse, camera);
    const hits = raycaster.intersectObjects(muscleMeshes, false);
    return hits.length > 0 ? hits[0].object.userData.muscleKey : null;
  }}

  canvas.addEventListener("pointerdown", e => {{
    isDragging = true;
    movedDist = 0;
    prevX = e.clientX;
    prevY = e.clientY;
  }});

  window.addEventListener("pointermove", e => {{
    const rect = canvas.getBoundingClientRect();
    if (isDragging) {{
      const dx = e.clientX - prevX;
      const dy = e.clientY - prevY;
      movedDist += Math.hypot(dx, dy);
      prevX = e.clientX;
      prevY = e.clientY;
      targetYaw -= dx * 0.011;
      targetPitch = Math.max(-0.55, Math.min(0.65, targetPitch + dy * 0.009));
      autoRotate = false;
      document.getElementById("btnAuto").classList.remove("on");
      hoverTip.style.display = "none";
      return;
    }}
    if (e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom) {{
      const hit = pickMuscle(e.clientX, e.clientY);
      hoveredMuscle = hit;
      if (hit) {{
        canvas.style.cursor = "pointer";
        const vol = DATA.volumes[hit] || 0;
        const rPct = (DATA.recovery[hit] || {{ pct: 100 }}).pct;
        hoverTip.style.display = "block";
        hoverTip.style.left = Math.min(rect.width - 185, e.clientX - rect.left + 14) + "px";
        hoverTip.style.top = Math.max(8, e.clientY - rect.top - 14) + "px";
        hoverTip.textContent = viewMode === "recovery"
          ? `${{hit}}｜恢復 ${{rPct}}%`
          : `${{hit}}｜${{vol.toLocaleString()}} kg`;
      }} else {{
        canvas.style.cursor = "grab";
        hoverTip.style.display = "none";
      }}
    }} else {{
      hoveredMuscle = null;
      hoverTip.style.display = "none";
    }}
  }});

  window.addEventListener("pointerup", e => {{
    if (isDragging && movedDist < 6) {{
      const hit = pickMuscle(e.clientX, e.clientY);
      if (hit) selectMuscle(hit, false);
    }}
    isDragging = false;
  }});

  canvas.addEventListener("wheel", e => {{
    e.preventDefault();
    userZoomOffset = Math.max(-2.0, Math.min(2.6, userZoomOffset + e.deltaY * 0.003));
    updateAutoCamera();
  }}, {{ passive: false }});

  document.getElementById("btnFront").onclick = () => {{
    autoRotate = false; document.getElementById("btnAuto").classList.remove("on");
    targetYaw = 0.0; targetPitch = 0.08;
  }};
  document.getElementById("btnBack").onclick = () => {{
    autoRotate = false; document.getElementById("btnAuto").classList.remove("on");
    targetYaw = Math.PI; targetPitch = 0.08;
  }};
  document.getElementById("btnSide").onclick = () => {{
    autoRotate = false; document.getElementById("btnAuto").classList.remove("on");
    targetYaw = Math.PI / 2; targetPitch = 0.08;
  }};
  document.getElementById("btnAuto").onclick = () => {{
    autoRotate = !autoRotate;
    document.getElementById("btnAuto").classList.toggle("on", autoRotate);
  }};

  function updateAutoCamera() {{
    const w = wrap.clientWidth || 720;
    const h = wrap.clientHeight || 415;
    const aspect = w / h;
    // 依視窗長寬比自動計算最佳攝影機距離，頭頂與底座皆完整置中不裁切！
    const halfFovRad = (camera.fov * Math.PI / 180) / 2;
    const tanHalf = Math.tan(halfFovRad);
    const distY = 2.02 / tanHalf;
    const distX = 0.96 / (tanHalf * Math.max(aspect, 0.5));
    const baseAuto = Math.max(distY, distX);
    camRadius = Math.max(3.6, Math.min(9.5, baseAuto + userZoomOffset));
  }}

  function resize() {{
    const w = wrap.clientWidth || 720;
    const h = wrap.clientHeight || 415;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    updateAutoCamera();
  }}
  resize();
  window.addEventListener("resize", resize);

  const clock = new THREE.Clock();
  function animate() {{
    requestAnimationFrame(animate);
    const t = clock.getElapsedTime();
    if (autoRotate) targetYaw += 0.0045;

    currentYaw += (targetYaw - currentYaw) * 0.1;
    currentPitch += (targetPitch - currentPitch) * 0.1;

    camera.position.x = camRadius * Math.sin(currentYaw) * Math.cos(currentPitch);
    camera.position.y = 0.06 + camRadius * Math.sin(currentPitch);
    camera.position.z = camRadius * Math.cos(currentYaw) * Math.cos(currentPitch);
    camera.lookAt(0, 0.04, 0);

    const wave = 0.5 + 0.5 * Math.sin(t * 5.0);

    DATA.muscles.forEach(mKey => {{
      const mat = muscleMaterials[mKey];
      const auraMat = auraMaterials[mKey];
      const items = muscleGroupsMap[mKey];
      const vol = DATA.volumes[mKey] || 0;
      const recPct = (DATA.recovery[mKey] || {{ pct: 100 }}).pct;
      const baseDisplayHex = (viewMode === "recovery") ? recColorHex(recPct) : heatColorHex(vol);

      const isPrimary = (mKey === DATA.activeMuscle);
      const isSecondary = secondarySet.has(mKey);
      const isClicked = (mKey === selectedMuscle);
      const isHovered = (mKey === hoveredMuscle);

      let showAura = false;
      let scaleBoost = 1.0;

      if (!highlightOn) {{
        // 🚫 高亮關閉：平靜、柔和、無閃爍，最適合專心檢視全身疲勞與恢復度！
        mat.color.setHex(baseDisplayHex);
        mat.emissive.setHex(baseDisplayHex);
        mat.emissiveIntensity = isHovered ? 0.34 : (isClicked ? 0.24 : 0.12);
        mat.opacity = 0.96;
      }} else if (viewMode === "focus") {{
        // 🎯 動作聚焦＋高亮開啟：聚光燈壓暗無關肌群，主導金＋協同青極致鮮明
        if (isPrimary) {{
          mat.color.setHex(0xfff04d);
          mat.emissive.setHex(0xffb700);
          mat.emissiveIntensity = 0.70 + 0.44 * wave;
          mat.opacity = 1.0;
          auraMat.color.setHex(0xffe600);
          auraMat.opacity = 0.24 + 0.34 * wave;
          showAura = true;
          scaleBoost = 1.02 + 0.055 * wave;
        }} else if (isSecondary) {{
          mat.color.setHex(0x22f5ff);
          mat.emissive.setHex(0x00c8ff);
          mat.emissiveIntensity = 0.54 + 0.34 * wave;
          mat.opacity = 1.0;
          auraMat.color.setHex(0x00f5ff);
          auraMat.opacity = 0.18 + 0.24 * wave;
          showAura = true;
          scaleBoost = 1.01 + 0.038 * wave;
        }} else if (isClicked) {{
          mat.color.setHex(0xe0f2fe);
          mat.emissive.setHex(0x38bdf8);
          mat.emissiveIntensity = 0.56 + 0.30 * wave;
          mat.opacity = 0.98;
          auraMat.color.setHex(0x7dd3fc);
          auraMat.opacity = 0.20 + 0.24 * wave;
          showAura = true;
          scaleBoost = 1.02 + 0.035 * wave;
        }} else if (isHovered) {{
          mat.color.setHex(0x94a3b8);
          mat.emissive.setHex(0x38bdf8);
          mat.emissiveIntensity = 0.30;
          mat.opacity = 0.65;
        }} else {{
          mat.color.setHex(0x1e293b);
          mat.emissive.setHex(0x0f172a);
          mat.emissiveIntensity = 0.02;
          mat.opacity = 0.26;
        }}
      }} else {{
        // 🔥 熱度 / 🔋 恢復模式 ＋ 手動開啟高亮：保留原色彩並加上白色外層光暈外框
        mat.color.setHex(baseDisplayHex);
        mat.emissive.setHex(baseDisplayHex);
        mat.emissiveIntensity = 0.18;
        mat.opacity = 0.96;

        if (isPrimary || isClicked) {{
          auraMat.color.setHex(0xffffff);
          auraMat.opacity = 0.24 + 0.32 * wave;
          showAura = true;
          scaleBoost = 1.02 + 0.05 * wave;
        }} else if (isSecondary) {{
          auraMat.color.setHex(0x00f5ff);
          auraMat.opacity = 0.18 + 0.22 * wave;
          showAura = true;
          scaleBoost = 1.01 + 0.03 * wave;
        }}
      }}

      items.forEach(({{ mesh, aura, baseScale }}) => {{
        mesh.scale.set(baseScale[0] * scaleBoost, baseScale[1] * scaleBoost, baseScale[2] * scaleBoost);
        aura.visible = showAura;
        if (showAura) {{
          const ab = scaleBoost * 1.15;
          aura.scale.set(baseScale[0] * ab, baseScale[1] * ab, baseScale[2] * ab);
        }}
      }});
    }});

    renderer.render(scene, camera);
  }}
  animate();
}}
</script>
</body>
</html>"""

    escaped = html.escape(doc, quote=True)
    return (
        f'<iframe srcdoc="{escaped}" scrolling="no" '
        f'style="width:100%; height:940px; border:none; border-radius:16px; overflow:hidden; '
        f'box-shadow:0 8px 24px rgba(15,23,42,0.16); background:#070c18;" '
        f'sandbox="allow-scripts allow-same-origin"></iframe>'
    )


# ==============================================================================
# 5. Plotly 跨週雙軸趨勢圖與六大肌群雷達／佔比圖
# ==============================================================================
def plot_trend():
    wdf = load_weekly_df()
    fig = go.Figure()

    if wdf.empty:
        fig.add_annotation(
            text="尚無跨週趨勢資料<br>請於「今日訓練」結算本日，或點擊「🚀 載入 4 週歷程」",
            xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#64748b"),
        )
        fig.update_layout(
            title="📈 跨週總訓練容量 × RPE 疲勞趨勢（依日期自動分週彙整）",
            template="plotly_white",
            height=395,
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
        )
        return fig

    avg_vol = wdf["Total_Volume_kg"].mean()
    fig.add_trace(go.Scatter(
        x=wdf["Week"],
        y=wdf["Total_Volume_kg"],
        mode="lines+markers+text",
        name="週總訓練容量 (kg)",
        text=[f"{v:,.0f} kg<br>({d}天)" for v, d in zip(wdf["Total_Volume_kg"], wdf["Train_Days"])],
        textposition="top center",
        line=dict(color="#2563eb", width=3.5, shape="spline"),
        marker=dict(size=10, color="#1d4ed8", line=dict(width=2, color="white")),
        fill="tozeroy",
        fillcolor="rgba(37, 99, 235, 0.12)",
        hovertemplate="<b>%{x}</b><br>週總容量：%{y:,.1f} kg<extra></extra>",
        yaxis="y1",
    ))

    fig.add_trace(go.Scatter(
        x=wdf["Week"],
        y=wdf["Avg_RPE"],
        mode="lines+markers",
        name="週平均 RPE 疲勞度",
        line=dict(color="#ef4444", width=2.8, dash="dot"),
        marker=dict(size=9, symbol="diamond", color="#dc2626"),
        hovertemplate="<b>%{x}</b><br>平均 RPE：%{y:.1f} / 10<extra></extra>",
        yaxis="y2",
    ))

    fig.add_hline(
        y=avg_vol,
        line_dash="dash",
        line_color="#94a3b8",
        annotation_text=f"平均週容量 {avg_vol:,.0f} kg",
        annotation_position="bottom right",
    )

    ymin = max(0, wdf["Total_Volume_kg"].min() * 0.72)
    ymax = max(100, wdf["Total_Volume_kg"].max() * 1.28)
    fig.update_layout(
        title="📈 跨週總訓練容量 × RPE 疲勞雙軸趨勢圖",
        xaxis_title="時間週次（週一～週日）",
        yaxis=dict(title="週總容量 (kg)", range=[ymin, ymax], side="left"),
        yaxis2=dict(title="平均 RPE (5–10)", range=[5.0, 10.5], overlaying="y", side="right", showgrid=False),
        template="plotly_white",
        height=395,
        margin=dict(l=45, r=45, t=52, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def plot_muscle_radar(records):
    fig = go.Figure()
    if records:
        sums = compute_muscle_volumes_from_records(records)
        title = "🕸️ 本日六大肌群平衡雷達圖（含協同）"
    else:
        wdf = load_weekly_df()
        if wdf.empty:
            fig.add_annotation(
                text="尚無肌群數據<br>新增動作或載入歷程後即時繪製",
                xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
                font=dict(size=13, color="#64748b"),
            )
            fig.update_layout(title="🕸️ 六大肌群平衡雷達圖", template="plotly_white", height=345, xaxis=dict(visible=False), yaxis=dict(visible=False))
            return fig
        latest = wdf.iloc[-1]
        sums = {m: float(latest[m]) for m in MUSCLE_GROUPS}
        title = f"🕸️ {str(latest['Week']).split(' ')[0]} 六大肌群平衡雷達圖"

    labels = [m.split(" ")[0] for m in MUSCLE_GROUPS]
    vals = [sums[m] for m in MUSCLE_GROUPS]
    fig.add_trace(go.Scatterpolar(
        r=vals + [vals[0]],
        theta=labels + [labels[0]],
        fill="toself",
        fillcolor="rgba(37, 99, 235, 0.22)",
        line=dict(color="#2563eb", width=2.5),
        marker=dict(size=7, color="#1d4ed8"),
        hovertemplate="<b>%{theta}</b>：%{r:,.0f} kg<extra></extra>",
    ))
    fig.update_layout(
        title=title,
        template="plotly_white",
        height=345,
        margin=dict(l=35, r=35, t=50, b=22),
        polar=dict(radialaxis=dict(visible=True, rangemode="tozero")),
        showlegend=False,
    )
    return fig


def plot_muscle_breakdown(records):
    fig = go.Figure()
    if records:
        sums = compute_muscle_volumes_from_records(records)
        title = "🎯 本日各肌群刺激佔比（含協同分攤）"
    else:
        wdf = load_weekly_df()
        if wdf.empty:
            fig.add_annotation(
                text="尚無肌群數據<br>新增動作後將即時顯示佔比",
                xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
                font=dict(size=13, color="#64748b"),
            )
            fig.update_layout(title="🎯 各肌群刺激佔比", template="plotly_white", height=345, xaxis=dict(visible=False), yaxis=dict(visible=False))
            return fig
        latest = wdf.iloc[-1]
        sums = {m: float(latest[m]) for m in MUSCLE_GROUPS}
        title = f"🎯 {str(latest['Week']).split(' ')[0]} 各肌群刺激佔比"

    labels = [k for k, v in sums.items() if v > 0]
    values = [v for v in sums.values() if v > 0]
    if not values:
        labels, values = ["尚無資料"], [1]

    fig.add_trace(go.Pie(
        labels=labels,
        values=values,
        hole=0.52,
        textinfo="label+percent",
        hovertemplate="<b>%{label}</b><br>容量：%{value:,.1f} kg (%{percent})<extra></extra>",
    ))
    fig.update_layout(
        title=title,
        template="plotly_white",
        height=345,
        margin=dict(l=20, r=20, t=50, b=20),
        showlegend=False,
    )
    return fig


# ==============================================================================
# 6. 複合動作辨識、日期切換、本日結算與跨週同步事件
# ==============================================================================
COMPOUND_RULES = [
    (["臥推", "伏地挺身", "胸推", "bench", "pushup"], "胸 (Chest)", ["肩 (Shoulders)", "手臂 (Arms)"]),
    (["撐體", "dip"], "胸 (Chest)", ["手臂 (Arms)", "肩 (Shoulders)"]),
    (["硬舉", "deadlift", "rdl"], "腿 (Legs)", ["背 (Back)", "核心 (Core)"]),
    (["深蹲", "squat"], "腿 (Legs)", ["核心 (Core)", "背 (Back)"]),
    (["划船", "引體", "row", "pullup", "chin"], "背 (Back)", ["手臂 (Arms)", "核心 (Core)"]),
    (["下拉", "lat pull"], "背 (Back)", ["手臂 (Arms)"]),
    (["肩推", "過頭推", "軍式推舉", "ohp", "overhead"], "肩 (Shoulders)", ["手臂 (Arms)", "核心 (Core)"]),
    (["飛鳥", "夾胸", "胸", "chest", "pec"], "胸 (Chest)", []),
    (["背", "面拉", "臉拉", "back"], "背 (Back)", []),
    (["腿", "臀", "分腿蹲", "腿推", "腿伸", "腿勾", "小腿", "leg", "lunge", "glute"], "腿 (Legs)", []),
    (["側平舉", "前平舉", "肩", "shoulder", "delt"], "肩 (Shoulders)", []),
    (["二頭", "三頭", "彎舉", "下壓", "手", "bicep", "tricep", "curl", "arm"], "手臂 (Arms)", []),
    (["舉腿", "捲腹", "棒式", "核心", "腹", "core", "ab", "plank"], "核心 (Core)", []),
]


def infer_muscles_from_text(text):
    if not text or not text.strip():
        return None, []
    t = text.strip()
    if t in QUICK_EXERCISES:
        cfg = QUICK_EXERCISES[t]
        return cfg["primary"], list(cfg["secondary"])
    low = t.lower()
    for kws, prim, secs in COMPOUND_RULES:
        if any(k in low for k in kws):
            return prim, list(secs)
    return None, []


def on_date_change(date_str, records, prim, secs, ex_name):
    d_obj, ok = parse_date_safe(date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    notice, _ = check_week_rollover_notice(wdf, d_fmt)
    if not ok:
        notice = f"⚠️ 請用 YYYY-MM-DD 格式（暫以 {d_fmt} 計算）｜{notice}"
    return (
        notice,
        build_kpi_html(records, d_fmt),
        build_3d_anatomy_html(records, active_muscle=prim, secondary_muscles=secs, active_exercise=(ex_name or "").strip(), ref_date_str=d_fmt),
        build_calendar_heatmap_html(ddf, d_fmt),
    )


def shift_train_date(date_str, delta_days, records, prim, secs, ex_name):
    if delta_days == 0:
        new_d = now_tw().date()
    else:
        base_d, _ = parse_date_safe(date_str)
        new_d = base_d + timedelta(days=delta_days)
    new_str = new_d.strftime("%Y-%m-%d")
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    notice, _ = check_week_rollover_notice(wdf, new_str)
    return (
        new_str,
        notice,
        build_kpi_html(records, new_str),
        build_3d_anatomy_html(records, active_muscle=prim, secondary_muscles=secs, active_exercise=(ex_name or "").strip(), ref_date_str=new_str),
        build_calendar_heatmap_html(ddf, new_str),
    )


def on_quick_select(quick_name, train_date_str, records):
    if not quick_name or quick_name not in QUICK_EXERCISES:
        return (gr.update(),) * 8
    cfg = QUICK_EXERCISES[quick_name]
    prim = cfg["primary"]
    secs = list(cfg["secondary"])
    sig = f"{prim}|{'|'.join(sorted(secs))}"
    return (
        quick_name,
        prim,
        secs,
        cfg["w"],
        cfg["r"],
        cfg["s"],
        sig,
        build_3d_anatomy_html(records, active_muscle=prim, secondary_muscles=secs, active_exercise=quick_name, default_mode="focus", ref_date_str=train_date_str),
    )


def on_exercise_type(ex_text, last_sig, train_date_str, records):
    prim, secs = infer_muscles_from_text(ex_text)
    if prim:
        sig = f"{prim}|{'|'.join(sorted(secs))}"
        if sig != last_sig:
            return (
                prim,
                secs,
                sig,
                build_3d_anatomy_html(records, active_muscle=prim, secondary_muscles=secs, active_exercise=ex_text.strip(), default_mode="focus", ref_date_str=train_date_str),
            )
    return gr.update(), gr.update(), last_sig, gr.update()


def on_muscle_manual_change(prim, secs, ex_name, train_date_str, records):
    secs_clean = [m for m in (secs or []) if m != prim]
    sig = f"{prim}|{'|'.join(sorted(secs_clean))}"
    return (
        secs_clean,
        sig,
        build_3d_anatomy_html(records, active_muscle=prim, secondary_muscles=secs_clean, active_exercise=(ex_name or "").strip(), default_mode="focus", ref_date_str=train_date_str),
    )


def add_exercise(train_date_str, exercise, primary, secondary, weight, reps, sets, rpe, records):
    sec_clean = [m for m in (secondary or []) if m != primary]
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    if not exercise or not exercise.strip():
        return (
            "⚠️ 請輸入訓練動作名稱！",
            records_to_df(records),
            records,
            build_kpi_html(records, d_fmt),
            build_3d_anatomy_html(records, active_muscle=primary, secondary_muscles=sec_clean, default_mode="focus", ref_date_str=d_fmt),
            plot_muscle_breakdown(records),
            plot_muscle_radar(records),
        )
    if weight is None or reps is None or sets is None or weight <= 0 or reps <= 0 or sets <= 0:
        return (
            "⚠️ 重量、次數與組數必須大於 0！",
            records_to_df(records),
            records,
            build_kpi_html(records, d_fmt),
            build_3d_anatomy_html(records, active_muscle=primary, secondary_muscles=sec_clean, default_mode="focus", ref_date_str=d_fmt),
            plot_muscle_breakdown(records),
            plot_muscle_radar(records),
        )

    w, r, s, rpe_val = float(weight), int(reps), int(sets), float(rpe)
    vol = round(w * r * s, 1)
    est_1rm = round(w if r == 1 else w * (1 + r / 30.0), 1)
    ex_clean = exercise.strip()
    sec_label = format_secondary_label(sec_clean)
    ts = f"{d_fmt} {now_time_str()}"

    records = records + [[ts, ex_clean, primary, sec_label, w, r, s, rpe_val, vol, est_1rm]]
    today_sum = sum(float(row[8]) for row in records)
    avg_rpe = sum(float(row[7]) for row in records) / len(records)
    syn_txt = f"＋協同({sec_label})" if sec_clean else "（孤立動作）"
    msg = (
        f"✔️ [{ts}] 已加入【{ex_clean}】主導：{short_muscle_name(primary)}{syn_txt}｜小計 {vol:,.1f} kg｜"
        f"預估 1RM {est_1rm} kg｜RPE {rpe_val:.1f}｜本日累積：{today_sum:,.1f} kg（平均 RPE {avg_rpe:.1f}）"
    )
    return (
        msg,
        records_to_df(records),
        records,
        build_kpi_html(records, d_fmt),
        build_3d_anatomy_html(records, active_muscle=primary, secondary_muscles=sec_clean, active_exercise=ex_clean, default_mode="focus", ref_date_str=d_fmt),
        plot_muscle_breakdown(records),
        plot_muscle_radar(records),
    )


def load_sample_workout(train_date_str):
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    base_t = now_tw()
    sample = [
        [(base_t - timedelta(minutes=24)).strftime(f"{d_fmt} %H:%M:%S"), "平板槓鈴臥推", "胸 (Chest)", "肩、手臂", 72.5, 8, 4, 8.5, 2320.0, 91.8],
        [(base_t - timedelta(minutes=16)).strftime(f"{d_fmt} %H:%M:%S"), "傳統硬舉", "腿 (Legs)", "背、核心", 100.0, 5, 4, 8.5, 2000.0, 116.7],
        [(base_t - timedelta(minutes=8)).strftime(f"{d_fmt} %H:%M:%S"), "槓鈴划船", "背 (Back)", "手臂、核心", 62.5, 10, 4, 8.0, 2500.0, 83.3],
        [base_t.strftime(f"{d_fmt} %H:%M:%S"), "啞鈴肩推", "肩 (Shoulders)", "手臂、核心", 18.0, 10, 4, 8.0, 720.0, 24.0],
    ]
    today_sum = sum(float(r[8]) for r in sample)
    msg = f"📋 已載入 {d_fmt} 複合動作範例課表（4 項動作，累積容量 {today_sum:,.1f} kg），可切換 3D「恢復狀態／全身熱度」或關閉高亮舒適檢視！"
    return (
        msg,
        records_to_df(sample),
        sample,
        build_kpi_html(sample, d_fmt),
        build_3d_anatomy_html(
            sample,
            active_muscle="胸 (Chest)",
            secondary_muscles=["肩 (Shoulders)", "手臂 (Arms)"],
            active_exercise="平板槓鈴臥推",
            default_mode="heat",
            ref_date_str=d_fmt,
        ),
        plot_muscle_breakdown(sample),
        plot_muscle_radar(sample),
    )


def load_demo_history(train_date_str):
    """生成近 4 週真實日期訓練歷程（刻意讓腿/核心已恢復 100%、胸/背剛練完處於恢復期，讓 3D 恢復視角層次超明顯！）"""
    ref_d, _ = parse_date_safe(train_date_str or today_tw_str())
    this_monday = ref_d - timedelta(days=ref_d.weekday())

    weekly_templates = [
        (3, [
            (0, 3400.0, 7.5, {"胸 (Chest)": 1800, "背 (Back)": 300, "腿 (Legs)": 0, "肩 (Shoulders)": 700, "手臂 (Arms)": 600, "核心 (Core)": 0}),
            (2, 3500.0, 7.5, {"胸 (Chest)": 0, "背 (Back)": 2300, "腿 (Legs)": 400, "肩 (Shoulders)": 200, "手臂 (Arms)": 400, "核心 (Core)": 200}),
            (4, 3300.0, 7.5, {"胸 (Chest)": 900, "背 (Back)": 200, "腿 (Legs)": 1800, "肩 (Shoulders)": 100, "手臂 (Arms)": 0, "核心 (Core)": 300}),
        ]),
        (2, [
            (0, 3800.0, 8.0, {"胸 (Chest)": 2100, "背 (Back)": 300, "腿 (Legs)": 0, "肩 (Shoulders)": 800, "手臂 (Arms)": 600, "核心 (Core)": 0}),
            (2, 3750.0, 8.0, {"胸 (Chest)": 0, "背 (Back)": 2500, "腿 (Legs)": 450, "肩 (Shoulders)": 200, "手臂 (Arms)": 400, "核心 (Core)": 200}),
            (4, 3600.0, 8.0, {"胸 (Chest)": 1000, "背 (Back)": 200, "腿 (Legs)": 1900, "肩 (Shoulders)": 200, "手臂 (Arms)": 0, "核心 (Core)": 300}),
        ]),
        (1, [
            (0, 4200.0, 8.5, {"胸 (Chest)": 2400, "背 (Back)": 300, "腿 (Legs)": 0, "肩 (Shoulders)": 900, "手臂 (Arms)": 600, "核心 (Core)": 0}),
            (2, 4150.0, 8.7, {"胸 (Chest)": 0, "背 (Back)": 2800, "腿 (Legs)": 450, "肩 (Shoulders)": 250, "手臂 (Arms)": 450, "核心 (Core)": 200}),
            (4, 3900.0, 8.6, {"胸 (Chest)": 1200, "背 (Back)": 250, "腿 (Legs)": 1800, "肩 (Shoulders)": 250, "手臂 (Arms)": 100, "核心 (Core)": 300}),
        ]),
    ]

    daily_rows = []
    for weeks_ago, sessions in weekly_templates:
        wk_mon = this_monday - timedelta(weeks=weeks_ago)
        for day_off, vol, rpe, m_dict in sessions:
            d = wk_mon + timedelta(days=day_off)
            ws, wl = get_week_info(d)
            daily_rows.append({
                "Date": d.strftime("%Y-%m-%d"),
                "Saved_At": f"{d.strftime('%Y-%m-%d')} 20:30:00",
                "Week_Start": ws,
                "Week": wl,
                "Exercises": 4,
                "Total_Volume_kg": vol,
                "Avg_RPE": rpe,
                **{m: float(m_dict[m]) for m in MUSCLE_GROUPS},
            })

    # 本週放 2 個已結算日（距今 2 天練腿核心、昨天高 RPE 練胸背肩手），保留一點空間讓「本週超負荷進度條」在 ~75% 方便 Demo 達標！
    d_prev2 = max(this_monday, ref_d - timedelta(days=2))
    d_prev1 = max(this_monday, ref_d - timedelta(days=1))
    cur_sessions = [
        (d_prev2, 4400.0, 8.8, {"胸 (Chest)": 0, "背 (Back)": 400, "腿 (Legs)": 3200, "肩 (Shoulders)": 0, "手臂 (Arms)": 200, "核心 (Core)": 600}),
        (d_prev1, 5100.0, 9.2, {"胸 (Chest)": 2400, "背 (Back)": 1400, "腿 (Legs)": 0, "肩 (Shoulders)": 750, "手臂 (Arms)": 550, "核心 (Core)": 0}),
    ]
    for d, vol, rpe, m_dict in cur_sessions:
        ws, wl = get_week_info(d)
        daily_rows.append({
            "Date": d.strftime("%Y-%m-%d"),
            "Saved_At": f"{d.strftime('%Y-%m-%d')} 20:45:00",
            "Week_Start": ws,
            "Week": wl,
            "Exercises": 4,
            "Total_Volume_kg": vol,
            "Avg_RPE": rpe,
            **{m: float(m_dict[m]) for m in MUSCLE_GROUPS},
        })

    ddf = pd.DataFrame(daily_rows).sort_values(["Date", "Saved_At"]).reset_index(drop=True)[DAILY_COLS]
    ddf.to_csv(DAILY_CSV_FILE, index=False)
    wdf = build_weekly_df(ddf)
    d_fmt = ref_d.strftime("%Y-%m-%d")
    notice, _ = check_week_rollover_notice(wdf, d_fmt)
    msg = (
        "🚀 已載入近 4 週真實日期歷程！3D 模型已切換至「🔋 恢復狀態（高亮關閉，視覺最舒適）」，"
        "頂部超負荷進度條與 GitHub 打卡熱力圖皆已同步更新！"
    )
    return (
        msg,
        notice,
        records_to_df([]),
        [],
        build_kpi_html([], d_fmt),
        build_3d_anatomy_html([], default_mode="recovery", ref_date_str=d_fmt),
        build_calendar_heatmap_html(ddf, d_fmt),
        plot_trend(),
        plot_muscle_breakdown([]),
        plot_muscle_radar([]),
        wdf,
        ddf,
    )


def undo_last(train_date_str, records):
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    if not records:
        return (
            "ℹ️ 目前沒有可刪除的動作。",
            records_to_df(records),
            records,
            build_kpi_html(records, d_fmt),
            build_3d_anatomy_html(records, ref_date_str=d_fmt),
            plot_muscle_breakdown(records),
            plot_muscle_radar(records),
        )
    removed = records[-1][1]
    records = records[:-1]
    if records:
        last_m = records[-1][2]
        last_sec = parse_secondary_from_label(records[-1][3])
        last_ex = records[-1][1]
    else:
        last_m, last_sec, last_ex = None, [], None
    return (
        f"↩️ 已刪除最後一筆動作【{removed}】。",
        records_to_df(records),
        records,
        build_kpi_html(records, d_fmt),
        build_3d_anatomy_html(records, active_muscle=last_m, secondary_muscles=last_sec, active_exercise=last_ex, ref_date_str=d_fmt),
        plot_muscle_breakdown(records),
        plot_muscle_radar(records),
    )


def clear_today(train_date_str):
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    return (
        "🧹 已清空本日暫存動作明細。",
        records_to_df([]),
        [],
        build_kpi_html([], d_fmt),
        build_3d_anatomy_html([], default_mode="recovery", ref_date_str=d_fmt),
        plot_muscle_breakdown([]),
        plot_muscle_radar([]),
    )


def save_day(train_date_str, records):
    ddf = load_daily_df()
    wdf_before = build_weekly_df(ddf)
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")

    if not records:
        notice, _ = check_week_rollover_notice(wdf_before, d_fmt)
        return (
            "⚠️ 本日尚未加入任何動作，請先新增動作再結算！",
            notice,
            records_to_df(records),
            records,
            build_kpi_html(records, d_fmt),
            build_3d_anatomy_html(records, ref_date_str=d_fmt),
            build_calendar_heatmap_html(ddf, d_fmt),
            plot_trend(),
            plot_muscle_breakdown(records),
            plot_muscle_radar(records),
            wdf_before,
            ddf,
        )

    ws, wl = get_week_info(d_obj)
    prev_weeks = set(wdf_before["Week_Start"].tolist()) if not wdf_before.empty else set()
    is_new_week = (len(prev_weeks) > 0) and (ws not in prev_weeks)

    day_sum = round(sum(float(r[8]) for r in records), 1)
    avg_rpe = round(sum(float(r[7]) for r in records) / len(records), 1)
    muscle_totals = compute_muscle_volumes_from_records(records)
    saved_ts = now_datetime_str()

    new_row = {
        "Date": d_fmt,
        "Saved_At": saved_ts,
        "Week_Start": ws,
        "Week": wl,
        "Exercises": len(records),
        "Total_Volume_kg": day_sum,
        "Avg_RPE": avg_rpe,
        **muscle_totals,
    }
    ddf = pd.concat([ddf, pd.DataFrame([new_row])], ignore_index=True)
    ddf = ddf.sort_values(["Date", "Saved_At"]).reset_index(drop=True)
    ddf.to_csv(DAILY_CSV_FILE, index=False)

    wdf = build_weekly_df(ddf)
    cur_wk_row = wdf[wdf["Week_Start"] == ws].iloc[0]
    wk_tot = float(cur_wk_row["Total_Volume_kg"])
    wk_days = int(cur_wk_row["Train_Days"])
    _, fatigue_title, _, _, _, _ = compute_fatigue_status(wdf, [])

    if is_new_week:
        prev_wk_vol = float(wdf["Total_Volume_kg"].iloc[-2]) if len(wdf) >= 2 else 0.0
        status = (
            f"🚀 【自動跨週成功！{d_fmt} 本日結算完成】本日 {day_sum:,.1f} kg 已寫入新週次 {wl} "
            f"（上一週 {prev_wk_vol:,.0f} kg）｜{fatigue_title}"
        )
    elif len(wdf) == 1 and wk_days == 1:
        status = f"🎉 【{d_fmt} 本日結算完成】總容量 {day_sum:,.1f} kg｜平均 RPE {avg_rpe:.1f}，已建立 {wl} 首筆紀錄！"
    else:
        status = (
            f"💾 【{d_fmt} 本日結算完成】本日 +{day_sum:,.1f} kg 已累加至 {wl}"
            f"（本週累計 {wk_days} 天、週總容量 {wk_tot:,.1f} kg）｜{fatigue_title}"
        )

    notice, _ = check_week_rollover_notice(wdf, d_fmt)
    return (
        status,
        notice,
        records_to_df([]),
        [],
        build_kpi_html([], d_fmt),
        build_3d_anatomy_html([], default_mode="recovery", ref_date_str=d_fmt),
        build_calendar_heatmap_html(ddf, d_fmt),
        plot_trend(),
        plot_muscle_breakdown([]),
        plot_muscle_radar([]),
        wdf,
        ddf,
    )


def manual_sync_weekly(train_date_str, records):
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    notice, rolled = check_week_rollover_notice(wdf, d_fmt)
    ts = now_datetime_str()

    if wdf.empty:
        sync_msg = f"🔄 [{ts}] 手動同步完成：目前尚無已結算紀錄（目前週次：{get_week_info(d_obj)[1]}）。"
    elif rolled:
        sync_msg = f"🔄 [{ts}] 手動同步完成！偵測距離上次紀錄已跨週，共彙整 {len(wdf)} 週、{len(ddf)} 筆每日紀錄。"
    else:
        latest_wk = wdf.iloc[-1]
        sync_msg = (
            f"🔄 [{ts}] 手動更新完成！共彙整 {len(wdf)} 週、{len(ddf)} 筆每日紀錄；"
            f"最新週 {latest_wk['Week']} 累積 {float(latest_wk['Total_Volume_kg']):,.1f} kg（{int(latest_wk['Train_Days'])} 天）。"
        )

    return (
        sync_msg,
        notice,
        build_kpi_html(records, d_fmt),
        build_calendar_heatmap_html(ddf, d_fmt),
        plot_trend(),
        plot_muscle_breakdown(records),
        plot_muscle_radar(records),
        wdf,
        ddf,
    )


def reset_all(train_date_str):
    init_data()
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    today_s = today_tw_str()
    notice, _ = check_week_rollover_notice(wdf, today_s)
    return (
        today_s,
        "🔄 每日與跨週資料庫已全部清空！日期已重置為今日。",
        notice,
        records_to_df([]),
        [],
        build_kpi_html([], today_s),
        build_3d_anatomy_html(
            [],
            active_muscle="胸 (Chest)",
            secondary_muscles=["肩 (Shoulders)", "手臂 (Arms)"],
            active_exercise="平板槓鈴臥推",
            default_mode="focus",
            ref_date_str=today_s,
        ),
        build_calendar_heatmap_html(ddf, today_s),
        plot_trend(),
        plot_muscle_breakdown([]),
        plot_muscle_radar([]),
        wdf,
        ddf,
    )


# ==============================================================================
# 7. 閉環 Actionable AI 教練：診斷報告 + 自動排課 + 一鍵匯入 + 多輪對話
# ==============================================================================
def round_plate(val):
    return max(2.5, round(val / 2.5) * 2.5)


def build_structured_next_week_plan(wdf, records, goal, train_date_str):
    level, fatigue_title, fatigue_desc, active_rpe, streak, acwr = compute_fatigue_status(wdf, records)
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")

    if not wdf.empty:
        latest_muscles = {m: float(wdf[m].iloc[-1]) for m in MUSCLE_GROUPS}
        base_vol = float(wdf["Total_Volume_kg"].iloc[-1])
    else:
        latest_muscles = compute_muscle_volumes_from_records(records)
        base_vol = sum(float(r[8]) for r in records)

    sorted_muscles = sorted(latest_muscles.items(), key=lambda x: x[1])
    weakest_1 = sorted_muscles[0][0]
    weakest_2 = sorted_muscles[1][0]
    strongest = sorted_muscles[-1][0]

    is_deload = (level == "high")
    if is_deload:
        mode_name = "🌿 減壓恢復週（Deload）"
        w_mult, s_delta, target_rpe = 0.80, -1, 6.5
        rationale_tag = "高疲勞降載 30% 促進超補償"
    elif goal == "最大肌力突破":
        mode_name = "⚡ 最大肌力漸進週（Strength）"
        w_mult, s_delta, target_rpe = 1.05, 0, 8.5
        rationale_tag = "提升強度至 5–6 RM 區間"
    elif goal == "減脂維持期":
        mode_name = "🔥 減脂保肌維持週（Cut Maintain）"
        w_mult, s_delta, target_rpe = 1.00, 0, 7.5
        rationale_tag = "維持主項重量、控制疲勞"
    else:
        mode_name = "💪 肌肥大漸進超負荷週（Hypertrophy）"
        w_mult, s_delta, target_rpe = 1.035, 0, 8.0
        rationale_tag = "漸進超負荷 +2.5kg 刺激肌肥大"

    muscle_default_ex = {
        "胸 (Chest)": ("平板槓鈴臥推", ["肩 (Shoulders)", "手臂 (Arms)"], 70.0, 8, 4),
        "背 (Back)": ("槓鈴划船", ["手臂 (Arms)", "核心 (Core)"], 60.0, 10, 4),
        "腿 (Legs)": ("傳統硬舉", ["背 (Back)", "核心 (Core)"], 95.0, 6, 4),
        "肩 (Shoulders)": ("啞鈴肩推", ["手臂 (Arms)", "核心 (Core)"], 18.0, 10, 4),
        "手臂 (Arms)": ("三頭肌下壓", [], 25.0, 12, 3),
        "核心 (Core)": ("滑輪捲腹", [], 30.0, 15, 3),
    }

    user_ex_map = {}
    for r in records:
        user_ex_map[r[2]] = (r[1], parse_secondary_from_label(r[3]), float(r[4]), int(r[5]), int(r[6]))

    chosen_muscles = []
    for m in ["胸 (Chest)", "背 (Back)", "腿 (Legs)", weakest_1, weakest_2]:
        if m not in chosen_muscles:
            chosen_muscles.append(m)
    for m in MUSCLE_GROUPS:
        if len(chosen_muscles) >= 5:
            break
        if m not in chosen_muscles:
            chosen_muscles.append(m)

    plan_rows = []
    import_records = []
    ts_str = f"{d_fmt} {now_time_str()}"
    for idx, m in enumerate(chosen_muscles[:5]):
        ex_name, sec_list, base_w, base_r, base_s = user_ex_map.get(m, muscle_default_ex[m])
        new_w = round_plate(base_w * w_mult)
        if not is_deload and new_w <= base_w and goal != "減脂維持期":
            new_w = base_w + 2.5
        new_r = 5 if (goal == "最大肌力突破" and not is_deload and idx < 3) else base_r
        new_s = max(2, base_s + s_delta)

        note = rationale_tag
        if m in (weakest_1, weakest_2) and not is_deload:
            new_s = min(5, new_s + 1)
            note = f"針對弱勢肌群（{short_muscle_name(m)}）補強 +1 組"
        elif m == strongest and not is_deload:
            note = "優勢肌群維持穩定漸進"

        vol = round(new_w * new_r * new_s, 1)
        est_1rm = round(new_w if new_r == 1 else new_w * (1 + new_r / 30.0), 1)
        sec_lbl = format_secondary_label(sec_list)
        plan_rows.append([ex_name, m, sec_lbl, new_w, new_r, new_s, target_rpe, vol, note])
        import_records.append([ts_str, ex_name, m, sec_lbl, new_w, new_r, new_s, target_rpe, vol, est_1rm])

    meta = {
        "mode_name": mode_name,
        "fatigue_level": level,
        "fatigue_title": fatigue_title,
        "fatigue_desc": fatigue_desc,
        "active_rpe": active_rpe,
        "streak": streak,
        "acwr": acwr,
        "base_vol": base_vol,
        "plan_vol": sum(float(r[7]) for r in plan_rows),
        "weakest_1": weakest_1,
        "weakest_2": weakest_2,
        "strongest": strongest,
        "latest_muscles": latest_muscles,
    }
    return plan_rows, import_records, meta


def generate_ai_advice(api_key, goal, train_date_str, records):
    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    if wdf.empty and not records:
        return (
            "⚠️ 目前尚無任何訓練紀錄！請先於「今日訓練與 3D 肌肉模型」新增動作，或點擊 **「🚀 載入 4 週歷程」** 後再執行診斷。",
            plan_to_df([]),
            [],
        )

    plan_rows, import_records, meta = build_structured_next_week_plan(wdf, records, goal, train_date_str)
    rec_map = compute_muscle_recovery(ddf, records, train_date_str)
    ready_list = [short_muscle_name(m) for m in MUSCLE_GROUPS if rec_map[m]["pct"] >= 90]
    tired_list = [f"{short_muscle_name(m)}({rec_map[m]['pct']}%)" for m in MUSCLE_GROUPS if rec_map[m]["pct"] < 60]

    m_map = meta["latest_muscles"]
    push_vol = m_map["胸 (Chest)"] + m_map["肩 (Shoulders)"]
    pull_vol = m_map["背 (Back)"]
    push_pull_str = (
        f"推/拉比約 **{push_vol / pull_vol:.2f} : 1**" if pull_vol > 0 else "背部訓練尚未建立"
    )
    upper_vol = m_map["胸 (Chest)"] + m_map["背 (Back)"] + m_map["肩 (Shoulders)"] + m_map["手臂 (Arms)"]
    lower_vol = m_map["腿 (Legs)"]
    up_low_str = (
        f"上/下肢比約 **{upper_vol / lower_vol:.2f} : 1**" if lower_vol > 0 else "腿部訓練量為 0"
    )

    llm_note = ""
    if api_key and api_key.strip():
        try:
            full_history = wdf.tail(6).to_string(index=False) if not wdf.empty else "尚無歷史週次"
            prompt = f"""你是專業肌力與體能教練。請用繁體中文條列式分析：
- 目標：{goal}｜疲勞狀態：{meta['fatigue_title']}
- 恢復度充沛肌群：{', '.join(ready_list)}｜疲勞中：{', '.join(tired_list)}
- 歷史週紀錄：\n{full_history}
請提供：1) 超負荷與疲勞判讀 2) 肌群平衡建議 3) 下週執行重點。"""
            try:
                from google import genai
                client = genai.Client(api_key=api_key.strip())
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
                return f"### 🤖 Gemini AI 教練深度診斷（模式：{meta['mode_name']}）\n\n{resp.text}", plan_to_df(plan_rows), import_records
            except ImportError:
                import google.generativeai as genai_old
                genai_old.configure(api_key=api_key.strip())
                model = genai_old.GenerativeModel("gemini-2.0-flash")
                resp = model.generate_content(prompt)
                return f"### 🤖 Gemini AI 教練深度診斷（模式：{meta['mode_name']}）\n\n{resp.text}", plan_to_df(plan_rows), import_records
        except Exception as e:
            llm_note = f"> ℹ️ 已自動使用**內建智慧教練引擎**產出診斷（外部 API 訊息：`{e}`）。\n\n"

    if len(wdf) >= 2 and float(wdf["Total_Volume_kg"].iloc[-2]) > 0:
        v1, v2 = float(wdf["Total_Volume_kg"].iloc[-2]), float(wdf["Total_Volume_kg"].iloc[-1])
        growth_text = f"（較前一週 **{((v2 - v1) / v1 * 100):+.1f}%**）"
    elif len(wdf) == 1:
        growth_text = "（已建立首週基準）"
    else:
        growth_text = "（以本日暫存課表計算）"

    ready_str = "、".join(ready_list) if ready_list else "皆在恢復中"
    tired_str = "、".join(tired_list) if tired_list else "無過度疲勞肌群"

    report = f"""{llm_note}### 🧠 AI 智慧教練診斷報告｜{meta['mode_name']}
**目前目標**：`{goal}` ｜ **疲勞狀態**：{meta['fatigue_title']}

1. **📈 漸進式超負荷與恢復狀態判讀**
   - 最新週總容量 **{meta['base_vol']:,.0f} kg** {growth_text}，急性/慢性負荷比 **{meta['acwr']:.2f}**。
   - **生理恢復即時掃描**：🟢 適合開練（**{ready_str}**）｜🔴 疲勞恢復中（**{tired_str}**）。
   - {meta['fatigue_desc']}

2. **⚖️ 六大肌群結構與推拉平衡分析**
   - 優勢肌群：**{meta['strongest']}**（{m_map[meta['strongest']]:,.0f} kg）｜弱勢補強：**{meta['weakest_1']}**（{m_map[meta['weakest_1']]:,.0f} kg）、**{meta['weakest_2']}**（{m_map[meta['weakest_2']]:,.0f} kg）。
   - 平衡比例：{push_pull_str}；{up_low_str}。

3. **⚡ 可執行下週處方（已自動生成於下方課表）**
   - 建議單日主課表容量：**{meta['plan_vol']:,.0f} kg**（含複合動作主導與協同規劃）。
   - 👉 點擊 **「⚡ 一鍵匯入 AI 建議課表到今日訓練」** 即可直接套用並聯動 3D 模型！"""

    return report, plan_to_df(plan_rows), import_records


def import_ai_plan_to_today(plan_records, train_date_str):
    if not plan_records:
        return (
            "⚠️ 請先點擊「✨ 生成 AI 診斷與下週課表」後再匯入！",
            gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update(),
        )
    d_obj, _ = parse_date_safe(train_date_str)
    d_fmt = d_obj.strftime("%Y-%m-%d")
    now_s = f"{d_fmt} {now_time_str()}"
    stamped_records = [[now_s] + r[1:] for r in plan_records]

    total_v = sum(float(r[8]) for r in stamped_records)
    first_ex = stamped_records[0][1]
    first_prim = stamped_records[0][2]
    first_sec = parse_secondary_from_label(stamped_records[0][3])
    msg = f"⚡ [{now_s}] 已成功匯入 AI 教練生成的 {len(stamped_records)} 項課表（預估總容量 {total_v:,.1f} kg），3D 人體已同步更新！"
    return (
        msg,
        records_to_df(stamped_records),
        stamped_records,
        build_kpi_html(stamped_records, d_fmt),
        build_3d_anatomy_html(
            stamped_records,
            active_muscle=first_prim,
            secondary_muscles=first_sec,
            active_exercise=first_ex,
            default_mode="focus",
            ref_date_str=d_fmt,
        ),
        plot_muscle_breakdown(stamped_records),
        plot_muscle_radar(stamped_records),
    )


def coach_chat_reply(user_msg, history, goal, train_date_str, records, plan_records, api_key):
    history = history or []
    if not user_msg or not user_msg.strip():
        return history, ""

    ddf = load_daily_df()
    wdf = build_weekly_df(ddf)
    rec_map = compute_muscle_recovery(ddf, records, train_date_str)
    ready_muscles = [m for m in MUSCLE_GROUPS if rec_map[m]["pct"] >= 90]
    msg_clean = user_msg.strip()
    _, fatigue_title, fatigue_desc, _, _, _ = compute_fatigue_status(wdf, records)

    if not wdf.empty:
        latest_m = {m: float(wdf[m].iloc[-1]) for m in MUSCLE_GROUPS}
        base_vol = float(wdf["Total_Volume_kg"].iloc[-1])
        weeks_n = len(wdf)
    else:
        latest_m = compute_muscle_volumes_from_records(records)
        base_vol = sum(float(r[8]) for r in records)
        weeks_n = 0

    weakest = min(latest_m, key=latest_m.get)
    strongest = max(latest_m, key=latest_m.get)
    push_v = latest_m["胸 (Chest)"] + latest_m["肩 (Shoulders)"]
    pull_v = latest_m["背 (Back)"]

    reply = None
    if api_key and api_key.strip():
        try:
            ctx = (
                f"你是專業肌力教練，請用繁體中文精簡回答。\n"
                f"目標：{goal}｜累積週數：{weeks_n}｜基準週容量：{base_vol:,.0f} kg｜疲勞狀態：{fatigue_title}\n"
                f"今日已完全恢復肌群：{', '.join(ready_muscles)}\n"
                f"各肌群容量：{json.dumps(latest_m, ensure_ascii=False)}\n"
                f"提問：{msg_clean}"
            )
            try:
                from google import genai
                client = genai.Client(api_key=api_key.strip())
                reply = client.models.generate_content(model="gemini-2.5-flash", contents=ctx).text
            except ImportError:
                import google.generativeai as genai_old
                genai_old.configure(api_key=api_key.strip())
                reply = genai_old.GenerativeModel("gemini-2.0-flash").generate_content(ctx).text
        except Exception:
            reply = None

    if reply is None:
        q = msg_clean.lower()
        if any(k in q for k in ["今天練", "練什麼", "恢復", "適合練"]):
            ready_txt = "、".join(ready_muscles) if ready_muscles else "目前各肌群仍在恢復中，建議安排輕度伸展或核心活動"
            rec_lines = "\n".join(
                f"- **{m}**：恢復 **{rec_map[m]['pct']}%**（{rec_map[m]['status']}｜上次：{rec_map[m]['last_date']}）"
                for m in MUSCLE_GROUPS
            )
            reply = (
                f"### 🔋 依今日（{train_date_str}）肌群恢復度推薦\n"
                f"**最適合優先開練（恢復 ≥ 90%）**：**{ready_txt}**\n\n"
                f"{rec_lines}\n\n"
                "👉 你也可以切回第 1 分頁點選 3D 模型上方的 **「🔋 恢復狀態」**，綠色的肌群就是今天最推薦開練的部位！"
            )
        elif any(k in q for k in ["肩", "旋轉肌", "臥推換", "手腕"]):
            reply = (
                "### 🩺 關節友善替換建議（肩部保護）\n"
                "臥推屬於「胸＋前三角＋三頭」複合推舉，若肩前側痠痛建議降低肩外展壓力：\n"
                "1. **平板槓鈴臥推 ➔ 改為「中立握法啞鈴臥推」或「地板啞鈴臥推」**：手肘內收約 45°，顯著減輕肩前側剪力。\n"
                "2. **啞鈴肩推 ➔ 改為「上斜 60° 啞鈴推舉」**，並加 2 組 **臉拉（Face Pull）** 強化後三角穩定。\n"
                f"3. 依你的數據（推舉 {push_v:,.0f} kg vs 背部 {pull_v:,.0f} kg），加強背部拉舉也能改善肩部緊繃！"
            )
        elif any(k in q for k in ["膝", "深蹲換", "下背", "腰", "硬舉換"]):
            reply = (
                "### 🩺 下肢與腰椎友善替換建議\n"
                "- **膝蓋不適**：將槓鈴深蹲改為 **「箱式深蹲」** 或 **「臀推＋羅馬尼亞硬舉」**，減少膝關節前移負荷。\n"
                "- **下背緊繃**：傳統硬舉同時高度徵召腿部與下背豎脊肌，不適時可改為 **「保加利亞分腿蹲」** 或 **「器械腿推」**。"
            )
        elif any(k in q for k in ["減壓", "deload", "累", "疲勞", "過度訓練", "rpe"]):
            reply = (
                f"### 🔋 個人化疲勞與減壓週（Deload）判斷\n"
                f"- **目前狀態**：{fatigue_title}（累積 {weeks_n} 週，最新週容量 **{base_vol:,.0f} kg**）。\n"
                f"- **建議**：{fatigue_desc}\n"
                f"- **執行方式**：維持原動作，將重量降至 75%～80% 或組數減半（目標週容量約 **{base_vol * 0.68:,.0f} kg**，RPE 6～7），休息一週後常迎來肌力新高！"
            )
        elif any(k in q for k in ["弱", "平衡", "推拉", "比例", "哪個肌群", "不足"]):
            ratio_txt = f"{push_v / pull_v:.2f} : 1" if pull_v > 0 else "背部尚未記錄"
            reply = (
                f"### ⚖️ 依據你的歷史數據：肌群平衡即時診斷\n"
                f"- **最強勢肌群**：**{strongest}**（{latest_m[strongest]:,.0f} kg）\n"
                f"- **最需補強肌群**：**{weakest}**（{latest_m[weakest]:,.0f} kg）\n"
                f"- **推拉比（胸＋肩 vs 背）**：**{ratio_txt}**（建議維持在 1:1 左右）。\n"
                f"- **處方**：建議下週將 **{weakest}** 排在課表前面優先訓練並多加 2～3 組！"
            )
        elif any(k in q for k in ["30", "時間", "濃縮", "快速", "趕時間", "精華"]):
            reply = (
                f"### ⏱️ 30 分鐘高效率複合動作濃縮課表（目標：{goal}）\n"
                "利用複合動作＋拮抗肌超級組節省 40% 時間：\n"
                "1. **超級組 A（12 分鐘）**：`平板槓鈴臥推` 3×8 ＋ `槓鈴划船` 3×10\n"
                "2. **超級組 B（12 分鐘）**：`傳統硬舉` 3×6 ＋ `啞鈴肩推` 3×10\n"
                "3. **收尾（6 分鐘）**：`滑輪捲腹` 3×15\n"
                "👉 30 分鐘完整覆蓋全身 6 大肌群！"
            )
        else:
            ready_short = "、".join(short_muscle_name(m) for m in ready_muscles) if ready_muscles else "皆恢復中"
            reply = (
                f"### 🤖 智慧教練回覆（已同步你的最新狀態）\n"
                f"累積 **{weeks_n} 週**｜最新週容量 **{base_vol:,.0f} kg**｜狀態：**{fatigue_title}**｜今日已恢復：**{ready_short}**｜最弱肌群：**{weakest}**。\n\n"
                f"針對「*{msg_clean}*」：在 **{goal}** 階段建議善用複合動作，並優先補強 **{weakest}**。"
                "你也可以直接問：**「今天最適合練哪裡」**、**「右肩痠臥推怎麼換」**、**「需要減壓週嗎」**！"
            )

    history = history + [
        {"role": "user", "content": msg_clean},
        {"role": "assistant", "content": reply},
    ]
    return history, ""


# ==============================================================================
# 8. 精緻化 Gradio 網頁介面佈局（相容 Gradio 6.0，零警告啟動）
# ==============================================================================
init_today = today_tw_str()
init_ddf = load_daily_df()
init_wdf = build_weekly_df(init_ddf)
init_week_notice, _ = check_week_rollover_notice(init_wdf, init_today)

HERO_HTML = f"""
<div class="hero-banner">
    <div>
        <div class="hero-title">🏋️ 3D 肌群互動 × 閉環 AI 智慧重訓教練系統</div>
        <div class="hero-sub">複合動作多肌群 3D 視覺化 · 48h/72h 生理恢復監控 · 本日結算自動跨週 · 閉環 AI 自動排課</div>
    </div>
    <div class="hero-pills">
        <span class="hero-pill">🧬 3D 解剖＋恢復視角</span>
        <span class="hero-pill">🎯 超負荷進度條</span>
        <span class="hero-pill">🗓️ 打卡熱力日曆</span>
        <span class="hero-pill">🤖 免 API Key 智慧教練</span>
    </div>
</div>
"""

with gr.Blocks() as demo:
    gr.HTML(HERO_HTML)

    records_state = gr.State([])
    ai_plan_state = gr.State([])
    last_sig_state = gr.State("胸 (Chest)|手臂 (Arms)|肩 (Shoulders)")

    # 頂部整合 KPI 卡片 ＋ 本週超負荷進度條
    kpi_html = gr.HTML(value=build_kpi_html([], init_today))

    with gr.Tabs():
        # ==================== Tab 1: 今日訓練（左：動作選擇｜右：等高平行無捲軸 3D 結構圖） ====================
        with gr.Tab("🧬 今日訓練與 3D 肌肉模型"):
            with gr.Row(equal_height=True):
                # 左欄：動作選擇與日期控制（與右側 3D 區塊等高 940px 且平行對齊）
                with gr.Column(scale=5, min_width=360, elem_classes=["panel-card", "left-equal-panel"]):
                    gr.Markdown("#### 📅 1. 訓練日期與週期")
                    train_date_input = gr.Textbox(
                        label="訓練日期 (YYYY-MM-DD)",
                        value=init_today,
                        placeholder="2026-12-04",
                    )
                    with gr.Row():
                        btn_date_today = gr.Button("📅 今天", size="sm")
                        btn_date_next_day = gr.Button("+1 天", size="sm")
                        btn_date_next_week = gr.Button("+7 天跨週", size="sm")
                    week_notice_box = gr.Textbox(
                        label="所屬週次與跨週狀態",
                        value=init_week_notice,
                        interactive=False,
                    )

                    gr.Markdown("#### ⚡ 2. 動作與複合肌群")
                    quick_dd = gr.Dropdown(
                        choices=list(QUICK_EXERCISES.keys()),
                        label="常見動作快選",
                        value="平板槓鈴臥推",
                    )
                    with gr.Row():
                        ex_input = gr.Textbox(
                            label="訓練動作名稱",
                            value="平板槓鈴臥推",
                            placeholder="例：硬舉、深蹲、臥推",
                            scale=1,
                        )
                        muscle_dd = gr.Dropdown(
                            choices=MUSCLE_GROUPS,
                            value="胸 (Chest)",
                            label="🟡 主導肌群",
                            scale=1,
                        )
                    secondary_cb = gr.CheckboxGroup(
                        choices=MUSCLE_GROUPS,
                        value=["肩 (Shoulders)", "手臂 (Arms)"],
                        label="🩵 協同發力肌群（複合動作自動帶入）",
                    )
                    with gr.Row():
                        w_input = gr.Number(label="重量 (kg)", value=70, minimum=0.5, scale=1)
                        r_input = gr.Number(label="次數", value=8, minimum=1, precision=0, scale=1)
                        s_input = gr.Number(label="組數", value=4, minimum=1, precision=0, scale=1)
                    rpe_slider = gr.Slider(
                        minimum=5.0, maximum=10.0, step=0.5, value=8.0,
                        label="🔥 RPE 自覺強度 (5~10)",
                    )

                    with gr.Row():
                        add_btn = gr.Button("➕ 加入本日動作", variant="primary", scale=1)
                        save_day_btn = gr.Button("💾 結算本日寫入趨勢", variant="secondary", scale=1)
                    with gr.Row():
                        sample_btn = gr.Button("📋 範例課表", size="sm", scale=1)
                        demo_hist_btn = gr.Button("🚀 載入 4 週歷程", size="sm", scale=1)
                    with gr.Row():
                        undo_btn = gr.Button("↩️ 刪除上筆", size="sm", scale=1)
                        clear_btn = gr.Button("🧹 清空本日", size="sm", scale=1)
                        reset_btn = gr.Button("🔄 全部重置", size="sm", scale=1)

                # 右欄：與左側動作區塊等高 (940px) 且平行的無捲軸 3D 結構圖與 Bento 解剖面板
                with gr.Column(scale=7, min_width=560):
                    body_3d_html = gr.HTML(
                        value=build_3d_anatomy_html(
                            [],
                            active_muscle="胸 (Chest)",
                            secondary_muscles=["肩 (Shoulders)", "手臂 (Arms)"],
                            active_exercise="平板槓鈴臥推",
                            default_mode="focus",
                            ref_date_str=init_today,
                        )
                    )

            status_box = gr.Textbox(
                label="系統即時狀態與結算回饋",
                value="💡 左側選擇或輸入複合動作，右側 3D 模型即自動適應比例零失真顯示，並可切換「動作聚焦 / 全身熱度 / 恢復狀態」與關閉高亮！",
                interactive=False,
            )
            table_out = gr.Dataframe(
                value=records_to_df([]),
                headers=TABLE_COLS,
                label="📋 今日已記錄動作明細（保留紀錄時間、主導／協同肌群、RPE 與 1RM）",
                interactive=False,
            )

        # ==================== Tab 2: 跨週趨勢、打卡熱力日曆與時間歷史 ====================
        with gr.Tab("📈 跨週趨勢與打卡日曆"):
            with gr.Row():
                manual_sync_btn = gr.Button("🔄 手動更新跨週趨勢（依日期重算週期）", variant="primary", scale=2)
                sync_status_box = gr.Textbox(
                    label="跨週同步狀態（跨週自動建立新週次，亦可手動強制刷新）",
                    value=f"🕒 目前系統時間（台灣）：{now_datetime_str()}｜{init_week_notice}",
                    interactive=False,
                    scale=4,
                )

            # GitHub 風格重訓打卡熱力日曆
            calendar_html = gr.HTML(value=build_calendar_heatmap_html(init_ddf, init_today))

            trend_chart = gr.Plot(value=plot_trend(), label="跨週總訓練容量 × RPE 雙軸趨勢圖")
            with gr.Row():
                muscle_chart = gr.Plot(value=plot_muscle_breakdown([]), label="肌群刺激佔比")
                radar_chart = gr.Plot(value=plot_muscle_radar([]), label="六大肌群平衡雷達圖")

            with gr.Accordion("🗂️ 查看完整歷史數據表（跨週彙整表 ＋ 每日結算時間明細）", open=False):
                weekly_table = gr.Dataframe(value=init_wdf, label="📊 跨週訓練容量彙整表（週一～週日）", interactive=False)
                daily_table = gr.Dataframe(value=init_ddf, label="🗓️ 每日結算歷史明細（含結算時間戳記）", interactive=False)

        # ==================== Tab 3: 閉環 AI 教練與多輪對話 ====================
        with gr.Tab("🤖 閉環 AI 教練與下週排課"):
            with gr.Row():
                with gr.Column(scale=6, elem_classes=["panel-card"]):
                    gr.Markdown("#### ✨ 1. 智慧診斷 ＋ 自動生成下週課表")
                    with gr.Row():
                        goal_dd = gr.Dropdown(
                            choices=["肌肥大增肌", "最大肌力突破", "減脂維持期"],
                            value="肌肥大增肌",
                            label="目前訓練目標",
                            scale=2,
                        )
                        ai_btn = gr.Button("✨ 生成診斷與下週課表", variant="primary", scale=2)
                    import_btn = gr.Button("⚡ 一鍵匯入 AI 建議課表到「今日訓練」", variant="secondary")

                    with gr.Accordion("🔑 進階：選填 Gemini API Key（預設免 Key 即運作）", open=False):
                        api_key_input = gr.Textbox(
                            label="Gemini API Key（選填）",
                            type="password",
                            placeholder="留空即使用內建智慧教練引擎",
                        )

                    ai_output = gr.Markdown("點擊 **「✨ 生成診斷與下週課表」**，系統將整合你的跨週趨勢、肌群恢復度與 RPE 疲勞狀態產出專屬處方。")
                    import_status = gr.Textbox(label="課表匯入狀態", value="生成後可點擊上方按鈕一鍵寫入今日訓練。", interactive=False)

                with gr.Column(scale=6, elem_classes=["panel-card"]):
                    gr.Markdown("#### 💬 2. AI 健身教練即時追問（同步個人數據）")
                    chatbot = gr.Chatbot(
                        value=[
                            {
                                "role": "assistant",
                                "content": "嗨！我是你的智慧重訓教練 💪 我已同步你的跨週容量、RPE 疲勞與 48h/72h 肌群恢復狀態。點選下方快速提問，或直接問我今天該練哪裡、肩傷如何替換動作！",
                            }
                        ],
                        label="AI 教練對話視窗",
                        height=380,
                    )
                    with gr.Row():
                        chat_input = gr.Textbox(
                            placeholder="輸入問題，例如：今天最適合練哪裡？或右肩痠臥推怎麼換？",
                            label="向 AI 教練提問",
                            scale=4,
                        )
                        chat_send = gr.Button("📨 送出", variant="primary", scale=1)
                    with gr.Row():
                        q_btn0 = gr.Button("🔋 今天最適合練哪裡？", size="sm")
                        q_btn1 = gr.Button("🩺 右肩痠臥推怎麼換？", size="sm")
                    with gr.Row():
                        q_btn2 = gr.Button("⚖️ 哪個肌群最弱？", size="sm")
                        q_btn3 = gr.Button("🌿 需要排減壓週嗎？", size="sm")
                        q_btn4 = gr.Button("⏱️ 30分鐘濃縮課表", size="sm")

            ai_plan_table = gr.Dataframe(
                value=plan_to_df([]),
                headers=PLAN_COLS,
                label="📋 AI 自動生成下週建議課表（對齊 2.5kg 槓片規格，支援一鍵匯入）",
                interactive=False,
            )

    # ==========================================================================
    # 事件綁定
    # ==========================================================================
    train_date_input.change(
        fn=on_date_change,
        inputs=[train_date_input, records_state, muscle_dd, secondary_cb, ex_input],
        outputs=[week_notice_box, kpi_html, body_3d_html, calendar_html],
    )
    btn_date_today.click(
        fn=lambda d, r, m, s, e: shift_train_date(d, 0, r, m, s, e),
        inputs=[train_date_input, records_state, muscle_dd, secondary_cb, ex_input],
        outputs=[train_date_input, week_notice_box, kpi_html, body_3d_html, calendar_html],
    )
    btn_date_next_day.click(
        fn=lambda d, r, m, s, e: shift_train_date(d, 1, r, m, s, e),
        inputs=[train_date_input, records_state, muscle_dd, secondary_cb, ex_input],
        outputs=[train_date_input, week_notice_box, kpi_html, body_3d_html, calendar_html],
    )
    btn_date_next_week.click(
        fn=lambda d, r, m, s, e: shift_train_date(d, 7, r, m, s, e),
        inputs=[train_date_input, records_state, muscle_dd, secondary_cb, ex_input],
        outputs=[train_date_input, week_notice_box, kpi_html, body_3d_html, calendar_html],
    )

    quick_dd.change(
        fn=on_quick_select,
        inputs=[quick_dd, train_date_input, records_state],
        outputs=[ex_input, muscle_dd, secondary_cb, w_input, r_input, s_input, last_sig_state, body_3d_html],
    )
    ex_input.change(
        fn=on_exercise_type,
        inputs=[ex_input, last_sig_state, train_date_input, records_state],
        outputs=[muscle_dd, secondary_cb, last_sig_state, body_3d_html],
    )
    muscle_dd.input(
        fn=on_muscle_manual_change,
        inputs=[muscle_dd, secondary_cb, ex_input, train_date_input, records_state],
        outputs=[secondary_cb, last_sig_state, body_3d_html],
    )
    secondary_cb.input(
        fn=on_muscle_manual_change,
        inputs=[muscle_dd, secondary_cb, ex_input, train_date_input, records_state],
        outputs=[secondary_cb, last_sig_state, body_3d_html],
    )
    add_btn.click(
        fn=add_exercise,
        inputs=[train_date_input, ex_input, muscle_dd, secondary_cb, w_input, r_input, s_input, rpe_slider, records_state],
        outputs=[status_box, table_out, records_state, kpi_html, body_3d_html, muscle_chart, radar_chart],
    )
    sample_btn.click(
        fn=load_sample_workout,
        inputs=[train_date_input],
        outputs=[status_box, table_out, records_state, kpi_html, body_3d_html, muscle_chart, radar_chart],
    )
    demo_hist_btn.click(
        fn=load_demo_history,
        inputs=[train_date_input],
        outputs=[status_box, week_notice_box, table_out, records_state, kpi_html, body_3d_html, calendar_html, trend_chart, muscle_chart, radar_chart, weekly_table, daily_table],
    )
    undo_btn.click(
        fn=undo_last,
        inputs=[train_date_input, records_state],
        outputs=[status_box, table_out, records_state, kpi_html, body_3d_html, muscle_chart, radar_chart],
    )
    clear_btn.click(
        fn=clear_today,
        inputs=[train_date_input],
        outputs=[status_box, table_out, records_state, kpi_html, body_3d_html, muscle_chart, radar_chart],
    )
    save_day_btn.click(
        fn=save_day,
        inputs=[train_date_input, records_state],
        outputs=[status_box, week_notice_box, table_out, records_state, kpi_html, body_3d_html, calendar_html, trend_chart, muscle_chart, radar_chart, weekly_table, daily_table],
    )
    manual_sync_btn.click(
        fn=manual_sync_weekly,
        inputs=[train_date_input, records_state],
        outputs=[sync_status_box, week_notice_box, kpi_html, calendar_html, trend_chart, muscle_chart, radar_chart, weekly_table, daily_table],
    )
    reset_btn.click(
        fn=reset_all,
        inputs=[train_date_input],
        outputs=[train_date_input, status_box, week_notice_box, table_out, records_state, kpi_html, body_3d_html, calendar_html, trend_chart, muscle_chart, radar_chart, weekly_table, daily_table],
    )

    ai_btn.click(
        fn=generate_ai_advice,
        inputs=[api_key_input, goal_dd, train_date_input, records_state],
        outputs=[ai_output, ai_plan_table, ai_plan_state],
    )
    import_btn.click(
        fn=import_ai_plan_to_today,
        inputs=[ai_plan_state, train_date_input],
        outputs=[import_status, table_out, records_state, kpi_html, body_3d_html, muscle_chart, radar_chart],
    )

    chat_send.click(
        fn=coach_chat_reply,
        inputs=[chat_input, chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    chat_input.submit(
        fn=coach_chat_reply,
        inputs=[chat_input, chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    q_btn0.click(
        fn=lambda h, g, d, r, p, k: coach_chat_reply("依據我目前的恢復狀態，今天最適合練哪裡？", h, g, d, r, p, k),
        inputs=[chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    q_btn1.click(
        fn=lambda h, g, d, r, p, k: coach_chat_reply("我右肩最近有點痠，臥推可以換成什麼動作？", h, g, d, r, p, k),
        inputs=[chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    q_btn2.click(
        fn=lambda h, g, d, r, p, k: coach_chat_reply("幫我分析目前哪個肌群最弱、推拉是否平衡？", h, g, d, r, p, k),
        inputs=[chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    q_btn3.click(
        fn=lambda h, g, d, r, p, k: coach_chat_reply("我這週覺得超累，下週需要安排減壓週嗎？", h, g, d, r, p, k),
        inputs=[chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )
    q_btn4.click(
        fn=lambda h, g, d, r, p, k: coach_chat_reply("如果只有 30 分鐘，幫我把下週課表濃縮成精華版！", h, g, d, r, p, k),
        inputs=[chatbot, goal_dd, train_date_input, records_state, ai_plan_state, api_key_input],
        outputs=[chatbot, chat_input],
    )

try:
    demo.launch(
        share=True,
        theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate"),
        css=CUSTOM_CSS,
    )
except TypeError:
    demo.launch(share=True)
