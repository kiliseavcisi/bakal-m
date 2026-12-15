import { StyleSheet } from 'react-native';
import { C } from '../theme.ts';
export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg, padding: 20, paddingTop: 64, gap: 14 },
  h1: { fontSize: 24, fontWeight: '700', color: C.navy },
  p: { fontSize: 15, color: C.text, lineHeight: 21 },
  input: { backgroundColor: C.card, borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: 14, fontSize: 18, color: C.text },
  btn: { backgroundColor: C.green, borderRadius: 10, minHeight: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 16 },
  btnGhost: { backgroundColor: C.card, borderWidth: 1, borderColor: C.line, borderRadius: 10, minHeight: 48, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 16 },
  btnT: { color: '#fff', fontSize: 16, fontWeight: '600' },
  btnGT: { color: C.navy, fontSize: 16, fontWeight: '600' },
  dis: { opacity: 0.6 },
  err: { color: C.red, fontSize: 14 },
  link: { color: C.navy, textDecorationLine: 'underline', fontSize: 15, paddingVertical: 8 },
  card: { backgroundColor: C.card, borderRadius: 12, borderWidth: 1, borderColor: C.line, padding: 12, gap: 6 },
  row: { flexDirection: 'row', gap: 10 },
  small: { fontSize: 13, color: C.muted },
  h2: { fontSize: 17, fontWeight: '700', color: C.navy, marginTop: 6 },
});
