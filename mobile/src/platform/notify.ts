// Telefona yerel bildirim ve arka plan denetimi. Google/Firebase hesabı yok: telefon muhasebecinin bilgisayarına kendisi sorar.
import * as BackgroundTask from 'expo-background-task';
import * as Notifications from 'expo-notifications';
import * as TaskManager from 'expo-task-manager';
import { Platform } from 'react-native';
import { AD } from '../core/i18n.ts';

const TASK = 'haber-denetimi'; const CHANNEL = 'haberler';
const EVERY_MIN = 30; // Android'in alt sınırı 15 dakika; pil tasarrufu daha da geciktirebilir

/** Dosya yüklenirken bir kez çağrılır (index.ts): arka planda ekran açılmadan da tanımlı olmalı. */
export function defineNewsTask(run: () => Promise<void>): void {
  Notifications.setNotificationHandler({ handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: false, shouldSetBadge: false }) });
  TaskManager.defineTask(TASK, async () => { try { await run(); return BackgroundTask.BackgroundTaskResult.Success; } catch { return BackgroundTask.BackgroundTaskResult.Failed; } });
}
export async function canNotify(): Promise<boolean> { try { return (await Notifications.getPermissionsAsync()).granted; } catch { return false; } }
/** 'ask': sorulabilir, 'on': açık, 'off': kullanıcı kapatmış (yalnız telefon ayarından açılır) */
export async function notifyState(): Promise<'ask' | 'on' | 'off'> { try { const p = await Notifications.getPermissionsAsync(); return p.granted ? 'on' : p.canAskAgain ? 'ask' : 'off'; } catch { return 'off'; } }
export async function askNotify(channelName: string): Promise<boolean> {
  if (Platform.OS === 'android') await Notifications.setNotificationChannelAsync(CHANNEL, { name: channelName, importance: Notifications.AndroidImportance.DEFAULT });
  return (await Notifications.requestPermissionsAsync()).granted;
}
export async function showNews(id: string, title: string, body: string): Promise<void> {
  if (Platform.OS === 'android') await Notifications.setNotificationChannelAsync(CHANNEL, { name: AD, importance: Notifications.AndroidImportance.DEFAULT });
  await Notifications.scheduleNotificationAsync({ identifier: id, content: { title, body }, trigger: Platform.OS === 'android' ? { channelId: CHANNEL } as Notifications.ChannelAwareTriggerInput : null });
}
export async function clearShown(): Promise<void> { await Notifications.dismissAllNotificationsAsync().catch(() => {}); }
export async function startBackground(): Promise<void> { try { if (!(await TaskManager.isTaskRegisteredAsync(TASK))) await BackgroundTask.registerTaskAsync(TASK, { minimumInterval: EVERY_MIN }); } catch { /* arka plan kısıtlı: uygulama açıkken denetim sürer */ } }
export async function stopBackground(): Promise<void> { try { if (await TaskManager.isTaskRegisteredAsync(TASK)) await BackgroundTask.unregisterTaskAsync(TASK); } catch { /* kayıtlı değildi */ } }
