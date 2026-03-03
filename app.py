from fastapi import FastAPI, UploadFile, File, Request, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from typing import List
import shutil
import uuid
import os
import zipfile

from parser_engine import process_pdf

app = FastAPI()
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return """
    <div style='font-family:Arial; padding:40px;'>
        <h2>Privacy Policy</h2>
        <p>
            We do not store uploaded bank statements.
            Files are processed temporarily and deleted immediately after conversion.
        </p>
        <p>No data is saved on our servers.</p>
        <a href="/">Back</a>
    </div>
    """


@app.post("/convert")
async def convert_pdf(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...)
):

    temp_files = []

    try:
        if len(files) != 1:
            raise Exception("Metadata preview works for single file only.")

        file = files[0]

        if not file.filename.lower().endswith(".pdf"):
            raise Exception("Only PDF files are allowed.")

        contents = await file.read()
        if len(contents) > 10 * 1024 * 1024:
            raise Exception("File too large. Maximum size allowed is 10MB.")

        file.file.seek(0)

        base_name = os.path.splitext(file.filename)[0]

        temp_pdf = f"temp_{uuid.uuid4()}.pdf"
        temp_output = f"{base_name}_{uuid.uuid4()}.xlsx"

        with open(temp_pdf, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        temp_files.append(temp_pdf)

        result = process_pdf(temp_pdf)

        df = result["df"]
        bank_name = result["bank"]
        confidence = result["confidence"]
        transaction_count = len(df)

        df.to_excel(temp_output, index=False)
        temp_files.append(temp_output)

        return JSONResponse({
            "bank": bank_name,
            "transactions": transaction_count,
            "confidence": f"{round(confidence * 100)}%",
            "download_file": temp_output
        })

    except Exception as e:

        for path in temp_files:
            if os.path.exists(path):
                os.remove(path)

        return JSONResponse(
            {"error": str(e)},
            status_code=400
        )


@app.get("/download/{filename}")
async def download_file(filename: str, background_tasks: BackgroundTasks):

    if not os.path.exists(filename):
        return HTMLResponse("<h3>File not found</h3>", status_code=404)

    background_tasks.add_task(os.remove, filename)

    return FileResponse(
        path=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000)