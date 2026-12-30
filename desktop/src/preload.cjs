'use strict';
// Büro paneline yalnız iki kapı açar: ATK penceresini açmak ve oradan gelen "numarayı kaydet" isteğini duymak.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('masaustu', { atkAc: (job, bytes) => ipcRenderer.invoke('atk:ac', job, bytes), atkNumara: (fn) => { ipcRenderer.removeAllListeners('atk:numara'); ipcRenderer.on('atk:numara', (_e, x) => fn(x)); } });
