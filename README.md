# Uni Schedule (Lite SK, Room-only, XLSX, Teacher-only)
- Číta priamo Excel (XLSX).
- Zobrazuje učiteľa namiesto skupiny.
- Vľavo hore veľkým (30px) názov miestnosti, napr. F1.

## Spustenie (Windows)
1) Rozbaľte projekt, otvorte PowerShell v priečinku.
2) Nainštalujte závislosti:
   py -m pip install -r requirements.txt
3) Položte svoj Excel ako:
   data\Rozvrh_2025_2026_ZS_prehladny_prezencni_v1.xlsx
4) Spustite server:
   py -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
5) Otvorte v Chrome:
   http://127.0.0.1:8000/static/screen.html?room=F1&day=today
