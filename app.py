import os, re, time
from typing import Optional, Dict, List
from datetime import date
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import load_workbook

DATA_FILE_XLSX = os.getenv("DATA_FILE_XLSX", "data/Rozvrh_2025_2026_ZS_prehladny_prezencni_v1.xlsx")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "10"))

# Rooms as in sheet header
ROOM_SET = ["F1","F2","F3","F5","F6","F7 (PC)","F8 (PC)","S1","S2","S3","S4","S5"]

app = FastAPI(title="Uni Schedule (Lite SK, Room-only, XLSX, Teacher-only)")
app.mount("/static", StaticFiles(directory="static"), name="static")

_cache = {"ts": 0.0, "mtime": 0.0, "data": []}

def _norm_day(s: str) -> Optional[str]:
    if not s: return None
    s0 = s.strip().lower().replace(":", "")
    mapping = {
        "pondelok":"pondelok","utorok":"utorok","streda":"streda",
        "štvrtok":"štvrtok","stvrtok":"štvrtok","piatok":"piatok",
        "sobota":"sobota","nedeľa":"nedeľa","nedela":"nedeľa",
    }
    return mapping.get(s0)

def _hhmm(s: str) -> str:
    if not s: return ""
    s = s.strip().replace(" ", "").replace(".", ":")
    m = re.search(r"(\d{1,2})[:](\d{2})", s)
    return f"{int(m.group(1)):02d}:{int(m.group(2)):02d}" if m else ""

def _load_from_xlsx(path: str) -> List[dict]:
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    rows = ws.max_row; cols = ws.max_column
    grid = [[("" if c is None else str(c)).strip() for c in row] for row in ws.iter_rows(values_only=True)]

    # find header with rooms
    room_row = None
    room_cols: Dict[int, str] = {}
    normalized = [r.replace("(PC)","").strip() for r in ROOM_SET]
    for i in range(1, min(30, rows)+1):
        row = grid[i-1]
        hits = []
        for j, val in enumerate(row, start=1):
            v = val.replace("(PC)","").strip() if val else ""
            if v in normalized:
                hits.append((j, row[j-1]))
        if len(hits) >= 6:
            room_row = i
            for j, label in hits:
                room_cols[j] = str(label).strip()
            break
    if room_row is None:
        raise RuntimeError("Hlavička s miestnosťami nenájdená (F1, F2, ...).")

    day_col, time_col = 1, 2  # A,B
    out: List[dict] = []
    current_day = None
    i = room_row + 1
    while i+1 <= rows:
        row_start = grid[i-1]
        row_end = grid[i] if i < len(grid) else [""]*cols
        # day
        if len(row_start) >= day_col and row_start[day_col-1]:
            d = _norm_day(row_start[day_col-1])
            if d: current_day = d
        # time (start on top row, end on bottom row of the slot)
        start = _hhmm(row_start[time_col-1]) if len(row_start) >= time_col else ""
        end = _hhmm(row_end[time_col-1]) if len(row_end) >= time_col else ""
        if current_day and start and end:
            for j, room in room_cols.items():
                course = row_start[j-1] if j-1 < len(row_start) else ""
                teacher = row_end[j-1] if j-1 < len(row_end) else ""
                if not (course or teacher):
                    continue
                if course in ("-", "—", "–") and not teacher:
                    continue
                rec = {
                    "Day": current_day,
                    "Start": start,
                    "End": end,
                    "Course": str(course).strip(),
                    "Teacher": str(teacher).strip(),
                    "Room": str(room).strip(),
                    "Notes": "",
                    "ScreenTag": str(room).strip(),
                }
                # normalize whitespace
                rec["Course"] = re.sub(r"\s+", " ", rec["Course"]).strip()
                rec["Teacher"] = re.sub(r"\s+", " ", rec["Teacher"]).strip()
                rec["Room"] = re.sub(r"\s+", " ", rec["Room"]).strip()
                out.append(rec)
        i += 2
    return out

def _get_data(force: bool=False) -> List[dict]:
    global _cache
    path = DATA_FILE_XLSX
    if not os.path.exists(path):
        raise HTTPException(500, detail=f"Chýba XLSX: {path}")
    mtime = os.path.getmtime(path); now = time.time()
    if force or (now - _cache["ts"] > CACHE_TTL_SECONDS) or (_cache["mtime"] != mtime) or not _cache["data"]:
        data = _load_from_xlsx(path)
        _cache = {"ts": now, "mtime": mtime, "data": data}
    return _cache["data"]

def _today_sk() -> str:
    SK = ["pondelok","utorok","streda","štvrtok","piatok","sobota","nedeľa"]
    return SK[date.today().weekday()]

def _normalize_room_param(s: str) -> str:
    s = (s or "").strip()
    # allow "F7 (PC)"/"F7"
    if s.upper().endswith("(PC)"):
        s = s.upper().replace("(PC)", "").strip()
        s = f"{s} (PC)"
    return s

@app.get("/")
def root():
    return {"ok": True, "hint": "/static/screen.html?room=F1&day=today"}

@app.get("/api/room_day")
def api_room_day(room: str, day_param: Optional[str] = None):
    if not room:
        raise HTTPException(400, detail="room is required")
    data = _get_data()
    if not day_param or day_param.lower() == "today":
        target_day = _today_sk()
    else:
        target_day = day_param.strip().lower()
        if target_day not in ["pondelok","utorok","streda","štvrtok","piatok","sobota","nedeľa"]:
            raise HTTPException(400, detail="Invalid day; use pondelok..nedeľa or 'today'")
    room_norm = _normalize_room_param(room)

    # --- EXTERNÉ ŠTÚDIUM override ------------------------------------------------
    # Piatok: 15:20–20:30; Sobota: 09:00–16:00; miestnosť НЕ показываем
    if target_day in ("piatok", "sobota"):
        if target_day == "piatok":
            start, end = "15:20", "20:30"
        else:
            start, end = "09:00", "16:00"
        items = [{
            "Day": target_day,
            "Start": start,
            "End": end,
            "Course": "EXTERNÉ ŠTÚDIUM",
            "Teacher": "",      # можно вписать имя, если потребуется
            "Room": "",         # пусто => на фронте не покажем
            "Notes": "",
            "ScreenTag": "",
        }]
        return {"day": target_day, "room": room_norm, "count": len(items), "items": items}
    # ------------------------------------------------------------------------------

    items = [r for r in data if r["Day"] == target_day and (r["Room"] == room_norm or r["Room"].replace('(PC)','').strip() == room_norm.replace('(PC)','').strip())]
    return {"day": target_day, "room": room_norm, "count": len(items), "items": items}

@app.get("/screen")
def screen():
    return FileResponse("static/screen.html")
