import { requireOptionalNativeModule } from 'expo-modules-core';

export type NativeAttestationModule = {
  hasHardwareKey(): boolean;
  deleteHardwareKey(): boolean;
  generateAttestedKey(challenge: string): string[];
  signPop(message: string): string;
};

export function getSgipKeyAttestationModule(): NativeAttestationModule | null {
  try {
    return requireOptionalNativeModule<NativeAttestationModule>('SgipKeyAttestation');
  } catch {
    return null;
  }
}
