'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const OK = ['atk:hazir', 'atk:yerlestir', 'atk:klasor', 'atk:tarayici', 'atk:bas', 'atk:kaydet'];
contextBridge.exposeInMainWorld('atk', { yap: (n) => { if (OK.includes(n)) ipcRenderer.send(n); }, durum: (fn) => ipcRenderer.on('atk:durum', (_e, s) => fn(s)) });
