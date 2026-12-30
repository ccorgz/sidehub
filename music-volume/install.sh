#!/bin/bash
# Compila e instala o "Volume da Música" em ~/Applications. Pode rodar de novo para atualizar.
set -e
cd "$(dirname "$0")"
APP="$HOME/Applications/Volume da Música.app"
pkill -x VolumeMusica 2>/dev/null || true
mkdir -p "$APP/Contents/MacOS"
cp Info.plist "$APP/Contents/Info.plist"
swiftc -O -swift-version 5 VolumeMusica.swift -o "$APP/Contents/MacOS/VolumeMusica.novo"
mv -f "$APP/Contents/MacOS/VolumeMusica.novo" "$APP/Contents/MacOS/VolumeMusica"
# requisito pelo identificador: a permissão continua valendo depois de recompilar
codesign --force --sign - --identifier com.claude-alerta.volume-musica -r='designated => identifier "com.claude-alerta.volume-musica"' "$APP"
echo "Instalado em $APP"
