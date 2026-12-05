import { Link, useFocusEffect } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ComponentRef } from 'react';
import { AccessibilityInfo, ActivityIndicator, AppState, Keyboard, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { createSessionClient, sessionDeadline, type Session } from '@/services/session';

const tokenKey = 'sgip.session';
const keyOptions = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };
const sessionClient = createSessionClient(Platform.OS === 'web' ? { canal: 'web' } : {
  canal: 'movil',
  store: {
    read: () => SecureStore.getItemAsync(tokenKey, keyOptions),
    save: (token) => SecureStore.setItemAsync(tokenKey, token, keyOptions),
    clear: () => SecureStore.deleteItemAsync(tokenKey, keyOptions),
  },
});

const roleNames: Readonly<Record<string, string>> = {
  ciudadano: 'Ciudadanía',
  funcionario: 'Funcionario',
  cuadrilla: 'Cuadrilla',
  administrador: 'Administrador',
};

export default function SignInScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [checking, setChecking] = useState(true);
  const [busy, setBusy] = useState(false);
  const [retryCheck, setRetryCheck] = useState(false);
  const [problem, setProblem] = useState('');
  const [notice, setNotice] = useState('');
  const emailInput = useRef<ComponentRef<typeof TextInput>>(null);
  const passwordInput = useRef<ComponentRef<typeof TextInput>>(null);
  const working = useRef(false);

  const reportError = useCallback((error: unknown) => {
    const text = error instanceof Error ? error.message : 'No pudimos comprobar tu sesión. Intenta de nuevo.';
    setProblem(text);
    AccessibilityInfo.announceForAccessibility(text);
  }, []);

  const checkSession = useCallback(async () => {
    if (working.current) return;
    working.current = true;
    setChecking(true);
    setSession(null);
    setProblem('');
    setRetryCheck(false);
    try {
      setSession(await sessionClient.restore());
    } catch (error) {
      reportError(error);
      setRetryCheck(true);
    } finally {
      setChecking(false);
      working.current = false;
    }
  }, [reportError]);

  useFocusEffect(useCallback(() => {
    void checkSession();
    let previousState = AppState.currentState;
    const listener = AppState.addEventListener('change', (state) => {
      if (state === 'active' && previousState !== 'active') void checkSession();
      previousState = state;
    });
    return () => listener.remove();
  }, [checkSession]));

  useEffect(() => {
    if (!session) return;
    const timeout = setTimeout(() => {
      setSession(null);
      setNotice('Tu sesión venció. Ingresa de nuevo.');
    }, Math.max(0, sessionDeadline(session) - Date.now()));
    return () => clearTimeout(timeout);
  }, [session]);

  async function submit() {
    if (working.current) return;
    setNotice('');
    setProblem('');
    const correo = email.trim().toLowerCase();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) {
      emailInput.current?.focus();
      reportError(new Error('Escribe un correo válido.'));
      return;
    }
    if (!password) {
      passwordInput.current?.focus();
      reportError(new Error('Escribe tu contraseña.'));
      return;
    }
    working.current = true;
    setBusy(true);
    setRetryCheck(false);
    try {
      setSession(await sessionClient.signIn({ correo, contrasena: password }));
      setPassword('');
      setShowPassword(false);
      Keyboard.dismiss();
      AccessibilityInfo.announceForAccessibility('Ingresaste a SGIP.');
    } catch (error) {
      reportError(error);
    } finally {
      setBusy(false);
      working.current = false;
    }
  }

  async function signOut() {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setProblem('');
    try {
      await sessionClient.signOut();
      setSession(null);
      setNotice('Sesión cerrada.');
      AccessibilityInfo.announceForAccessibility('Sesión cerrada.');
    } catch (error) {
      reportError(error);
    } finally {
      setBusy(false);
      working.current = false;
    }
  }

  return (
    <SafeAreaView style={styles.safe}>
      <View style={styles.header}>
        <View style={styles.brandRow} accessible accessibilityLabel="SGIP, Sistema de Gestión de Incidencias en Pereira">
          <View style={styles.logo}><Text style={styles.logoText}>↗</Text></View>
          <Text style={styles.brand}>SGIP</Text>
        </View>
        <Text style={styles.headerCaption}>Pereira</Text>
      </View>
      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <View style={styles.card}>
            {!session && <View style={styles.modes}>
              <View style={styles.mode}><Text style={styles.modeText}>Ingresar</Text></View>
              <Link href="/" asChild>
                <Pressable accessibilityRole="link" disabled={busy} style={styles.secondary}>
                  <Text style={styles.secondaryText}>Crear cuenta</Text>
                </Pressable>
              </Link>
            </View>}
            <Text style={styles.eyebrow}>{session ? 'MI CUENTA' : 'BIENVENIDO DE NUEVO'}</Text>
            <Text accessibilityRole="header" style={styles.title}>{session ? `Hola, ${session.usuario.nombre}` : 'Tu ciudad te espera'}</Text>
            {checking ? <View accessibilityLiveRegion="polite" style={styles.checking}>
              <ActivityIndicator color="#17634e" />
              <Text style={styles.intro}>Comprobando sesión…</Text>
            </View> : session ? <>
              <Text style={styles.intro}>{roleNames[session.usuario.rol] ?? session.usuario.rol} · {session.usuario.correo}</Text>
              {session.usuario.rol === 'ciudadano' && (
                <Link href={'/reportes' as never} asChild>
                  <Pressable style={StyleSheet.flatten([styles.secondary, { marginBottom: 12 }])}>
                    <Text style={styles.secondaryText}>Mis reportes urbanos</Text>
                  </Pressable>
                </Link>
              )}
              {session.usuario.rol === 'cuadrilla' && (
                <Link href={'/ordenes' as never} asChild>
                  <Pressable style={StyleSheet.flatten([styles.secondary, { marginBottom: 12 }])}>
                    <Text style={styles.secondaryText}>Órdenes de mi cuadrilla</Text>
                  </Pressable>
                </Link>
              )}
              {(session.usuario.rol === 'ciudadano' || session.usuario.rol === 'cuadrilla') && (
                <Link href="/notificaciones" asChild>
                  <Pressable accessibilityRole="link" style={StyleSheet.flatten([styles.secondary, { marginBottom: 12 }])}>
                    <Text style={styles.secondaryText}>Notificaciones</Text>
                  </Pressable>
                </Link>
              )}
              {!!problem && <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={styles.problem}>{problem}</Text>}
              <Pressable accessibilityRole="button" accessibilityState={{ disabled: busy, busy }} disabled={busy}
                onPress={() => void signOut()} style={[styles.primary, busy && styles.disabled]}>
                <Text style={styles.primaryText}>{busy ? 'Cerrando sesión…' : 'Cerrar sesión'}</Text>
              </Pressable>
            </> : <>
              <Text style={styles.intro}>Ingresa para continuar en SGIP.</Text>
              {!!notice && <Text accessibilityLiveRegion="polite" style={styles.notice}>{notice}</Text>}
              <Text style={styles.label}>Correo electrónico *</Text>
              <TextInput
                ref={emailInput}
                accessibilityLabel="Correo electrónico"
                style={styles.input}
                value={email}
                onChangeText={setEmail}
                editable={!busy}
                autoCapitalize="none"
                autoCorrect={false}
                autoComplete="email"
                keyboardType="email-address"
                returnKeyType="next"
                submitBehavior="submit"
                onSubmitEditing={() => passwordInput.current?.focus()}
              />
              <Text style={styles.label}>Contraseña *</Text>
              <View style={styles.passwordRow}>
                <TextInput
                  ref={passwordInput}
                  accessibilityLabel="Contraseña"
                  style={[styles.input, styles.flex]}
                  value={password}
                  onChangeText={setPassword}
                  editable={!busy}
                  secureTextEntry={!showPassword}
                  autoCapitalize="none"
                  autoCorrect={false}
                  autoComplete="current-password"
                  returnKeyType="go"
                  onSubmitEditing={() => void submit()}
                />
                <Pressable accessibilityRole="button" accessibilityLabel={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  disabled={busy} onPress={() => setShowPassword(!showPassword)} style={styles.secondary}>
                  <Text style={styles.secondaryText}>{showPassword ? 'Ocultar' : 'Mostrar'}</Text>
                </Pressable>
              </View>
              {!!problem && <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={styles.problem}>{problem}</Text>}
              {retryCheck && <Pressable accessibilityRole="button" disabled={busy} onPress={() => void checkSession()} style={styles.secondary}>
                <Text style={styles.secondaryText}>Comprobar sesión de nuevo</Text>
              </Pressable>}
              <Pressable accessibilityRole="button" accessibilityState={{ disabled: busy, busy }} disabled={busy}
                onPress={() => void submit()} style={[styles.primary, busy && styles.disabled]}>
                <Text style={styles.primaryText}>{busy ? 'Ingresando…' : 'Ingresar'}</Text>
              </Pressable>
            </>}
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f3f5f0' },
  flex: { flex: 1 },
  header: { paddingHorizontal: 20, paddingVertical: 16, backgroundColor: '#fff', borderBottomWidth: 1, borderBottomColor: '#dce4dc', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  logo: { width: 36, height: 36, borderRadius: 12, backgroundColor: '#d8ec91', alignItems: 'center', justifyContent: 'center' },
  logoText: { color: '#173d35', fontSize: 24 },
  brand: { color: '#173d35', fontSize: 22, fontWeight: '800', letterSpacing: -1 },
  headerCaption: { color: '#60736d', fontSize: 13 },
  content: { flexGrow: 1, paddingHorizontal: 25, paddingTop: 29, paddingBottom: 32, alignItems: 'center' },
  card: { width: '100%', maxWidth: 490 },
  modes: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 20 },
  mode: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 16, paddingVertical: 10, borderRadius: 9, backgroundColor: '#173d35' },
  modeText: { color: '#fff', fontSize: 15, fontWeight: '600' },
  eyebrow: { color: '#17634e', fontSize: 11, fontWeight: '700', letterSpacing: 1.7, marginBottom: 8 },
  title: { color: '#173d35', fontSize: 26, lineHeight: 32, fontWeight: '700', marginBottom: 12 },
  intro: { color: '#60736d', fontSize: 15, lineHeight: 23, marginBottom: 20 },
  label: { color: '#173d35', fontWeight: '600', fontSize: 13, marginTop: 14, marginBottom: 7 },
  input: { minHeight: 46, minWidth: 0, paddingHorizontal: 12, paddingVertical: 11, borderRadius: 8, borderWidth: 1, borderColor: '#dce4dc', backgroundColor: '#fff', color: '#173d35', fontSize: 16 },
  passwordRow: { flexDirection: 'row', alignItems: 'stretch', gap: 8 },
  secondary: { minHeight: 44, paddingHorizontal: 14, paddingVertical: 10, justifyContent: 'center', alignItems: 'center', borderRadius: 9, borderWidth: 1, borderColor: '#dce4dc', backgroundColor: '#fff' },
  secondaryText: { color: '#173d35', fontWeight: '600', fontSize: 15 },
  primary: { minHeight: 48, justifyContent: 'center', alignItems: 'center', paddingHorizontal: 16, paddingVertical: 12, marginTop: 18, borderRadius: 9, backgroundColor: '#17634e' },
  primaryText: { color: '#fff', fontWeight: '600', fontSize: 15 },
  disabled: { opacity: 0.5 },
  checking: { flexDirection: 'row', alignItems: 'flex-start', gap: 8 },
  problem: { color: '#a43833', backgroundColor: '#fce8e4', borderRadius: 9, padding: 14, marginVertical: 12 },
  notice: { color: '#246344', backgroundColor: '#f1f6e6', borderRadius: 9, padding: 14 },
});
