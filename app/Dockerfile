# Demo kapsayıcısı: Node 22 (TypeScript'i doğrudan çalıştırır); okuma motoru npm ve scripts/model-indir.mjs ile gelir
FROM node:22-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
COPY public ./public
COPY samples ./samples
COPY scripts ./scripts
RUN npm run model
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000 DATA_DIR=/data
# HTTPS'i barındırıcının vekili sağlar; TRUST_PROXY=1 verilmezse sunucu başlamaz. Yedek için ayrı disk bağlayıp BACKUP_DIR verin.
VOLUME ["/data"]
EXPOSE 3000
# Demo: kök kullanıcı (Render/Fly diskleri root sahipli bağlanır). V2: root olmayan kullanıcı + disk izinleri.
CMD ["node", "src/server.ts"]
