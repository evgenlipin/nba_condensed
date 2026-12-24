FROM python:3.12.11-slim-bookworm

RUN printf 'Acquire::Retries "10";\nAcquire::http::Proxy "false";\n' > /etc/apt/apt.conf.d/80-net \
    && apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg intel-media-va-driver mesa-va-drivers vainfo libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* && apt-get clean

COPY docker/analyze-requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
WORKDIR /project
