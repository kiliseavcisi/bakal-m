import { registerRootComponent } from 'expo';
import App from './App.tsx';
import { defineNewsTask } from './src/platform/notify.ts';
import { news } from './src/session.ts';
defineNewsTask(() => news());
registerRootComponent(App);
