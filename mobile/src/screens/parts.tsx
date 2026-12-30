import { createContext, useContext } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { AD, tr, type Lang } from '../core/i18n.ts';
import { C } from '../theme.ts';
import { s } from './styles.ts';

export const LangCtx = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: 'sq', setLang: () => {} });
export function useT(): { lang: Lang; t: (x: string) => string } { const { lang } = useContext(LangCtx); return { lang, t: (x) => tr(lang, x) }; }

const TONE = { ok: [C.ok, C.okBg], warn: [C.warn, C.warnBg], err: [C.err, C.errBg] } as const;
export type Tone = keyof typeof TONE;
export function Pill({ tone, text }: { tone: Tone; text: string }) { return <View style={[s.pill, { backgroundColor: TONE[tone][1] }]}><Text style={[s.pillT, { color: TONE[tone][0] }]}>{text}</Text></View>; }
export function Msg({ tone, text }: { tone: Tone; text: string }) { return <View style={[s.msg, { backgroundColor: TONE[tone][1] }]} accessibilityRole="alert"><Text style={{ color: TONE[tone][0], fontSize: 16, lineHeight: 22, fontWeight: '500' }}>{text}</Text></View>; }
/** Logo; resim açılmazsa ekran okuyucu adı okur (docs/AD.md). */
export const Logo = () => <Image source={require('../../assets/logo.png')} style={{ width: 102, height: 30 }} resizeMode="contain" accessibilityLabel={AD} />;
export function LangSwitch() {
  const { lang, setLang } = useContext(LangCtx);
  return <View style={s.lang}>{([['sq', 'Shqip'], ['tr', 'Türkçe'], ['en', 'English']] as const).map(([k, n]) => (
    <Pressable key={k} style={[s.langB, lang === k && { backgroundColor: C.soft }]} onPress={() => setLang(k)} accessibilityRole="button" accessibilityState={{ selected: lang === k }}><Text style={{ fontSize: 15, fontWeight: '600', color: lang === k ? C.softInk : C.muted }}>{n}</Text></Pressable>))}</View>;
}
