import * as ImagePicker from 'expo-image-picker';
import { Link, useFocusEffect } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useCallback, useState } from 'react';
import {
  AccessibilityInfo, ActivityIndicator, Alert, Image, Platform,
  Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import {
  acceptMySquadOrder, finishSquadActivity, generateIdempotencyKey, getMySquadOrderDetail, listMySquadOrders,
  pauseSquadActivity, resumeSquadActivity, squadEvidenceImageUrl, startSquadActivity,
  uploadSquadActivityEvidence,
  type EvidenceMoment, type MobileOrderDetail, type MobileOrderSummary,
} from '@/services/ordenes';
import { authHeaders, type MobileReportAuth } from '@/services/reportes';

const tokenKey = 'sgip.session';
const keyOptions = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

async function resolveAuth(): Promise<MobileReportAuth | null> {
  if (Platform.OS === 'web') return { canal: 'web' };
  const token = await SecureStore.getItemAsync(tokenKey, keyOptions);
  return token ? { canal: 'movil', token } : null;
}

function formatDate(iso: string) {
  try {
    return new Date(iso).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
  } catch {
    return iso;
  }
}

export default function OrdenesCuadrillaScreen() {
  const [sessionAuth, setSessionAuth] = useState<MobileReportAuth | null>(null);
  const [items, setItems] = useState<MobileOrderSummary[]>([]);
  const [detail, setDetail] = useState<MobileOrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uploadingId, setUploadingId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [pauseMotivo, setPauseMotivo] = useState<Record<string, string>>({});
  const [finishObs, setFinishObs] = useState<Record<string, string>>({});
  const [momentoByAct, setMomentoByAct] = useState<Record<string, EvidenceMoment>>({});
  const [pendingUpload, setPendingUpload] = useState<{
    ordenId: string;
    actividadId: string;
    momento: EvidenceMoment;
    form: FormData;
    key: string;
  } | null>(null);

  function announce(msg: string, isError = false) {
    if (isError) setError(msg);
    else setNotice(msg);
    AccessibilityInfo.announceForAccessibility(msg);
  }

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const auth = await resolveAuth();
      setSessionAuth(auth);
      if (!auth) {
        setError('Inicia sesión como cuadrilla para consultar tus órdenes asignadas.');
        setItems([]);
        return;
      }
      const res = await listMySquadOrders(auth);
      setItems(res.items);
    } catch (err) {
      announce(err instanceof Error ? err.message : 'No pudimos cargar las órdenes.', true);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(useCallback(() => {
    void loadOrders();
  }, [loadOrders]));

  async function openDetail(id: string) {
    if (!sessionAuth) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      setDetail(await getMySquadOrderDetail(sessionAuth, id));
    } catch (err) {
      announce(err instanceof Error ? err.message : 'No pudimos abrir la orden.', true);
    } finally {
      setBusy(false);
    }
  }

  function confirmAction(title: string, message: string, onConfirm: () => Promise<void>) {
    if (Platform.OS === 'web') {
      void onConfirm();
      return;
    }
    Alert.alert(title, message, [
      { text: 'Cancelar', style: 'cancel' },
      { text: 'Confirmar', onPress: () => { void onConfirm(); } },
    ]);
  }

  async function runOrderOp(op: (auth: MobileReportAuth, ordenId: string) => Promise<MobileOrderDetail>, msg: string) {
    if (!sessionAuth || !detail || busy) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const next = await op(sessionAuth, detail.id);
      setDetail(next);
      announce(msg);
      const list = await listMySquadOrders(sessionAuth);
      setItems(list.items);
    } catch (err) {
      announce(err instanceof Error ? err.message : 'No pudimos completar la operación.', true);
    } finally {
      setBusy(false);
    }
  }

  async function sendPendingEvidence(pending: {
    ordenId: string;
    actividadId: string;
    momento: EvidenceMoment;
    form: FormData;
    key: string;
  }) {
    if (!sessionAuth || busy) return;
    setError('');
    setNotice('');
    setBusy(true);
    setUploadingId(pending.actividadId);
    try {
      await uploadSquadActivityEvidence(sessionAuth, pending.ordenId, pending.actividadId, pending.form, pending.key);
      setPendingUpload(null);
      const updated = await getMySquadOrderDetail(sessionAuth, pending.ordenId);
      setDetail(updated);
      announce(`Evidencia (${pending.momento}) subida correctamente.`);
    } catch (err) {
      setPendingUpload(pending);
      announce(err instanceof Error ? err.message : 'Error al subir la evidencia. Puedes reintentar.', true);
    } finally {
      setBusy(false);
      setUploadingId(null);
    }
  }

  async function pickAndUploadEvidence(actividadId: string, useCamera: boolean) {
    if (!sessionAuth || !detail || busy) return;
    setError('');
    setNotice('');
    try {
      const perm = useCamera
        ? await ImagePicker.requestCameraPermissionsAsync()
        : await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (perm.status !== 'granted') {
        announce(
          useCamera
            ? 'Permiso de cámara denegado. Puedes habilitarlo en Ajustes o seleccionar una imagen desde galería.'
            : 'Permiso de galería denegado. Habilítalo en Ajustes para adjuntar una fotografía.',
          true,
        );
        return;
      }
      const pickerOpts: ImagePicker.ImagePickerOptions = {
        mediaTypes: ['images'],
        quality: 0.7,
        exif: false,
        preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
      };
      const res = useCamera
        ? await ImagePicker.launchCameraAsync(pickerOpts)
        : await ImagePicker.launchImageLibraryAsync(pickerOpts);
      if (res.canceled || !res.assets[0]) return;

      const asset = res.assets[0];
      const rawMime = (asset.mimeType ?? 'image/jpeg').toLowerCase();
      const mime = rawMime === 'image/jpg' ? 'image/jpeg' : rawMime;
      const name = asset.fileName ?? `campo_${Date.now()}.jpg`;
      const momento: EvidenceMoment = momentoByAct[actividadId] ?? 'durante';

      const fd = new FormData();
      fd.append('momento', momento);
      if (Platform.OS === 'web') {
        const fetchedBlob = await (await fetch(asset.uri)).blob();
        const uploadBlob = fetchedBlob.type && fetchedBlob.type !== 'application/octet-stream'
          ? fetchedBlob
          : fetchedBlob.slice(0, fetchedBlob.size, mime);
        fd.append('foto', uploadBlob, name);
      } else {
        fd.append('foto', { uri: asset.uri, name, type: mime } as unknown as Blob);
      }

      const pending = {
        ordenId: detail.id,
        actividadId,
        momento,
        form: fd,
        key: generateIdempotencyKey(),
      };
      setPendingUpload(pending);
      await sendPendingEvidence(pending);
    } catch (err) {
      announce(err instanceof Error ? err.message : 'Error al preparar la evidencia. Puedes reintentar.', true);
    }
  }

  return (
    <SafeAreaView style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.headerRow}>
          <Text accessibilityRole="header" style={styles.title}>Órdenes de cuadrilla</Text>
          <Link href="/notificaciones" asChild>
            <Pressable accessibilityRole="link" style={styles.linkBtn}>
              <Text style={styles.linkBtnText}>Notificaciones</Text>
            </Pressable>
          </Link>
          <Link href={'/ingresar' as never} asChild>
            <Pressable accessibilityRole="button" style={styles.linkBtn}>
              <Text style={styles.linkBtnText}>Mi sesión</Text>
            </Pressable>
          </Link>
        </View>

        {!!notice && <Text accessibilityLiveRegion="polite" style={styles.notice}>{notice}</Text>}
        {!!error && <Text accessibilityRole="alert" accessibilityLiveRegion="assertive" style={styles.error}>{error}</Text>}

        {loading && (
          <View style={styles.center}>
            <ActivityIndicator color="#17634e" />
            <Text style={styles.muted}>Cargando órdenes asignadas…</Text>
          </View>
        )}

        {!loading && !detail && (
          <View style={styles.section}>
            <View style={styles.rowBetween}>
              <Text style={styles.sectionTitle}>Bandeja asignada (UIM-05)</Text>
              <Pressable accessibilityRole="button" onPress={() => void loadOrders()} style={styles.secondaryBtn}>
                <Text style={styles.secondaryText}>Actualizar</Text>
              </Pressable>
            </View>
            {items.length === 0 ? (
              <Text style={styles.muted}>No tienes órdenes asignadas en este momento.</Text>
            ) : (
              items.map((item) => (
                <Pressable
                  key={item.id}
                  accessibilityRole="button"
                  accessibilityLabel={`Orden ${item.codigo}, prioridad ${item.prioridad_nombre}, estado ${item.estado_codigo}`}
                  onPress={() => void openDetail(item.id)}
                  style={styles.card}>
                  <View style={styles.rowBetween}>
                    <Text style={styles.cardCode}>{item.codigo}</Text>
                    <Text style={styles.badge}>Estado: {item.estado_codigo}</Text>
                  </View>
                  <Text style={styles.cardSub}>Reporte: {item.reporte_codigo} · Prioridad: {item.prioridad_nombre}</Text>
                  <Text style={styles.cardText}>{item.reporte_ubicacion}</Text>
                  <Text style={styles.muted}>Objetivo: {formatDate(item.fecha_objetivo)}</Text>
                </Pressable>
              ))
            )}
          </View>
        )}

        {!loading && detail && (
          <View style={styles.section}>
            <Pressable
              accessibilityRole="button"
              onPress={() => setDetail(null)}
              style={[styles.secondaryBtn, { alignSelf: 'flex-start', marginBottom: 10 }]}>
              <Text style={styles.secondaryText}>← Volver a la bandeja</Text>
            </Pressable>

            <View style={styles.card}>
              <Text style={styles.cardCode}>{detail.codigo} · Estado: {detail.estado_codigo}</Text>
              <Text style={styles.cardSub}>
                Reporte {detail.reporte_codigo} · Prioridad: {detail.prioridad_nombre}
              </Text>
              <Text style={styles.cardText}>{detail.reporte_ubicacion}</Text>
              <Text style={styles.muted}>Descripción: {detail.reporte_descripcion || 'Solo fotografía'}</Text>
              <Text style={styles.muted}>Recursos requeridos: {detail.recursos_requeridos}</Text>
              <Text style={styles.muted}>Fecha objetivo: {formatDate(detail.fecha_objetivo)}</Text>

              {detail.estado_codigo === 'asignada' && (
                <Pressable
                  accessibilityRole="button"
                  disabled={busy}
                  onPress={() => confirmAction(
                    'Aceptar orden de trabajo',
                    `¿Confirmas la aceptación de la orden ${detail.codigo}?`,
                    () => runOrderOp((a, id) => acceptMySquadOrder(a, id), `Orden ${detail.codigo} aceptada.`),
                  )}
                  style={[styles.primaryBtn, busy && styles.disabled, { marginTop: 12 }]}>
                  <Text style={styles.primaryText}>{busy ? 'Procesando…' : 'Aceptar orden'}</Text>
                </Pressable>
              )}
            </View>

            <Text style={[styles.sectionTitle, { marginTop: 10 }]}>Actividades en campo (UIM-06 / UIM-07)</Text>
            {detail.actividades.length === 0 ? (
              <Text style={styles.muted}>Esta orden no tiene actividades registradas.</Text>
            ) : (
              detail.actividades.map((act) => {
                const selectedMoment = momentoByAct[act.id] ?? 'durante';
                return (
                  <View key={act.id} style={styles.card}>
                    <View style={styles.rowBetween}>
                      <Text style={styles.cardCode}>{act.titulo}</Text>
                      <Text style={styles.badge}>Estado: {act.estado_codigo}</Text>
                    </View>
                    {!!act.descripcion && <Text style={styles.cardText}>{act.descripcion}</Text>}

                    {act.estado_codigo === 'pendiente' && detail.estado_codigo !== 'asignada' && (
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        onPress={() => void runOrderOp(
                          (a, oid) => startSquadActivity(a, oid, act.id),
                          `Actividad "${act.titulo}" iniciada.`,
                        )}
                        style={[styles.primaryBtn, busy && styles.disabled, { marginTop: 10 }]}>
                        <Text style={styles.primaryText}>Iniciar actividad</Text>
                      </Pressable>
                    )}

                    {act.estado_codigo === 'en_proceso' && (
                      <View style={styles.blockGap}>
                        <Text style={styles.label}>Motivo de pausa (mínimo 3 caracteres)</Text>
                        <TextInput
                          accessibilityLabel={`Motivo de pausa para ${act.titulo}`}
                          style={styles.input}
                          value={pauseMotivo[act.id] ?? ''}
                          onChangeText={(v) => setPauseMotivo((p) => ({ ...p, [act.id]: v }))}
                          placeholder="Ej. Lluvia fuerte o espera de material"
                        />
                        <Pressable
                          accessibilityRole="button"
                          disabled={busy || (pauseMotivo[act.id] ?? '').trim().length < 3}
                          onPress={() => void runOrderOp(
                            (a, oid) => pauseSquadActivity(a, oid, act.id, (pauseMotivo[act.id] ?? '').trim()),
                            `Actividad "${act.titulo}" pausada.`,
                          )}
                          style={[
                            styles.secondaryBtn,
                            (busy || (pauseMotivo[act.id] ?? '').trim().length < 3) && styles.disabled,
                          ]}>
                          <Text style={styles.secondaryText}>Pausar actividad</Text>
                        </Pressable>

                        <Text style={styles.label}>Observación de cierre (opcional)</Text>
                        <TextInput
                          accessibilityLabel={`Observación de cierre para ${act.titulo}`}
                          style={styles.input}
                          value={finishObs[act.id] ?? ''}
                          onChangeText={(v) => setFinishObs((p) => ({ ...p, [act.id]: v }))}
                          placeholder="Resultado de la intervención"
                        />
                        <Pressable
                          accessibilityRole="button"
                          disabled={busy}
                          onPress={() => confirmAction(
                            'Finalizar actividad',
                            `¿Confirmas el cierre definitivo de "${act.titulo}"?`,
                            () => runOrderOp(
                              (a, oid) => finishSquadActivity(a, oid, act.id, (finishObs[act.id] ?? '').trim() || null),
                              `Actividad "${act.titulo}" finalizada.`,
                            ),
                          )}
                          style={[styles.primaryBtn, busy && styles.disabled]}>
                          <Text style={styles.primaryText}>Finalizar actividad</Text>
                        </Pressable>
                      </View>
                    )}

                    {act.estado_codigo === 'pausada' && (
                      <Pressable
                        accessibilityRole="button"
                        disabled={busy}
                        onPress={() => void runOrderOp(
                          (a, oid) => resumeSquadActivity(a, oid, act.id),
                          `Actividad "${act.titulo}" reanudada.`,
                        )}
                        style={[styles.primaryBtn, busy && styles.disabled, { marginTop: 10 }]}>
                        <Text style={styles.primaryText}>Reanudar actividad</Text>
                      </Pressable>
                    )}

                    {act.pausas.length > 0 && (
                      <View style={styles.blockGap}>
                        <Text style={styles.label}>Pausas registradas ({act.pausas.length})</Text>
                        {act.pausas.map((p) => (
                          <Text key={p.id} style={styles.muted}>
                            • {p.motivo} ({formatDate(p.pausa_en)}{p.reanudacion_en ? ` → ${formatDate(p.reanudacion_en)}` : ' · abierta'})
                          </Text>
                        ))}
                      </View>
                    )}

                    {act.estado_codigo !== 'finalizada' && act.estado_codigo !== 'cancelada' && (
                      <View style={styles.blockGap}>
                        <Text style={styles.label}>Evidencias de campo (RF-047)</Text>
                        <View style={styles.momentRow}>
                          {(['antes', 'durante', 'despues'] as EvidenceMoment[]).map((m) => (
                            <Pressable
                              key={m}
                              accessibilityRole="button"
                              accessibilityState={{ selected: selectedMoment === m }}
                              onPress={() => setMomentoByAct((prev) => ({ ...prev, [act.id]: m }))}
                              style={[styles.momentChip, selectedMoment === m && styles.momentChipActive]}>
                              <Text style={[styles.momentText, selectedMoment === m && styles.momentTextActive]}>
                                {m === 'despues' ? 'Después' : m.charAt(0).toUpperCase() + m.slice(1)}
                              </Text>
                            </Pressable>
                          ))}
                        </View>
                        <View style={styles.momentRow}>
                          <Pressable
                            accessibilityRole="button"
                            disabled={busy}
                            onPress={() => void pickAndUploadEvidence(act.id, true)}
                            style={[styles.secondaryBtn, styles.flexBtn, busy && styles.disabled]}>
                            <Text style={styles.secondaryText}>Tomar foto</Text>
                          </Pressable>
                          <Pressable
                            accessibilityRole="button"
                            disabled={busy}
                            onPress={() => void pickAndUploadEvidence(act.id, false)}
                            style={[styles.secondaryBtn, styles.flexBtn, busy && styles.disabled]}>
                            <Text style={styles.secondaryText}>Galería</Text>
                          </Pressable>
                        </View>
                        {uploadingId === act.id && (
                          <View style={styles.rowInline}>
                            <ActivityIndicator color="#17634e" />
                            <Text style={styles.muted}>Subiendo evidencia ({selectedMoment})…</Text>
                          </View>
                        )}
                        {pendingUpload?.ordenId === detail.id && pendingUpload.actividadId === act.id && uploadingId !== act.id && (
                          <Pressable
                            accessibilityRole="button"
                            disabled={busy}
                            onPress={() => void sendPendingEvidence(pendingUpload)}
                            style={[styles.primaryBtn, busy && styles.disabled, { marginTop: 8 }]}>
                            <Text style={styles.primaryText}>Reintentar subida ({pendingUpload.momento})</Text>
                          </Pressable>
                        )}
                      </View>
                    )}

                    {act.evidencias.length > 0 && sessionAuth && (
                      <View style={styles.blockGap}>
                        <Text style={styles.label}>Fotografías adjuntas ({act.evidencias.length})</Text>
                        {act.evidencias.map((ev) => (
                          <View key={ev.id} style={styles.evidenceBox}>
                            <Text style={styles.muted}>{ev.momento.toUpperCase()} · {ev.nombre_archivo}</Text>
                            <Image
                              source={{
                                uri: squadEvidenceImageUrl(detail.id, ev.id),
                                headers: authHeaders(sessionAuth),
                              }}
                              accessibilityLabel={`Evidencia ${ev.momento}: ${ev.nombre_archivo}`}
                              style={styles.evidenceImg}
                            />
                          </View>
                        ))}
                      </View>
                    )}
                  </View>
                );
              })
            )}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#f4f7f3' },
  scroll: { padding: 18, gap: 12 },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  title: { fontSize: 22, fontWeight: '700', color: '#15291f' },
  linkBtn: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 8, backgroundColor: '#e1ebe4' },
  linkBtnText: { color: '#17634e', fontWeight: '600' },
  notice: { padding: 10, borderRadius: 8, backgroundColor: '#e4f2e8', color: '#144d39', fontWeight: '600' },
  error: { padding: 10, borderRadius: 8, backgroundColor: '#fdecea', color: '#9c2b23', fontWeight: '600' },
  center: { padding: 24, alignItems: 'center', gap: 8 },
  section: { gap: 10 },
  sectionTitle: { fontSize: 17, fontWeight: '700', color: '#1c3528' },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  rowInline: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  card: { padding: 14, borderRadius: 12, backgroundColor: '#ffffff', borderWidth: 1, borderColor: '#d9e3da', gap: 4 },
  cardCode: { fontSize: 16, fontWeight: '700', color: '#142a1f' },
  cardSub: { fontSize: 14, fontWeight: '600', color: '#2b5241' },
  cardText: { fontSize: 14, color: '#233329' },
  muted: { fontSize: 13, color: '#536459' },
  badge: { fontSize: 12, fontWeight: '700', color: '#17634e', backgroundColor: '#e8f1eb', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 6 },
  primaryBtn: { backgroundColor: '#17634e', paddingVertical: 12, paddingHorizontal: 14, borderRadius: 10, alignItems: 'center' },
  primaryText: { color: '#ffffff', fontWeight: '700', fontSize: 15 },
  secondaryBtn: { backgroundColor: '#e7efe9', paddingVertical: 10, paddingHorizontal: 12, borderRadius: 10, alignItems: 'center' },
  secondaryText: { color: '#17634e', fontWeight: '700', fontSize: 14 },
  disabled: { opacity: 0.5 },
  blockGap: { marginTop: 10, gap: 6 },
  label: { fontSize: 13, fontWeight: '700', color: '#243c2f' },
  input: { backgroundColor: '#f8faf8', borderWidth: 1, borderColor: '#c8d6ca', borderRadius: 8, paddingHorizontal: 10, paddingVertical: 8, fontSize: 14 },
  momentRow: { flexDirection: 'row', gap: 8 },
  momentChip: { flex: 1, paddingVertical: 8, borderRadius: 8, borderWidth: 1, borderColor: '#c8d6ca', alignItems: 'center', backgroundColor: '#ffffff' },
  momentChipActive: { backgroundColor: '#17634e', borderColor: '#17634e' },
  momentText: { fontSize: 13, fontWeight: '600', color: '#243c2f' },
  momentTextActive: { color: '#ffffff' },
  flexBtn: { flex: 1 },
  evidenceBox: { marginTop: 4, gap: 4 },
  evidenceImg: { width: '100%', height: 170, borderRadius: 8, backgroundColor: '#eef3ef' },
});
