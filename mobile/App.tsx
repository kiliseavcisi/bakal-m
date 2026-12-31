import AsyncStorage from '@react-native-async-storage/async-storage';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { CodeScreen } from './src/screens/CodeScreen.tsx';
import { MainScreen } from './src/screens/MainScreen.tsx';
import { SetupScreen } from './src/screens/SetupScreen.tsx';
import { LangCtx } from './src/screens/parts.tsx';
import { pickLang, type Lang } from './src/core/i18n.ts';
import { restore } from './src/session.ts';

const phoneLocale = (): string | undefined => { try { return Intl.DateTimeFormat().resolvedOptions().locale; } catch { return undefined; } };

type Step = 'loading' | 'setup' | 'code' | 'main';

export default function App() {
  const [step, setStep] = useState<Step>('loading');
  const [given, setGiven] = useState<{ username: string; password: string } | null>(null); // yapıştırılan mesajdan; yalnız bellekte
  const [ended, setEnded] = useState(false);
  const route = async () => {
    const r = await restore();
    setStep(!r.server ? 'setup' : !r.hasToken ? 'code' : 'main');
  };
  const [lang, setLangState] = useState<Lang>(pickLang(null, phoneLocale()));
  const setLang = (l: Lang) => { setLangState(l); void AsyncStorage.setItem('dil', l).catch(() => {}); };
  useEffect(() => { void AsyncStorage.getItem('dil').then((v) => setLangState(pickLang(v, phoneLocale()))).catch(() => {}); void route(); }, []);
  return (
    <LangCtx.Provider value={{ lang, setLang }}>
    <View style={{ flex: 1, backgroundColor: '#fff' }}>
      <StatusBar style="dark" />
      {step === 'loading' ? <ActivityIndicator style={{ marginTop: 120 }} /> : null}
      {step === 'setup' ? <SetupScreen onDone={(g) => { setGiven(g); setStep('code'); }} /> : null}
      {step === 'code' ? <CodeScreen given={given} ended={ended} onDone={() => { setGiven(null); setEnded(false); setStep('main'); }} onBack={() => setStep('setup')} /> : null}
      {step === 'main' ? <MainScreen onLoggedOut={(x) => { setEnded(x === true); void route(); }} /> : null}
    </View>
    </LangCtx.Provider>
  );
}
