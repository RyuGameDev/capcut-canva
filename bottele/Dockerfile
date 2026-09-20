# ==============================================================================
# Dockerfile: CapCut & Canva Automation Bot (Telegram Edition)
# Platform  : Linux x86_64 (amd64) - VPS Indonesia / Cloud Server
# Features  : Official Google Chrome, GOST Tunnel, Xvfb Virtual Display
# Author    : ryudev (ryujin)
# ==============================================================================

FROM python:3.10-slim-bookworm

# Hindari interaksi CLI saat instalasi paket
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    DISPLAY=:99

# 1. Update dan install dependensi sistem dasar, font, audio, dan Xvfb
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    curl \
    gzip \
    gnupg \
    ca-certificates \
    xvfb \
    x11-utils \
    fonts-liberation \
    fonts-noto-color-emoji \
    fonts-freefont-ttf \
    fonts-dejavu-core \
    libnss3 \
    libatk-bridge2.0-0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    procps \
    && rm -rf /var/lib/apt/lists/*

# 2. Install GOOGLE CHROME RESMI (Official Google Chrome x86_64 Stable)
RUN wget -q https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get update \
    && apt-get install -y --no-install-recommends ./google-chrome-stable_current_amd64.deb \
    && rm ./google-chrome-stable_current_amd64.deb \
    && rm -rf /var/lib/apt/lists/*

# 3. Install GOST Tunnel (GO Simple Tunnel v2.11.5 amd64)
RUN curl -sL https://github.com/ginuerzh/gost/releases/download/v2.11.5/gost-linux-amd64-2.11.5.gz | gzip -d > /usr/local/bin/gost \
    && chmod +x /usr/local/bin/gost

WORKDIR /app

# 4. Install dependensi Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5. Pastikan dependensi Playwright browser terpasang lengkap
RUN playwright install-deps

# 6. Salin source code project
COPY . .

# 7. Siapkan permissions entrypoint
RUN chmod +x /app/entrypoint.sh

# 8. Jalankan via entrypoint script
ENTRYPOINT ["/app/entrypoint.sh"]
