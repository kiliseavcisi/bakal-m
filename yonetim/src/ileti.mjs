// Büroya gönderilecek hazır iletiler. Sayfa ve düğme adları büro programındakiyle aynı olmalı; test denetler.
const M = {
  tr: ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'],
  sq: ['janar', 'shkurt', 'mars', 'prill', 'maj', 'qershor', 'korrik', 'gusht', 'shtator', 'tetor', 'nëntor', 'dhjetor'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
};
export const dateText = (lang, d) => `${Number(d.slice(8))} ${M[lang][Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`;
const eur = (c) => `${Math.floor(c / 100)}${c % 100 ? ',' + String(c % 100).padStart(2, '0') : ''} €`;
export const LABELS = { tr: ['Ayarlar ve yedek', 'Abonelik kodu', 'Kodu kaydet'], sq: ['Cilësimet dhe kopjet', 'Kodi i abonimit', 'Ruaj kodin'], en: ['Settings and backup', 'Subscription code', 'Save code'] };
export function licenceMessage(lang, p) {
  const [page, box, btn] = LABELS[lang]; const a = dateText(lang, p.from); const b = dateText(lang, p.until);
  const t = {
    tr: `Merhaba, Defteri kodunuz hazır. Geçerli olduğu günler: ${a} - ${b} (son gün dahil).\n\nProgramda "${page}" sayfasını açın, aşağıdaki kodu "${box}" kutusuna yapıştırın ve "${btn}" düğmesine basın.`,
    sq: `Përshëndetje, kodi juaj për Defteri është gati. Vlen nga ${a} deri më ${b} (përfshirë ditën e fundit).\n\nHapni faqen "${page}" në program, ngjitni kodin më poshtë te "${box}" dhe shtypni "${btn}".`,
    en: `Hello, your Defteri code is ready. It is valid from ${a} to ${b} (last day included).\n\nOpen the "${page}" page in the program, paste the code below into "${box}" and press "${btn}".`,
  }[lang];
  return `${t}\n\n${p.code}\n`;
}
export function reminderMessage(lang, s) {
  const d = dateText(lang, s.until); const over = s.left < 0; const trial = s.state.startsWith('deneme'); const price = s.priceCents;
  const t = {
    tr: `Merhaba, Defteri ${trial ? 'deneme süreniz' : 'aboneliğiniz'} ${d} günü ${over ? 'bitti' : 'bitiyor'}. ${over ? 'Kayıtlarınız duruyor; görebilir ve indirebilirsiniz.' : 'Bitince kayıtlarınız durur, ama yeni kayıt giremezsiniz.'} Devam etmek için bize yazın.${price ? ` Yıllık ücret: ${eur(price)}.` : ''}`,
    sq: `Përshëndetje, ${trial ? 'periudha juaj e provës për Defteri' : 'abonimi juaj për Defteri'} ${over ? 'përfundoi' : 'përfundon'} më ${d}. ${over ? 'Të dhënat tuaja ruhen; mund t’i shihni dhe t’i shkarkoni.' : 'Pas kësaj të dhënat tuaja ruhen, por nuk mund të shtoni regjistrime të reja.'} Për të vazhduar, na shkruani.${price ? ` Çmimi vjetor: ${eur(price)}.` : ''}`,
    en: `Hello, your Defteri ${trial ? 'trial' : 'subscription'} ${over ? 'ended' : 'ends'} on ${d}. ${over ? 'Your records are safe; you can view and download them.' : 'After that your records stay available, but you cannot enter new ones.'} Contact us to continue.${price ? ` Yearly price: ${eur(price)}.` : ''}`,
  }[lang];
  return `${t}${s.no ? `\n\n${{ tr: 'Müşteri numaranız', sq: 'Numri juaj i klientit', en: 'Your customer number' }[lang]}: ${s.no}` : ''}\n`;
}
