#!/bin/sh
# Copie l'application signée à la racine du site et vérifie sa signature : outils/publie-apk.sh FICHIER.apk
set -e
B=$(ls -d "$ANDROID_HOME"/build-tools/* | tail -1)
"$B/apksigner" verify --print-certs "$1" | grep -q 979aba8f8f4a138adce0b41fd2928d14a80a3937e1cc65d4a0c62291bbd172ee || { echo "signature inattendue"; exit 1; }
cp "$1" La-Carte.apk; sha256sum La-Carte.apk
