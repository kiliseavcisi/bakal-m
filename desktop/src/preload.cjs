'use strict';
// Büro paneline yalnız üç kapı açar: seçilen dili bildirmek, ATK penceresini açmak ve oradan gelen "numarayı kaydet" isteğini duymak.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('masaustu', { dilIlk: (process.argv.find((a) => a.startsWith('--panel-dil=')) || '').slice(12), dil: (l) => ipcRenderer.send('dil', l), atkAc: (job, bytes) => ipcRenderer.invoke('atk:ac', job, bytes), atkNumara: (fn) => { ipcRenderer.removeAllListeners('atk:numara'); ipcRenderer.on('atk:numara', (_e, x) => fn(x)); } });
