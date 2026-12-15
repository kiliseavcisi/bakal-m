import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { CodeScreen } from './src/screens/CodeScreen.tsx';
import { MainScreen } from './src/screens/MainScreen.tsx';
import { SetupScreen } from './src/screens/SetupScreen.tsx';
import { restore } from './src/session.ts';

type Step = 'loading' | 'setup' | 'code' | 'main';

export default function App() {
  const [step, setStep] = useState<Step>('loading');
  const route = async () => {
    const r = await restore();
    setStep(!r.server ? 'setup' : !r.hasToken ? 'code' : 'main');
  };
  useEffect(() => { void route(); }, []);
  return (
    <View style={{ flex: 1 }}>
      <StatusBar style="dark" />
      {step === 'loading' ? <ActivityIndicator style={{ marginTop: 120 }} /> : null}
      {step === 'setup' ? <SetupScreen onDone={() => setStep('code')} /> : null}
      {step === 'code' ? <CodeScreen onDone={() => setStep('main')} onBack={() => setStep('setup')} /> : null}
      {step === 'main' ? <MainScreen onLoggedOut={() => void route()} /> : null}
    </View>
  );
}
