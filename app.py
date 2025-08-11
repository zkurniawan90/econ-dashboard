import os
from flask import Flask, render_template, request, redirect, url_for, flash
import pandas as pd
import plotly
import plotly.express as px
import json
from pathlib import Path
from dotenv import load_dotenv
import openai

# Load .env if present
load_dotenv()

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"csv", "txt"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = os.environ.get("FLASK_SECRET", "secret-key-change-this")

# OpenAI config
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")  # set in .env or env vars
if OPENAI_API_KEY:
    openai.api_key = OPENAI_API_KEY

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/", methods=["GET", "POST"])
def index():
    preview = None
    file_info = None
    if request.method == "POST":
        if "file" not in request.files:
            flash("Tidak ada file yang dipilih.")
            return redirect(request.url)
        file = request.files["file"]
        if file.filename == "":
            flash("Nama file kosong.")
            return redirect(request.url)
        if file and allowed_file(file.filename):
            filename = file.filename
            save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(save_path)
            ext = filename.rsplit(".", 1)[1].lower()
            if ext == "csv":
                df = pd.read_csv(save_path)
                preview = df.head().to_html(classes="table table-sm table-striped", index=False)
                file_info = {"type": "csv", "filename": filename}
            else:
                # txt
                with open(save_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                preview = "<pre>" + (content[:1000] + ("..." if len(content) > 1000 else "")) + "</pre>"
                file_info = {"type": "txt", "filename": filename}
            return render_template("index.html", preview=preview, file_info=file_info)
        else:
            flash("File harus berekstensi .csv atau .txt")
            return redirect(request.url)
    return render_template("index.html", preview=preview, file_info=file_info)


@app.route("/dashboard", methods=["GET"])
def dashboard():
    filename = request.args.get("filename")
    if not filename:
        flash("Tidak ada file yang dipilih untuk ditampilkan di dashboard.")
        return redirect(url_for("index"))

    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    if not os.path.exists(path):
        flash("File tidak ditemukan.")
        return redirect(url_for("index"))

    ext = filename.rsplit(".", 1)[1].lower()

    if ext == "csv":
        df = pd.read_csv(path)
        cols = [c.lower() for c in df.columns]

        def find_col(keywords):
            for i, c in enumerate(cols):
                for k in keywords:
                    if k in c:
                        return df.columns[i]
            return None

        col_inflasi = find_col(["inflasi", "inflation"])
        col_suku = find_col(["bunga", "interest", "suku"])
        col_devisa = find_col(["devisa", "reserves", "cadangan"])
        col_trans = find_col(["transaksi", "transaction"])

        graphs = {}
        time_col = find_col(["tahun", "year", "date", "bulan", "month"])
        x = df[time_col] if time_col is not None else df.index

        if col_inflasi and col_suku:
            df_line = pd.DataFrame({ "x": x, "Inflasi": df[col_inflasi], "SukuBunga": df[col_suku] })
            fig = px.line(df_line, x="x", y=["Inflasi", "SukuBunga"], labels={"x":"Periode"})
            graphs["line_inflasi_suku"] = json.dumps(fig, cls=plotly.utils.PlotlyJSONEncoder)

        if col_devisa and col_trans:
            df_bar = pd.DataFrame({ "x": x, "CadanganDevisa": df[col_devisa], "Transaksi": df[col_trans] })
            fig2 = px.bar(df_bar, x="x", y=["CadanganDevisa", "Transaksi"], barmode="group", labels={"x":"Periode"})
            graphs["bar_devisa_transaksi"] = json.dumps(fig2, cls=plotly.utils.PlotlyJSONEncoder)

        preview_html = df.head().to_html(classes="table table-sm table-striped", index=False)
        return render_template("dashboard.html", graphs=graphs, preview_html=preview_html, filename=filename)
    else:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        prompt = (
            "Ringkas dan jelaskan isi laporan ini secara singkat untuk manajemen Bank Indonesia."
            " Berikan output: (1) ringkasan 3-5 kalimat, (2) 3 insight penting atau rekomendasi singkat."
            "\n\nLaporan:\n" + content
        )

        if not OPENAI_API_KEY:
            summary = "API key tidak ditemukan. Ini contoh ringkasan (simulasi): Laporan menunjukkan tren inflasi meningkat..."
            insights = [
                "Monitor suku bunga karena dampaknya terhadap inflasi.",
                "Perkuat cadangan devisa untuk menghadapi volatilitas.",
                "Pertimbangkan kebijakan fiskal tersasar pada sektor rentan."
            ]
        else:
            try:
                response = openai.ChatCompletion.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": "Kamu adalah analis ekonomi yang ringkas dan fokus pada kebijakan bank sentral."},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=400,
                    temperature=0.2,
                )
                text_out = response["choices"][0]["message"]["content"].strip()
                summary = text_out
                insights = None
            except Exception as e:
                summary = f"Gagal memanggil API AI: {e}"
                insights = None

        return render_template("dashboard.html", filename=filename, ai_summary=summary, ai_insights=insights, txt_preview=content[:2000])


if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0')
