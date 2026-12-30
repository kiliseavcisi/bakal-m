'use strict';
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('yonetim', { cagir: (ad, veri) => ipcRenderer.invoke('is', ad, veri), kilitlendi: (fn) => ipcRenderer.on('kilitlendi', () => fn()) });
