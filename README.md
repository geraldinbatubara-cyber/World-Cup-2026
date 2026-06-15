# World Cup 2026 Monitor

Dashboard Streamlit untuk monitoring progres Piala Dunia 2026 dan simulasi prediksi pemenang.

## Aplikasi publik

[Buka World Cup 2026 Monitor](https://world-cup-2026-y42yy7kgn7xycvuwh2hvgp.streamlit.app/)

## Fitur

- Ringkasan progres turnamen dan statistik gol
- Filter pertandingan berdasarkan status dan grup
- Klasemen grup dan peta kekuatan tim
- Prediksi peluang juara dengan simulasi berbobot
- Visualisasi interaktif menggunakan Plotly
- Tampilan responsif untuk desktop dan perangkat seluler

> Data bawaan adalah data demonstrasi dan bukan hasil resmi FIFA.

## Menjalankan aplikasi

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Streamlit akan membuka aplikasi pada `http://localhost:8501`.

## Struktur data

- `data/matches.csv`: jadwal, skor, dan status pertandingan
- `data/teams.csv`: rating, performa, klasemen, dan faktor prediksi tim

Data CSV dapat diganti dengan hasil API pada tahap berikutnya tanpa mengubah sebagian besar lapisan tampilan.
