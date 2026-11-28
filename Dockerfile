FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# libgomp1: biblioteca OpenMP usada por OpenCV/onnxruntime em algumas versões (análise visual local).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    # Falha o build cedo se a análise visual local não conseguir carregar (modelos de OCR já vêm no pacote).
    && python -c "import cv2, onnxruntime, rapidocr, PIL, pypdf; print('analise visual local: ok')"

COPY app.py local_classifier.py explanation.py uploads.py multimodal.py story_files.py ./
COPY visual ./visual
COPY distribution ./distribution
COPY templates ./templates
COPY static ./static

EXPOSE 5000
CMD ["waitress-serve", "--listen=0.0.0.0:5000", "app:app"]
