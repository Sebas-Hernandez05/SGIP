import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import { type MobileReportAuth } from './reportes';

export async function resolveMobileReportAuth(): Promise<MobileReportAuth | null> {
  if (Platform.OS === 'web') return { canal: 'web' };
  const token = await SecureStore.getItemAsync('sgip.session', {
    keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
  });
  return token ? { canal: 'movil', token } : null;
}
