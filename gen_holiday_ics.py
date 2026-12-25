#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
动态全节日日历生成器
法定节假日/调休：实时拉取 timor.tech API
农历/节气/传统节日/国际节日：本地计算
输出：holiday_full.ics
"""
import json, datetime, urllib.request
from lunarcalendar import Converter, Lunar

# ============ 1. 实时拉取法定节假日 ============
def fetch_holidays(year):
    """从 timor.tech 拉取全年节假日，失败则返回空"""
    url = f"https://timor.tech/api/holiday/year/{year}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("code") != 0:
            return [], []
        holidays, workdays = [], []
        for date_str, item in data.get("holiday", {}).items():
            d = datetime.date.fromisoformat(date_str)
            if item.get("holiday"):          # 真正的放假日
                holidays.append((d, item.get("name", "假期")))
            else:                            # 调休补班日
                workdays.append((d, f"{item.get('name', '')}调休补班"))
        return holidays, workdays
    except Exception as e:
        print(f"⚠️ 拉取 {year} 年节假日失败: {e}")
        return [], []

# ============ 2. 二十四节气（本地计算） ============
JIEQI = [
    ("小寒",1,5.4055),("大寒",1,20.12),("立春",2,3.87),("雨水",2,18.73),
    ("惊蛰",3,5.63),("春分",3,20.646),("清明",4,4.81),("谷雨",4,20.1),
    ("立夏",5,5.52),("小满",5,21.04),("芒种",6,5.678),("夏至",6,21.37),
    ("小暑",7,7.108),("大暑",7,22.83),("立秋",8,7.5),("处暑",8,23.13),
    ("白露",9,7.646),("秋分",9,23.042),("寒露",10,8.318),("霜降",10,23.438),
    ("立冬",11,7.438),("小雪",11,22.36),("大雪",12,7.18),("冬至",12,21.94),
]

def jieqi_date(year, month, base):
    y = year % 100
    return datetime.date(year, month, int(y * 0.2422 + base) - int((y - 1) / 4))

# ============ 3. 农历传统节日（农历→公历实时换算） ============
LUNAR_FESTIVALS = [
    (12, 8, "腊八节"), (12, 23, "北方小年"), (12, 24, "南方小年"),
    (1, 1, "春节"), (1, 15, "元宵节"),
    (5, 5, "端午节"), (7, 7, "七夕节"), (7, 15, "中元节"),
    (9, 9, "重阳节"),
]

def lunar_festival_dates(year):
    result = []
    for lm, ld, name in LUNAR_FESTIVALS:
        try:
            solar = Converter.Lunar2Solar(Lunar(year, lm, ld, False)).to_date()
            result.append((solar, name))
        except Exception:
            pass
    # 除夕 = 正月初一前一天
    try:
        cny = Converter.Lunar2Solar(Lunar(year, 1, 1, False)).to_date()
        result.append((cny - datetime.timedelta(days=1), "除夕"))
    except Exception:
        pass
    return result

# ============ 4. 国际/固定节日 ============
FIXED = [
    (1,1,"元旦"),(2,14,"情人节"),(3,8,"妇女节"),(3,12,"植树节"),
    (3,15,"消费者权益日"),(4,1,"愚人节"),(5,4,"青年节"),(5,12,"护士节"),
    (6,1,"儿童节"),(7,1,"建党节"),(8,1,"建军节"),(9,10,"教师节"),
    (10,31,"万圣节"),(12,24,"平安夜"),(12,25,"圣诞节"),
]

def nth_weekday(year, month, weekday, n):
    d = datetime.date(year, month, 1)
    return d + datetime.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))

# ============ ICS 输出 ============
def fold(line):
    b = line.encode("utf-8")
    if len(b) <= 73:
        return line
    out, cut = [], 73
    while cut > 0 and (b[cut] & 0xC0) == 0x80:
        cut -= 1
    out.append(b[:cut].decode("utf-8"))
    return "\r\n ".join(out + [fold(b[cut:].decode("utf-8"))])

def vevent(date, summary, cat=""):
    d, dn = date.strftime("%Y%m%d"), (date + datetime.timedelta(days=1)).strftime("%Y%m%d")
    lines = [
        "BEGIN:VEVENT",
        f"UID:{d}-{abs(hash(summary)) % 100000}@my-holiday",
        f"DTSTAMP:{datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART;VALUE=DATE:{d}",
        f"DTEND;VALUE=DATE:{dn}",
        f"SUMMARY:{summary.replace(';','\\;').replace(',','\\,')}",
        "TRANSP:TRANSPARENT",
    ]
    if cat:
        lines.append(f"CATEGORIES:{cat}")
    lines.append("END:VEVENT")
    return "\r\n".join(fold(l) for l in lines)

def generate(years=None):
    years = years or [datetime.date.today().year, datetime.date.today().year + 1]
    events = []
    for y in years:
        # ① 实时拉取法定节假日
        holidays, workdays = fetch_holidays(y)
        for d, name in holidays:
            events.append(vevent(d, f"{name}（休）", "法定假日"))
        for d, name in workdays:
            events.append(vevent(d, f"{name}（班）", "补班"))
        # ② 节气
        for name, month, base in JIEQI:
            events.append(vevent(jieqi_date(y, month, base), name, "节气"))
        # ③ 农历传统节日
        for d, name in lunar_festival_dates(y):
            events.append(vevent(d, name, "传统节日"))
        # ④ 国际节日
        for m, dd, name in FIXED:
            events.append(vevent(datetime.date(y, m, dd), name, "国际节日"))
        events.append(vevent(nth_weekday(y, 5, 6, 2), "母亲节", "国际节日"))
        events.append(vevent(nth_weekday(y, 6, 6, 3), "父亲节", "国际节日"))
        events.append(vevent(nth_weekday(y, 11, 3, 4), "感恩节", "国际节日"))

    content = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//My Holiday Calendar//CN//",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "X-WR-CALNAME:全节日日历",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ] + events + ["END:VCALENDAR"]) + "\r\n"

    with open("holiday_full.ics", "w", encoding="utf-8", newline="") as f:
        f.write(content)
    print(f"✅ 生成 holiday_full.ics，共 {len(events)} 个事件")

if __name__ == "__main__":
    generate()
