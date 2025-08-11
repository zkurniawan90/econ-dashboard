# Ekonomi Dashboard (Flask + Plotly + OpenAI)

Project ini adalah contoh aplikasi web sederhana untuk menampilkan visualisasi data ekonomi (dari CSV) dan analisis ringkasan laporan teks (.txt) menggunakan OpenAI.

Cara menjalankan:
1. Copy `.env.example` -> `.env` dan isi `OPENAI_API_KEY` jika ingin memanggil OpenAI (opsional).
2. Buat virtualenv dan install dependencies: `pip install -r requirements.txt`
3. Jalankan: `python app.py`
4. Buka http://127.0.0.1:5000
