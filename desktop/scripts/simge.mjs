// Windows programının simgesi ve adı (docs/AD.md, Logo). Wine gerekmez; imzalanmadan önce çağrılır.
import * as ResEdit from 'resedit';

export function brandExe(exe, ico, name, version) {
  const icons = ResEdit.Data.IconFile.from(ico).icons.map((i) => i.data);
  if (!icons.length) throw new Error('simge dosyası boş');
  const pe = ResEdit.NtExecutable.from(exe); const res = ResEdit.NtExecutableResource.from(pe);
  const groups = ResEdit.Resource.IconGroupEntry.fromEntries(res.entries); const vers = ResEdit.Resource.VersionInfo.fromEntries(res.entries);
  if (!groups.length || !vers.length) throw new Error('programda simge ya da sürüm bilgisi yok');
  ResEdit.Resource.IconGroupEntry.replaceIconsForResource(res.entries, groups[0].id, groups[0].lang, icons);
  for (const v of vers) {
    const n = version.split('.').map(Number); v.setFileVersion(n[0], n[1], n[2], 0); v.setProductVersion(n[0], n[1], n[2], 0);
    for (const l of v.getAllLanguagesForStringValues()) v.setStringValues(l, { ProductName: name, FileDescription: name, InternalName: name, OriginalFilename: `${name}.exe`, CompanyName: name, FileVersion: version, ProductVersion: version });
    v.outputToResourceEntries(res.entries);
  }
  res.outputResource(pe); const out = Buffer.from(pe.generate());
  // Geri oku: simge ve ad gerçekten yazılmış mı
  const back = ResEdit.NtExecutableResource.from(ResEdit.NtExecutable.from(out)); const g = ResEdit.Resource.IconGroupEntry.fromEntries(back.entries)[0];
  const v = ResEdit.Resource.VersionInfo.fromEntries(back.entries)[0]; const l = v.getAllLanguagesForStringValues()[0];
  if (g.icons.length !== icons.length || v.getStringValues(l).ProductName !== name) throw new Error('yazılan simge geri okunamadı');
  return out;
}
