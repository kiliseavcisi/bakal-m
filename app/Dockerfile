# Demo kapsayıcısı: Node 22 (TypeScript'i doğrudan çalıştırır) + Tesseract OCR (eng/sqi/tur) + poppler (PDF → görüntü)
FROM node:22-bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-sqi tesseract-ocr-tur poppler-utils \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
COPY public ./public
COPY samples ./samples
COPY scripts ./scripts
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000 DATA_DIR=/data
# HTTPS'i barındırıcının vekili sağlar; TRUST_PROXY=1 verilmezse sunucu başlamaz. Yedek için ayrı disk bağlayıp BACKUP_DIR verin.
VOLUME ["/data"]
EXPOSE 3000
# Demo: kök kullanıcı (Render/Fly diskleri root sahipli bağlanır). V2: root olmayan kullanıcı + disk izinleri.
CMD ["node", "src/server.ts"]
