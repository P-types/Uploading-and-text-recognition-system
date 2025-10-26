from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, Column, Integer, String, Text
from sqlalchemy.orm import declarative_base, sessionmaker
import shutil, os, requests

app = FastAPI(title="Timetable OCR Upload API")


app.mount("/static", StaticFiles(directory="static"), name="static")

DATABASE_URL = "mysql+pymysql://root:mybag468@localhost/timetable_db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

class Timetable(Base):
    __tablename__ = "timetable"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    recognized_text = Column(Text, nullable=False)

Base.metadata.create_all(bind=engine)

OCR_SPACE_API_KEY = "K82401013188957"
OCR_SPACE_API_URL = "https://api.ocr.space/parse/image"

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    content = """
    <html>
    <head>
        <title>Upload Timetable</title>
        <link href="/static/style.css" rel="stylesheet">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
    </head>
    <body>
        <div class="centered-container">
          <div class="upload-box">
            <h2>Upload Timetable</h2>
            <p>Upload a PDF or image file to extract text using OCR.space AI API.</p>
            <form action="/upload_ocr/" enctype="multipart/form-data" method="post">
                <input name="file" type="file" accept="image/*,.pdf" required>
                <input type="submit" value="Upload & Extract Text">
                <input type="reset" value="Clear">
            </form>
            <div class="footer">Developed using FastAPI & OCR.space API</div>
          </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=content)

@app.post("/upload_ocr/")
async def upload_and_ocr(file: UploadFile = File(...)):
    filename = file.filename
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        with open(file_path, "rb") as f:
            files = {"file": (filename, f)}
            data = {"apikey": OCR_SPACE_API_KEY, "language": "eng"}
            response = requests.post(OCR_SPACE_API_URL, files=files, data=data)
            response.raise_for_status()
            result = response.json()
            if result.get("IsErroredOnProcessing"):
                return JSONResponse({"error": result.get("ErrorMessage")}, status_code=400)
            parsed_results = result.get("ParsedResults", [])
            recognized_text = "\n".join([r.get("ParsedText", "") for r in parsed_results])
    except Exception as e:
        return JSONResponse({"error": f"OCR API request failed: {e}"}, status_code=400)

    db = SessionLocal()
    record = Timetable(filename=filename, recognized_text=recognized_text.strip())
    db.add(record)
    db.commit()
    db.refresh(record)
    db.close()

    return JSONResponse({
        "message": "File uploaded and text extracted successfully!",
        "filename": filename,
        "recognized_text": recognized_text.strip(),
    })

@app.get("/timetables/")
async def fetch_all_records():
    db = SessionLocal()
    records = db.query(Timetable).all()
    db.close()
    return [{"id": r.id, "filename": r.filename, "recognized_text": r.recognized_text} for r in records]
