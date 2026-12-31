'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const OK = ['atk:hazir', 'atk:yerlestir', 'atk:klasor', 'atk:tarayici', 'atk:bas', 'atk:kaydet', 'atk:ogret', 'atk:yeniden', 'atk:adim', 'atk:kurus', 'atk:doldur', 'atk:hatirla'];
contextBridge.exposeInMainWorld('atk', { yap: (n, a) => { if (OK.includes(n)) ipcRenderer.send(n, a); }, durum: (fn) => ipcRenderer.on('atk:durum', (_e, s) => fn(s)) });
