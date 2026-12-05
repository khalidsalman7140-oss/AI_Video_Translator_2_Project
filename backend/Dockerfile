FROM python:3.12-slim
<<<<<<< HEAD
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 OMP_NUM_THREADS=2 MODEL_DIR=/opt/models
=======
ENV LOW_MEMORY=1 CPU_THREADS=1 MAX_UPLOAD_MB=64 MAX_VIDEO_SECONDS=300 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 OMP_NUM_THREADS=2 MODEL_DIR=/opt/models
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak-ng fonts-noto-core fonts-noto-cjk libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY fetch_models.py routes.json ./
RUN python fetch_models.py
<<<<<<< HEAD
COPY main.py render_video.py youtube_source.py speech_quality.py ai_provider.py video_report.py ./
COPY web ./web
=======
COPY main.py render_video.py youtube_source.py speech_quality.py ai_provider.py video_report.py engine_router.py audio_engines.py studio_agents.py ./
COPY web ./web
COPY release ./release
>>>>>>> 589ed77 (Update AI_Video_Translator_2_Project)
RUN useradd --system --uid 10001 worker && chown -R 10001 /opt/models
USER 10001
EXPOSE 10000
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
