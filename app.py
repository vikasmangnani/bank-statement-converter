from fastapi import FastAPI, UploadFile, File, Request, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from typing import List
import shutil
import uuid
import os
import zipfile

from parser_engine import process_pdf

app = FastAPI()

templates = Jinja2Templates(directory="templates")


# -------------------------
# Home Page
# -------------------------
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
        <p>
            No data is saved on our servers.
        </p>
        <a href="/">Back</a>
    </div>
    """


# -------------------------
# Convert Route (Production Safe)
# -------------------------
@app.post("/convert")
async def convert_pdf(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...)
):

    temp_pdfs = []
    temp_outputs = []
    zip_name = None

    try:

        output_files = []

        for file in files:

            # Validate file type
            if not file.filename.lower().endswith(".pdf"):
                raise Exception("Only PDF files are allowed.")

            # Validate file size (max 10MB)
            contents = await file.read()
            if len(contents) > 10 * 1024 * 1024:
                raise Exception("File too large. Maximum size allowed is 10MB.")

            file.file.seek(0)

            original_filename = file.filename
            base_name = os.path.splitext(original_filename)[0]

            temp_pdf = f"temp_{uuid.uuid4()}.pdf"
            temp_output = f"temp_{uuid.uuid4()}.xlsx"

            # Save uploaded PDF
            with open(temp_pdf, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            temp_pdfs.append(temp_pdf)

            # Process PDF
            df = process_pdf(temp_pdf)
            df.to_excel(temp_output, index=False)

            temp_outputs.append(temp_output)
            output_files.append((temp_output, f"{base_name}.xlsx"))

        # -----------------------------
        # SINGLE FILE → Direct Excel
        # -----------------------------
        if len(output_files) == 1:

            temp_output, download_name = output_files[0]

            # Delete after response is sent
            background_tasks.add_task(os.remove, temp_output)
            background_tasks.add_task(os.remove, temp_pdfs[0])

            return FileResponse(
                path=temp_output,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                filename=download_name
            )

        # -----------------------------
        # MULTIPLE FILES → ZIP
        # -----------------------------
        zip_name = f"converted_{uuid.uuid4()}.zip"

        with zipfile.ZipFile(zip_name, "w") as zipf:
            for temp_output, download_name in output_files:
                zipf.write(temp_output, download_name)

        # Schedule cleanup
        for temp_output in temp_outputs:
            background_tasks.add_task(os.remove, temp_output)

        for temp_pdf in temp_pdfs:
            background_tasks.add_task(os.remove, temp_pdf)

        background_tasks.add_task(os.remove, zip_name)

        return FileResponse(
            path=zip_name,
            media_type="application/zip",
            filename="converted_statements.zip"
        )

    except Exception as e:

        # 🔥 Immediate cleanup on failure
        for path in temp_pdfs + temp_outputs:
            if os.path.exists(path):
                os.remove(path)

        if zip_name and os.path.exists(zip_name):
            os.remove(zip_name)

        return HTMLResponse(
            content=f"<h3 style='color:red;text-align:center;'>Error: {str(e)}</h3><br><div style='text-align:center;'><a href='/'>Go Back</a></div>",
            status_code=500
        )
        
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000)