#!/bin/sh
# Первый запуск: загружаем и включаем процесс. Дальше правки в n8n сохраняются в томе и не затираются.
if [ ! -f /home/node/.n8n/imported ]; then
  n8n import:workflow --input=/import/documents.json && n8n publish:workflow --id=s2pDocuments0001 && touch /home/node/.n8n/imported
fi
exec n8n start
