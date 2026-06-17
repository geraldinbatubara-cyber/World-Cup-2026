# World Cup 2026 Monitor

Dashboard Streamlit untuk monitoring progres Piala Dunia 2026 dan simulasi prediksi pemenang.

## Aplikasi publik

[Buka World Cup 2026 Monitor](https://world-cup-2026-y42yy7kgn7xycvuwh2hvgp.streamlit.app/)

## Fitur

- Ringkasan progres turnamen dan statistik gol
- Filter pertandingan berdasarkan status dan grup
- Klasemen grup dan peta kekuatan tim
- Prediksi peluang juara dengan simulasi berbobot
- Prediksi skor tiap pertandingan dan evaluasi otomatis setelah skor aktual tersedia
- Visualisasi interaktif menggunakan Plotly
- Tampilan responsif untuk desktop dan perangkat seluler
- Pembaruan skor dan jadwal dari feed ESPN dengan cache 60 detik
- Auto-refresh 60 detik ketika ada pertandingan live

Jadwal, skor, status pertandingan, dan klasemen menggunakan feed publik ESPN. Model prediksi skor dan prediksi juara tetap bersifat ilustratif dan bukan prediksi resmi FIFA atau ESPN. Jika feed tidak tersedia, aplikasi otomatis memakai data CSV lokal sebagai fallback.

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
